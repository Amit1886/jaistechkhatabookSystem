const fs = require("fs");
const path = require("path");
const pino = require("pino");

const level = (process.env.LOG_LEVEL || "info").toLowerCase();

const logsDir = path.resolve(__dirname, "..", "logs");
try {
  if (!fs.existsSync(logsDir)) {
    fs.mkdirSync(logsDir, { recursive: true });
  }
} catch {
  // ignore
}

const logFilePath = path.join(logsDir, "gateway.log");
const fileStream = fs.createWriteStream(logFilePath, { flags: "a" });

const multiStream = pino.multistream([
  { stream: process.stdout },
  { stream: fileStream }
]);

module.exports = pino(
  {
    level,
    redact: {
      paths: [
        "req.headers.authorization",
        "*.apiKey",
        "*.accessToken",
        "*.webhook_secret",
        "*.token",
        "*.secret",
        "*.password"
      ],
      remove: true
    }
  },
  multiStream
);

