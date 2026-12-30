const fs = require("fs");
const path = require("path");
const wppconnect = require("@wppconnect-team/wppconnect");
const { digitsOnly, toWaId } = require("./utils/normalize");
const { postWebhook } = require("./webhook");
const QRCode = require("qrcode");

function parsePuppeteerArgs() {
  const raw = String(process.env.PUPPETEER_ARGS || "").trim();
  if (!raw) return [];
  return raw.split(",").map((s) => s.trim()).filter(Boolean);
}

function parseHeadless() {
  return String(process.env.PUPPETEER_HEADLESS || "true").toLowerCase() !== "false";
}

function parseExecutablePath() {
  const raw = String(process.env.PUPPETEER_EXECUTABLE_PATH || process.env.CHROME_PATH || "").trim();
  if (raw) return raw;

  // Windows-friendly: auto-detect system Chrome if available (avoids bundled Chromium issues on some machines).
  try {
    if (process.platform === "win32") {
      const fs = require("fs");
      const candidates = [
        "C:\\\\Program Files\\\\Google\\\\Chrome\\\\Application\\\\chrome.exe",
        "C:\\\\Program Files (x86)\\\\Google\\\\Chrome\\\\Application\\\\chrome.exe"
      ];
      const local = process.env.LOCALAPPDATA ? String(process.env.LOCALAPPDATA) : "";
      if (local) candidates.push(`${local}\\\\Google\\\\Chrome\\\\Application\\\\chrome.exe`);
      for (const p of candidates) {
        try {
          if (p && fs.existsSync(p)) return p;
        } catch {
          // ignore
        }
      }
    }
  } catch {
    // ignore
  }

  return "";
}

function mediaMaxBytes() {
  try {
    const v = Number(process.env.MEDIA_MAX_BYTES || process.env.WA_MEDIA_MAX_BYTES || 3145728);
    if (!Number.isFinite(v) || v <= 0) return 3145728;
    return Math.min(Math.max(1024 * 64, v), 1024 * 1024 * 25);
  } catch {
    return 3145728;
  }
}

function _extFromMime(mime) {
  const m = String(mime || "").toLowerCase();
  if (m.includes("image/jpeg") || m.includes("image/jpg")) return "jpg";
  if (m.includes("image/png")) return "png";
  if (m.includes("image/webp")) return "webp";
  if (m.includes("audio/ogg") || m.includes("audio/opus")) return "ogg";
  if (m.includes("audio/mpeg")) return "mp3";
  if (m.includes("audio/wav")) return "wav";
  if (m.includes("application/pdf")) return "pdf";
  return "bin";
}

