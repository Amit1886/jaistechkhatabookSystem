const { test, describe, beforeEach, afterEach, mock } = require("node:test");
const assert = require("node:assert/strict");
const path = require("path");
const fs = require("fs");
const wppconnect = require("@wppconnect-team/wppconnect");

const { SessionManager } = require("../src/sessionManager");

// Ensure wppconnect.create is configurable and mockable in Node test runner
const originalCreate = wppconnect.create;
Object.defineProperty(wppconnect, "create", {
  value: originalCreate,
  writable: true,
  configurable: true,
});

// Dummy logger for tests
const silentLogger = {
  info: () => {},
  warn: () => {},
  error: () => {},
  debug: () => {},
};

describe("Billentra WhatsApp Gateway - Session Lifecycle & Concurrency", () => {
  let tmpDir;
  let sessionManager;

  beforeEach(() => {
    tmpDir = path.join(__dirname, `tmp_test_${Date.now()}_${Math.random().toString(36).slice(2)}`);
    fs.mkdirSync(tmpDir, { recursive: true });
    sessionManager = new SessionManager({ sessionsPath: tmpDir, logger: silentLogger });
  });

  afterEach(() => {
    mock.reset();
    try {
      fs.rmSync(tmpDir, { recursive: true, force: true });
    } catch {
      // ignore
    }
  });

  // 1. Two concurrent starts create only one WPPConnect client
  test("1. Two concurrent starts create only one WPPConnect client", async () => {
    let createCount = 0;
    const mockClient = {
      isLoggedIn: async () => false,
      isAuthenticated: async () => false,
      onMessage: () => {},
      close: async () => {},
    };

    mock.method(wppconnect, "create", async () => {
      createCount++;
      // Simulate delay in booting Chromium
      await new Promise((r) => setTimeout(r, 100));
      return mockClient;
    });

    const s = sessionManager.ensure("test_concurrent_start");

    // Launch two concurrent calls to s.start()
    const [p1, p2] = [s.start(), s.start()];
    assert.strictEqual(s._starting, true);
    assert.strictEqual(typeof s._startPromise?.then, "function");

    await Promise.all([p1, p2]);

    assert.strictEqual(createCount, 1, "wppconnect.create should be called exactly once");
    assert.strictEqual(s.client, mockClient);
    assert.strictEqual(s._startPromise, null, "Promise must be cleared after settlement");
  });

  // 2. Promise cleanup cannot erase a still-running startup promise
  test("2. Promise cleanup cannot erase a still-running startup promise", async () => {
    let resolveCreate;
    const mockClient = {
      isLoggedIn: async () => false,
      isAuthenticated: async () => false,
      onMessage: () => {},
      close: async () => {},
    };

    mock.method(wppconnect, "create", () => {
      return new Promise((resolve) => {
        resolveCreate = () => resolve(mockClient);
      });
    });

    const s = sessionManager.ensure("test_promise_cleanup");
    const p1 = s.start();
    const capturedPromise = s._startPromise;
    assert.ok(capturedPromise, "Startup promise must exist during in-flight startup");

    // Concurrent caller calls s.start()
    const p2 = s.start();
    assert.strictEqual(s._startPromise, capturedPromise, "Concurrent caller must receive identical promise");

    // Calling logout or external trigger during startup cannot wipe the active _startPromise
    await s.logout();
    assert.strictEqual(s._startPromise, capturedPromise, "Still-running startup promise must not be erased");

    // Resolve the startup
    resolveCreate();
    await Promise.all([p1, p2]);

    assert.strictEqual(s._startPromise, null, "Startup promise only cleared after full settlement");
  });

  // 3. A timed-out startup cannot trigger a second concurrent browser launch
  test("3. A timed-out startup cannot trigger a second concurrent browser launch", async () => {
    let createCount = 0;
    const mockClient = {
      isLoggedIn: async () => false,
      isAuthenticated: async () => false,
      onMessage: () => {},
      close: async () => {},
    };

    mock.method(wppconnect, "create", async () => {
      createCount++;
      // Simulate slow launch exceeding timeout
      await new Promise((r) => setTimeout(r, 250));
      return mockClient;
    });

    process.env.CREATE_SESSION_TIMEOUT_MS = "50";

    const s = sessionManager.ensure("test_timeout_startup");
    await assert.rejects(async () => {
      await s.start();
    }, /create_timeout_50ms/);

    // Immediate retry while previous launch is still settling in background
    // Must NOT launch a second browser
    await s.start().catch(() => {});
    assert.strictEqual(createCount, 1, "Duplicate browser launch must be blocked while first is pending");

    delete process.env.CREATE_SESSION_TIMEOUT_MS;
  });

  // 4. Old-client callbacks cannot overwrite the new client's status or QR
  test("4. Old-client callbacks cannot overwrite the new client's status or QR", async () => {
    let capturedOptionsGen1 = null;
    let capturedOptionsGen2 = null;
    let gen = 0;

    const mockClient = {
      isLoggedIn: async () => false,
      isAuthenticated: async () => false,
      onMessage: () => {},
      close: async () => {},
    };

    mock.method(wppconnect, "create", async (opts) => {
      gen++;
      if (gen === 1) capturedOptionsGen1 = opts;
      if (gen === 2) capturedOptionsGen2 = opts;
      return mockClient;
    });

    const s = sessionManager.ensure("test_generation_guard");

    // Start generation 1
    await s.start();
    assert.strictEqual(s._generation, 1);

    // Force restart to generation 2
    s.status = "disconnected";
    await s.start();
    assert.strictEqual(s._generation, 2);

    // Trigger QR callback from Generation 1 (stale)
    capturedOptionsGen1.catchQR("OLD_QR_DATA", "", 1, "OLD_CODE");
    assert.strictEqual(s.lastQrText, "", "Old generation QR must not overwrite current session");
    assert.strictEqual(s.lastQrDataUrl, "");

    // Trigger QR callback from Generation 2 (current)
    capturedOptionsGen2.catchQR("data:image/png;base64,NEW_QR_DATA", "", 1, "NEW_CODE");
    assert.strictEqual(s.lastQrText, "NEW_CODE");
    assert.strictEqual(s.lastQrDataUrl, "data:image/png;base64,NEW_QR_DATA");
  });

  // 5. Transient inChat followed by disconnectedMobile is never reported as durable connected
  test("5. Transient inChat followed by disconnectedMobile is never reported as durable connected", async () => {
    let capturedOptions = null;
    let isMockLoggedIn = true;

    const mockClient = {
      isLoggedIn: async () => isMockLoggedIn,
      isAuthenticated: async () => isMockLoggedIn,
      onMessage: () => {},
      close: async () => {},
    };

    mock.method(wppconnect, "create", async (opts) => {
      capturedOptions = opts;
      return mockClient;
    });

    const s = sessionManager.ensure("test_transient_inchat");
    await s.start();

    // 1. inChat emits
    capturedOptions.statusFind("inChat");
    assert.strictEqual(s.status, "ready");

    // 2. Mobile disconnects / unpairs
    isMockLoggedIn = false;
    capturedOptions.statusFind("disconnectedMobile");
    assert.strictEqual(s.status, "disconnected");

    // 3. Verify durable predicate rejects
    const isConn = await s.isLoggedInSafe({ timeoutMs: 300 });
    assert.strictEqual(isConn, false, "Disconnected status must not be treated as logged in");
  });

  // 6. Verified readiness consistency
  test("6. Verified readiness requires client confirmation", async () => {
    const mockClient = {
      isLoggedIn: async () => false,
      isAuthenticated: async () => false,
      onMessage: () => {},
      close: async () => {},
    };

    mock.method(wppconnect, "create", async () => mockClient);

    const s = sessionManager.ensure("test_readiness_consistency");
    await s.start();

    // Even if status string is manually 'ready', isLoggedInSafe verifies against client
    s.status = "ready";
    const isConn = await s.isLoggedInSafe({ timeoutMs: 300 });
    assert.strictEqual(isConn, false, "Unverified client must not report as logged in");
  });

  // 7. Valid QR callback preserved and undefined/invalid QR rejected
  test("7. Valid QR callback preserved and undefined/invalid QR rejected", async () => {
    let capturedOptions = null;
    const mockClient = {
      isLoggedIn: async () => false,
      isAuthenticated: async () => false,
      onMessage: () => {},
      close: async () => {},
    };

    mock.method(wppconnect, "create", async (opts) => {
      capturedOptions = opts;
      return mockClient;
    });

    const s = sessionManager.ensure("test_qr_validation");
    await s.start();

    // Passing invalid "Current state: QR (undefined)" must NOT be accepted as a QR
    capturedOptions.catchQR("Current state: QR (undefined)", "undefined", 1, "undefined");
    assert.strictEqual(s.lastQrDataUrl, "");
    assert.strictEqual(s.lastQrText, "");

    // Passing valid image base64 and code must be accepted
    capturedOptions.catchQR("data:image/png;base64,TEST_BASE64_PAYLOAD", "ascii", 1, "2@CODE123");
    assert.strictEqual(s.lastQrDataUrl, "data:image/png;base64,TEST_BASE64_PAYLOAD");
    assert.strictEqual(s.lastQrText, "2@CODE123");
    assert.strictEqual(s.status, "qr");

    const out = await s.waitForQr({ timeoutMs: 100 });
    assert.strictEqual(out.status, "qr");
    assert.strictEqual(out.qr_image, "data:image/png;base64,TEST_BASE64_PAYLOAD");
  });

  // 8. Polling status does not trigger startup
  test("8. Polling status does not trigger startup", async () => {
    let createCount = 0;
    mock.method(wppconnect, "create", async () => {
      createCount++;
      return {};
    });

    const s = sessionManager.ensure("test_polling_readonly");
    // Inspect status without calling start
    assert.strictEqual(s.status, "new");
    assert.strictEqual(s.client, null);
    const logged = await s.isLoggedInSafe({ timeoutMs: 100 });
    assert.strictEqual(logged, false);
    assert.strictEqual(createCount, 0, "Polling status must never trigger startup");
  });
});