function _readJson(filePath) {
  try {
    if (!fs.existsSync(filePath)) return null;
    const raw = fs.readFileSync(filePath, "utf-8");
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

function _atomicWriteJson(filePath, obj) {
  const dir = path.dirname(filePath);
  fs.mkdirSync(dir, { recursive: true });
  const tmp = `${filePath}.tmp`;
  fs.writeFileSync(tmp, JSON.stringify(obj, null, 2), "utf-8");
  fs.renameSync(tmp, filePath);
}

class GatewaySession {
  constructor({ sessionId, sessionsPath, tokensPath, logger }) {
    this.sessionId = sessionId;
    this.sessionsPath = sessionsPath;
    this.tokensPath = tokensPath;
    this.logger = logger;
    this.status = "new";
    this.lastError = "";
    this.lastQrText = "";
    this.lastQrDataUrl = "";
    this.lastQrAt = null;
    this.webhookUrl = "";
    this.webhookSecret = "";
    this.client = null;
    this._qrWaiters = [];
    this._startPromise = null;
    this._pendingCreatePromise = null;
    this._closingPromise = null;
    this._generation = 0;
    this._startingFlag = false;
  }

  get _starting() {
    return Boolean(this._startPromise || this._pendingCreatePromise || this._startingFlag);
  }

  set _starting(val) {
    this._startingFlag = Boolean(val);
  }

  _profileDir() {
    return path.join(this.sessionsPath, "wppconnect_profiles", this.sessionId);
  }

  _tokenFilesToDelete() {
    // WPPConnect default file token store uses "<session>.data.json"
    return [
      path.join(this.tokensPath || "", `${this.sessionId}.data.json`),
      path.join(this.tokensPath || "", `${this.sessionId}.json`)
    ].filter((p) => p && p !== this.tokensPath);
  }

  setWebhook({ url, secret }) {
    this.webhookUrl = String(url || "").trim();
    this.webhookSecret = String(secret || "").trim();
  }

  isReady() {
    return this.status === "ready";
  }

  async isLoggedInSafe({ timeoutMs = 1800 } = {}) {
    if (!this.client) return false;
    // Transient or disconnected lifecycle states cannot establish durable authentication
    if (
      this.status === "disconnected" ||
      this.status === "logged_out" ||
      this.status === "auth_failure" ||
      this.status === "error" ||
      this.status === "timed_out" ||
      this.status === "qr_pending"
    ) {
      return false;
    }
    const ms = Math.max(250, Number(timeoutMs || 1800));
    try {
      const checkFn = async () => {
        if (typeof this.client.isLoggedIn === "function") {
          const logged = await this.client.isLoggedIn().catch(() => false);
          if (!logged) return false;
        } else if (typeof this.client.isAuthenticated === "function") {
          const authed = await this.client.isAuthenticated().catch(() => null);
          if (authed !== null && !authed) return false;
        } else {
          return false;
        }
        if (typeof this.client.isAuthenticated === "function") {
          const authed = await this.client.isAuthenticated().catch(() => null);
          if (authed !== null && !authed) return false;
        }
        if (typeof this.client.getConnectionState === "function") {
          const state = await this.client.getConnectionState().catch(() => null);
          if (
            state === "UNPAIRED" ||
            state === "UNPAIRED_IDLE" ||
            state === "CONFLICT" ||
            state === "DISCONNECTED" ||
            state === "TIMEOUT"
          ) {
            return false;
          }
        }
        return true;
      };
      const p = checkFn().catch(() => false);
      const t = new Promise((resolve) => setTimeout(() => resolve(false), ms));
      return await Promise.race([p, t]);
    } catch {
      return false;
    }
  }

  async start() {
    // Task A: Single-flight startup. Concurrent callers share one in-flight promise.
    if (this._startPromise) {
      return this._startPromise;
    }

    // Task A: If _starting is true but _startPromise is missing, handle safely and visibly
    if (this._startingFlag && !this._startPromise) {
      this.logger.warn(
        { session_id: this.sessionId },
        "_starting flag is true but _startPromise is missing; resetting safely"
      );
      this._startingFlag = false;
    }

    // Task B: If previous underlying create is still in-flight or tearing down, block duplicate browser launch
    if (this._pendingCreatePromise) {
      this.logger.warn(
        { session_id: this.sessionId },
        "Underlying startup is still running or tearing down; blocking duplicate launch"
      );
      throw new Error("startup_in_progress");
    }

    // If client is already healthy and active, do not recreate
    if (
      this.client &&
      this.status !== "disconnected" &&
      this.status !== "auth_failure" &&
      this.status !== "logged_out" &&
      this.status !== "error" &&
      this.status !== "timed_out"
    ) {
      return;
    }

    const currentGen = ++this._generation;
    let createOp = null;

    const startOp = (async () => {
      try {
        this.lastError = "";

        // Task B: Await previous teardown cleanly before launching a new browser
        if (this._closingPromise) {
          try {
            await this._closingPromise;
          } catch {
            // ignore
          }
        }

        if (this.client) {
          const prevClient = this.client;
          this.client = null;
          this._closingPromise = (async () => {
            try {
              if (typeof prevClient.close === "function") {
                await prevClient.close();
              }
            } catch {
              // ignore
            } finally {
              this._closingPromise = null;
            }
          })();
          await this._closingPromise;
        }

        if (this._generation !== currentGen) return;

        const headless = parseHeadless();
        const args = parsePuppeteerArgs();
        const executablePath = parseExecutablePath();

        const profileDir = this._profileDir();

        // Wipe stale Chrome profile before a fresh start when no valid auth tokens exist.
        // If a profile exists without tokens, Chrome restores a dead WhatsApp session and fires
        // disconnectedMobile without ever emitting a QR. Wiping forces a clean QR login page.
        // Skipped when tokens exist (session may be authenticated) unless CLEAR_PROFILE_ON_START=always.
        const clearModeEnv = String(process.env.CLEAR_PROFILE_ON_START || "auto").toLowerCase().trim();
        const hasTokenFiles = this._tokenFilesToDelete().some((f) => {
          try { return fs.existsSync(f); } catch { return false; }
        });
        const shouldClearProfile =
          clearModeEnv === "always" ||
          clearModeEnv === "true" ||
          clearModeEnv === "1" ||
          (clearModeEnv === "auto" && !hasTokenFiles);

        if (shouldClearProfile && fs.existsSync(profileDir)) {
          try {
            fs.rmSync(profileDir, { recursive: true, force: true });
            this.logger.info({ session_id: this.sessionId, has_tokens: hasTokenFiles, mode: clearModeEnv }, "Wiped stale Chrome profile before fresh start");
          } catch (e) {
            this.logger.warn({ session_id: this.sessionId, err: String(e && e.message ? e.message : e) }, "Could not wipe Chrome profile; proceeding anyway");
          }
        }
        fs.mkdirSync(profileDir, { recursive: true });

        const tokensDir = this.tokensPath ? path.resolve(this.tokensPath) : "";
        if (tokensDir) {
          fs.mkdirSync(tokensDir, { recursive: true });
        }

        this.status = "initializing";

        // Task A & D: Wire generation-guarded callbacks
        createOp = wppconnect.create({
          session: this.sessionId,
          waitForLogin: false,
          autoClose: 0,
          logQR: false,
          disableWelcome: true,
          folderNameToken: tokensDir || undefined,
          puppeteerOptions: {
            headless,
            args,
            userDataDir: profileDir,
            ...(executablePath ? { executablePath } : {})
          },
          catchQR: (base64Qr, asciiQR, attempt, urlCode) => {
            // Task A: Discard callback from an old generation
            if (this._generation !== currentGen) return;

            const attemptNum = Number(attempt || 1);
            const rawImage = typeof base64Qr === "string" ? base64Qr.trim() : "";
            const rawCode = typeof urlCode === "string" ? urlCode.trim() : "";
            const rawAscii = typeof asciiQR === "string" ? asciiQR.trim() : "";

            const isInvalidPayload = (str) => {
              if (!str) return true;
              const lower = str.toLowerCase();
              return (
                lower === "undefined" ||
                lower === "null" ||
                lower.includes("qr (undefined)") ||
                lower.includes("current state: qr")
              );
            };

            let validImage = "";
            if (rawImage && !isInvalidPayload(rawImage)) {
              if (rawImage.startsWith("data:image/")) {
                validImage = rawImage;
              } else if (/^[A-Za-z0-9+/=]+$/.test(rawImage)) {
                validImage = `data:image/png;base64,${rawImage}`;
              }
            }

            let validText = "";
            if (rawCode && !isInvalidPayload(rawCode)) {
              validText = rawCode;
            } else if (rawAscii && !isInvalidPayload(rawAscii)) {
              validText = rawAscii;
            }

            if (validImage || validText) {
              this.status = "qr";
              this.lastQrAt = new Date();
              if (validImage) this.lastQrDataUrl = validImage;
              if (validText) this.lastQrText = validText;
            }

            // Task D: Safe diagnostic log with payload presence/length only; never log secrets or QR contents
            this.logger.info(
              {
                session_id: this.sessionId,
                attempt: attemptNum,
                gen: currentGen,
                has_image: Boolean(validImage),
                image_len: validImage ? validImage.length : 0,
                has_text: Boolean(validText),
                text_len: validText ? validText.length : 0,
              },
              "WPPConnect QR updated"
            );

            if (validImage || validText) {
              this._notifyQrWaiters();
            }
          },
          statusFind: (statusSession) => {
            // Task A: Discard callback from an old generation
            if (this._generation !== currentGen) return;
            const st = String(statusSession || "").trim();

            if (st === "inChat" || st === "isLogged") {
              this.status = "ready";
              this.lastQrDataUrl = "";
              this.lastQrText = "";
              this.lastError = "";
              this.logger.info({ session_id: this.sessionId, status: st, gen: currentGen }, "WPPConnect ready");
              this._notifyQrWaiters();
              return;
            }

            if (st === "qrReadSuccess") {
              this.status = "authenticated";
              this.logger.info({ session_id: this.sessionId, status: st, gen: currentGen }, "WPPConnect authenticated");
              this._notifyQrWaiters();
              return;
            }

            if (st === "notLogged" || st.toLowerCase().includes("unpaired") || st.toLowerCase().includes("unpair")) {
              this.status = "qr";
              this.logger.info({ session_id: this.sessionId, status: st, gen: currentGen }, "WPPConnect unpaired/notLogged");
              this._notifyQrWaiters();
              return;
            }

            if (st === "qrReadFail" || st === "qrReadError") {
              this.status = "auth_failure";
              this.lastError = st;
              this.logger.warn({ session_id: this.sessionId, status: st, gen: currentGen }, "WPPConnect QR read failed");
              this._notifyQrWaiters();
              return;
            }

            if (st === "disconnectedMobile" || st === "browserClose" || st === "serverClose") {
              // If the session was never authenticated (initializing/new/qr_pending), this signal
              // means "old session cleared — a fresh QR is about to appear". Keep waiting.
              // Only treat as a fatal disconnect when the session was previously ready.
              const wasAuthenticated = this.status === "ready" || this.status === "authenticated";
              if (wasAuthenticated || st === "browserClose" || st === "serverClose") {
                this.status = "disconnected";
                this.lastError = st;
                this.logger.warn({ session_id: this.sessionId, status: st, gen: currentGen }, "WPPConnect disconnected");
                this._notifyQrWaiters();
              } else {
                // Stale session being cleared — QR incoming; do NOT abort the wait.
                this.status = "qr_pending";
                this.lastError = "";
                this.logger.info({ session_id: this.sessionId, status: st, gen: currentGen }, "WPPConnect stale session cleared; awaiting fresh QR");
              }
              return;
            }

            this.logger.info({ session_id: this.sessionId, status: st, gen: currentGen }, "WPPConnect status");
          }
        });

        this._pendingCreatePromise = createOp;

        let timedOut = false;
        createOp
          .then(async (createdClient) => {
            if (this._generation !== currentGen || timedOut) {
              try {
                if (createdClient && typeof createdClient.close === "function") {
                  await createdClient.close();
                }
              } catch {
                // ignore
              }
            }
          })
          .catch((err) => {
            if (this._generation === currentGen) {
              this.logger.warn(
                { session_id: this.sessionId, gen: currentGen, err: String(err && err.message ? err.message : err) },
                "Background WPPConnect create failed"
              );
            }
          })
          .finally(() => {
            if (this._pendingCreatePromise === createOp) {
              this._pendingCreatePromise = null;
            }
          });

        const createTimeoutMs = Math.max(10, Number(process.env.CREATE_SESSION_TIMEOUT_MS || 30000));
        let timeoutHandle = null;
        const timeout = new Promise((_, reject) => {
          timeoutHandle = setTimeout(() => {
            timedOut = true;
            reject(new Error(`create_timeout_${createTimeoutMs}ms`));
          }, createTimeoutMs);
        });

        let client;
        try {
          client = await Promise.race([createOp, timeout]);
        } finally {
          if (timeoutHandle) clearTimeout(timeoutHandle);
        }

        if (this._generation !== currentGen) {
          try {
            if (client && typeof client.close === "function") await client.close();
          } catch {
            // ignore
          }
          return;
        }

        this.client = client;

        // ─── Fallback QR poller ────────────────────────────────────────────────
        // WPPConnect's built-in QR scraper (scrape-img-qr.js) looks for
        // canvas.closest('[data-ref]') which no longer exists in modern WhatsApp
        // Web builds, causing catchQR to fire with urlCode === undefined and no
        // image. This poller bypasses that by calling WPP.conn.getAuthCode()
        // directly via Puppeteer, then generating a QR image with the `qrcode`
        // package. It runs only while the client page exists and no valid QR has
        // been captured yet, and stops once the session becomes ready/error.
        (async () => {
          const fallbackGen = currentGen;
          const pollIntervalMs = Math.max(1000, Number(process.env.QR_FALLBACK_POLL_MS || 2500));
          const pollMaxMs = Math.max(30000, Number(process.env.QR_FALLBACK_TIMEOUT_MS || 180000));
          const pollStart = Date.now();
          let lastSeenCode = "";
          let consecutiveFails = 0;
          const MAX_FAILS = 10;

          this.logger.info(
            { session_id: this.sessionId, gen: fallbackGen, interval_ms: pollIntervalMs, max_ms: pollMaxMs },
            "WPP fallback QR poller started"
          );

          while (true) {
            // Stop if generation changed, timed out, or session terminal
            if (this._generation !== fallbackGen) {
              this.logger.info({ session_id: this.sessionId }, "WPP fallback poller: generation changed, stopping");
              break;
            }
            if (Date.now() - pollStart > pollMaxMs) {
              this.logger.warn({ session_id: this.sessionId }, "WPP fallback poller: timeout reached, stopping");
              break;
            }
            const terminalStatuses = ["ready", "disconnected", "error", "timed_out", "closed"];
            if (terminalStatuses.includes(this.status)) {
              this.logger.info(
                { session_id: this.sessionId, status: this.status },
                "WPP fallback poller: session terminal, stopping"
              );
              break;
            }
            // If we already have a valid QR image, stop polling
            if (this.lastQrDataUrl && this.lastQrDataUrl.startsWith("data:image/")) {
              this.logger.info(
                { session_id: this.sessionId, image_len: this.lastQrDataUrl.length },
                "WPP fallback poller: valid QR already captured, stopping"
              );
              break;
            }

            await new Promise((r) => setTimeout(r, pollIntervalMs));

            try {
              const page = this.client && this.client.page;
              if (!page || page.isClosed()) {
                consecutiveFails++;
                this.logger.debug({ session_id: this.sessionId, fails: consecutiveFails }, "WPP fallback poller: page not ready");
                if (consecutiveFails >= MAX_FAILS) {
                  this.logger.warn({ session_id: this.sessionId }, "WPP fallback poller: too many consecutive page failures, stopping");
                  break;
                }
                continue;
              }

              // Try WPP.conn.getAuthCode() first — most reliable for new WhatsApp Web
              let fullCode = "";
              try {
                const authResult = await page.evaluate(() => {
                  try {
                    if (typeof WPP !== "undefined" && WPP.conn && typeof WPP.conn.getAuthCode === "function") {
                      const ac = WPP.conn.getAuthCode();
                      return (ac && ac.fullCode) ? String(ac.fullCode) : "";
                    }
                  } catch (e) { return ""; }
                  return "";
                });
                fullCode = String(authResult || "").trim();
              } catch (e) {
                // page evaluate may throw if page navigates; log debug only
                this.logger.debug(
                  { session_id: this.sessionId, err: String(e && e.message ? e.message : e) },
                  "WPP fallback poller: getAuthCode evaluate failed"
                );
              }

              // Fallback: try scraping canvas data URL directly from the page
              if (!fullCode) {
                try {
                  const canvasData = await page.evaluate(() => {
                    try {
                      const canvas = document.querySelector("canvas");
                      if (canvas) return canvas.toDataURL("image/png");
                    } catch (e) { return ""; }
                    return "";
                  });
                  const cd = String(canvasData || "").trim();
                  if (cd && cd.startsWith("data:image/") && cd.length > 1000) {
                    if (this._generation === fallbackGen && (!this.lastQrDataUrl || this.lastQrDataUrl !== cd)) {
                      this.lastQrDataUrl = cd;
                      this.lastQrText = "";
                      this.lastQrAt = new Date();
                      if (this.status !== "ready" && this.status !== "authenticated") {
                        this.status = "qr";
                      }
                      this.logger.info(
                        { session_id: this.sessionId, image_len: cd.length },
                        "WPP fallback poller: canvas QR captured"
                      );
                      this._notifyQrWaiters();
                    }
                    consecutiveFails = 0;
                    continue;
                  }
                } catch (e) {
                  this.logger.debug(
                    { session_id: this.sessionId, err: String(e && e.message ? e.message : e) },
                    "WPP fallback poller: canvas evaluate failed"
                  );
                }
              }

              if (!fullCode) {
                consecutiveFails++;
                this.logger.debug(
                  { session_id: this.sessionId, fails: consecutiveFails },
                  "WPP fallback poller: no auth code available yet"
                );
                if (consecutiveFails >= MAX_FAILS * 3) {
                  this.logger.warn({ session_id: this.sessionId }, "WPP fallback poller: extended failures, stopping");
                  break;
                }
                continue;
              }

              consecutiveFails = 0;

              if (fullCode === lastSeenCode && this.lastQrDataUrl && this.lastQrDataUrl.startsWith("data:image/")) {
                // Same code, already rendered — keep polling for next rotation
                continue;
              }

              // Generate QR data URL from auth code text
              let dataUrl = "";
              try {
                dataUrl = await QRCode.toDataURL(fullCode, { margin: 2, width: 300 });
              } catch (e) {
                this.logger.warn(
                  { session_id: this.sessionId, err: String(e && e.message ? e.message : e) },
                  "WPP fallback poller: QRCode.toDataURL failed"
                );
                continue;
              }

              if (this._generation !== fallbackGen) break;

              lastSeenCode = fullCode;
              this.lastQrDataUrl = dataUrl;
              this.lastQrText = fullCode;
              this.lastQrAt = new Date();
              if (this.status !== "ready" && this.status !== "authenticated") {
                this.status = "qr";
              }

              this.logger.info(
                { session_id: this.sessionId, gen: fallbackGen, image_len: dataUrl.length, has_text: Boolean(fullCode) },
                "WPP fallback poller: QR captured from WPP.conn.getAuthCode()"
              );
              this._notifyQrWaiters();

            } catch (e) {
              consecutiveFails++;
              this.logger.warn(
                { session_id: this.sessionId, err: String(e && e.message ? e.message : e), fails: consecutiveFails },
                "WPP fallback poller: iteration error"
              );
              if (consecutiveFails >= MAX_FAILS) break;
            }
          }

          this.logger.info({ session_id: this.sessionId }, "WPP fallback QR poller exited");
        })().catch((e) => {
          this.logger.warn(
            { session_id: this.sessionId, err: String(e && e.message ? e.message : e) },
            "WPP fallback poller: fatal error"
          );
        });
        // ─────────────────────────────────────────────────────────────────────

        if (this.client && typeof this.client.onMessage === "function") {
          this.client.onMessage(async (message) => {
            if (this._generation !== currentGen) return;
            try {
              if (!message || message.fromMe) return;
              const from = digitsOnly(message.from || "").replace(/@c\.us$/i, "");
              const to = digitsOnly(message.to || "").replace(/@c\.us$/i, "");
              const sender = message.sender || {};

              let media = undefined;
              try {
                const isMedia = Boolean(message.isMedia);
                const size = Number(message.size || 0) || 0;
                if (isMedia) {
                  if (size > 0 && size <= mediaMaxBytes()) {
                    const b64 = await this.client.downloadMedia(message);
                    media = {
                      mimetype: String(message.mimetype || ""),
                      size,
                      ext: _extFromMime(message.mimetype || ""),
                      base64: String(b64 || "")
                    };
                  } else {
                    media = {
                      mimetype: String(message.mimetype || ""),
                      size,
                      ext: _extFromMime(message.mimetype || ""),
                      too_large: Boolean(size > mediaMaxBytes())
                    };
                  }
                }
              } catch (e) {
                media = { error: String(e && e.message ? e.message : e) };
              }

              const payload = {
                from,
                to,
                body: String(message.body || ""),
                type: String(message.type || "chat"),
                message_id: String(message.id || ""),
                timestamp: Number(message.timestamp || message.t || 0),
                name: String(sender.pushname || sender.verifiedName || sender.name || sender.shortName || ""),
                session_id: this.sessionId,
                caption: String(message.caption || ""),
                mimetype: String(message.mimetype || ""),
                size: Number(message.size || 0) || 0,
                media
              };
              await postWebhook({
                url: this.webhookUrl,
                secret: this.webhookSecret,
                payload,
                timeoutMs: Number(process.env.WEBHOOK_TIMEOUT_MS || 8000),
                retryCount: Number(process.env.WEBHOOK_RETRY_COUNT || 0),
                retryDelayMs: Number(process.env.WEBHOOK_RETRY_DELAY_MS || 1000),
                logger: this.logger
              });
            } catch (e) {
              this.logger.warn({ session_id: this.sessionId, err: String(e && e.message ? e.message : e) }, "Inbound webhook push failed");
            }
          });
        }

        try {
          const logged = await this.isLoggedInSafe({ timeoutMs: 1800 });
          if (logged) {
            this.status = "ready";
            this._notifyQrWaiters();
          }
        } catch {
          // ignore
        }
      } catch (e) {
        if (this._generation === currentGen) {
          this.status = e.message && e.message.includes("create_timeout") ? "timed_out" : "error";
          this.lastError = String(e && e.message ? e.message : e);
          this.logger.error({ session_id: this.sessionId, err: String(e && e.message ? e.message : e) }, "WPPConnect start failed");
        }
        throw e;
      } finally {
        if (this._startPromise === startOp) {
          this._startPromise = null;
        }
      }
    })();

    this._startPromise = startOp;
    return startOp;
  }

  _notifyQrWaiters() {
    const waiters = this._qrWaiters.splice(0);
    waiters.forEach((w) => {
      try {
        w();
      } catch {
        // ignore
      }
    });
  }

  async waitForQr({ timeoutMs }) {
    const ms = Math.max(1000, Number(timeoutMs || 25000));
    const deadline = Date.now() + ms;
    while (Date.now() < deadline) {
      // Conservative check: verify with isLoggedInSafe to avoid false "connected"
      const logged = await this.isLoggedInSafe({ timeoutMs: 1500 });
      if (logged) {
        this.status = "ready";
        this.lastQrDataUrl = "";
        this.lastQrText = "";
        return { status: "connected", qr: "", qr_image: "" };
      }
      // Return as soon as a QR image or text code is available
      if (this.lastQrDataUrl || this.lastQrText) {
        return { status: "qr", qr: this.lastQrText, qr_image: this.lastQrDataUrl };
      }
      // Do not bail out on transient states — keep waiting.
      // "disconnected" here means a fatal event (browser/server close or auth failure).
      if (
        this.status === "disconnected" ||
        this.status === "auth_failure" ||
        this.status === "timed_out" ||
        this.status === "error"
      ) {
        // Only abort if we have concrete evidence of a non-QR failure, not stale session clearing.
        if (this.lastError && this.lastError !== "disconnectedMobile") {
          break;
        }
      }
      const remaining = Math.max(0, deadline - Date.now());
      await new Promise((resolve) => {
        const timer = setTimeout(resolve, Math.min(1000, remaining || 1000));
        this._qrWaiters.push(() => {
          clearTimeout(timer);
          resolve();
        });
      });
    }
    // Final check before timeout return
    if (this.lastQrDataUrl || this.lastQrText) {
      return { status: "qr", qr: this.lastQrText || "", qr_image: this.lastQrDataUrl || "" };
    }
    const loggedAtEnd = await this.isLoggedInSafe({ timeoutMs: 1000 });
    if (loggedAtEnd) {
      this.status = "ready";
      this.lastQrDataUrl = "";
      this.lastQrText = "";
      return { status: "connected", qr: "", qr_image: "" };
    }
    return { status: this.status, qr: this.lastQrText || "", qr_image: this.lastQrDataUrl || "" };
  }

  async sendText({ phone, text }) {
    if (!this.client) throw new Error("session_not_started");
    const ok = await this.isLoggedInSafe({ timeoutMs: 1800 });
    if (!ok) throw new Error("not_ready");
    const id = toWaId(phone);
    if (!id) throw new Error("invalid_phone");
    const body = String(text || "").trim();
    if (!body) throw new Error("empty_message");
    const res = await this.client.sendText(id, body);
    return { id: res && res.id ? String(res.id) : "" };
  }

  async logout({ destroyAuth = false } = {}) {
    this._generation++;
    // Do not forcibly erase a still-running startup promise; generation guard supersedes it
    if (!this.client) {
      this.status = "logged_out";
      this.lastQrDataUrl = "";
      this.lastQrText = "";
      return;
    }
    try {
      if (typeof this.client.logout === "function") {
        await this.client.logout();
      }
    } catch {
      // ignore
    }
    try {
      if (typeof this.client.close === "function") {
        await this.client.close();
      }
    } catch {
      // ignore
    }
    this.client = null;
    this.status = "logged_out";
    this.lastQrDataUrl = "";
    this.lastQrText = "";

    if (destroyAuth) {
      for (const filePath of this._tokenFilesToDelete()) {
        try {
          if (fs.existsSync(filePath)) fs.rmSync(filePath, { force: true });
        } catch {
          // ignore
        }
      }
      try {
        const profileDir = this._profileDir();
        if (fs.existsSync(profileDir)) fs.rmSync(profileDir, { recursive: true, force: true });
      } catch {
        // ignore
      }
    }
  }
}

class SessionManager {
  constructor({ sessionsPath, logger }) {
    this.sessionsPath = sessionsPath;
    this.logger = logger;
    this.tokensPath = path.join(this.sessionsPath, "tokens");
    this.sessions = new Map();
    this.stateFile = path.join(this.sessionsPath, "gateway_sessions.json");
    this.state = this._loadState();
  }

  _loadState() {
    const data = _readJson(this.stateFile);
    if (!data || typeof data !== "object") return {};
    return data;
  }

  _saveState() {
    try {
      _atomicWriteJson(this.stateFile, this.state || {});
    } catch (e) {
      this.logger.warn({ err: String(e && e.message ? e.message : e) }, "Failed to persist session state");
    }
  }

  get(sessionId) {
    return this.sessions.get(sessionId) || null;
  }

  ensure(sessionId) {
    const sid = String(sessionId || "").trim();
    if (!sid) return null;
    let s = this.sessions.get(sid);
    if (!s) {
      s = new GatewaySession({ sessionId: sid, sessionsPath: this.sessionsPath, tokensPath: this.tokensPath, logger: this.logger });
      const cfg = this.state && this.state[sid] ? this.state[sid] : null;
      if (cfg && typeof cfg === "object") {
        s.setWebhook({ url: cfg.webhook_url, secret: cfg.webhook_secret });
      }
      this.sessions.set(sid, s);
    }
    return s;
  }

  persist(session) {
    if (!session || !session.sessionId) return;
    const sid = session.sessionId;
    this.state = this.state || {};
    this.state[sid] = {
      webhook_url: session.webhookUrl || "",
      webhook_secret: session.webhookSecret || ""
    };
    this._saveState();
  }

  listConfigured() {
    const st = this.state || {};
    return Object.keys(st).sort();
  }

  async autoStartAll() {
    const ids = this.listConfigured();
    for (const sid of ids) {
      try {
        const s = this.ensure(sid);
        if (!s) continue;
        await s.start();
      } catch (e) {
        this.logger.warn({ session_id: sid, err: String(e && e.message ? e.message : e) }, "Auto-start session failed");
      }
    }
  }
}

module.exports = { SessionManager };
