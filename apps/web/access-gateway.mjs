// Single-owner demo boundary. Only Azure Easy Auth ingress may supply identity.
import { spawn } from "node:child_process";
import { createServer, request } from "node:http";
import { connect } from "node:net";
import { setTimeout as delay } from "node:timers/promises";

const owner = process.env.CORTEX_WEB_ALLOWED_PRINCIPAL_ID;
const configuredOrigin = process.env.CORTEX_WEB_PUBLIC_ORIGIN;
let origin;
try {
  origin = new URL(configuredOrigin ?? "");
  if (origin.protocol !== "https:" || origin.origin !== configuredOrigin ||
      !owner || owner.length > 256 || /[,\s]/.test(owner)) {
    throw new Error("invalid configuration");
  }
} catch {
  console.error("Web access configuration missing or invalid; refusing to start.");
  process.exit(1);
}

const child = spawn(process.execPath, ["server.js"], {
  stdio: "inherit",
  env: { ...process.env, HOSTNAME: "127.0.0.1", PORT: "3001" },
});
let stopping = false;
function stop(code) {
  if (stopping) return;
  stopping = true;
  child.kill("SIGTERM");
  process.exit(code);
}
child.on("error", () => stop(1));
child.on("exit", () => stop(1));
process.on("SIGTERM", () => stop(0));
process.on("SIGINT", () => stop(0));

function respond(res, status, message) {
  res.writeHead(status, {
    "content-type": "application/json; charset=utf-8",
    "cache-control": "private, no-store",
    "x-content-type-options": "nosniff",
  });
  res.end(JSON.stringify({ detail: message }));
}

const hopHeaders = new Set([
  "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
  "te", "trailer", "transfer-encoding", "upgrade",
]);
const safeMethods = new Set(["GET", "HEAD"]);
const server = createServer((req, res) => {
  // No anonymous exception, including the Next rewrite and static routes.
  // Azure's auth sidecar handles /.auth endpoints before reaching this server.
  const principal = req.headers["x-ms-client-principal-id"];
  const provider = req.headers["x-ms-client-principal-idp"];
  if (principal !== owner || (provider !== undefined && provider !== "github")) {
    respond(res, 403, "Access denied");
    return;
  }
  if (!safeMethods.has(req.method) && req.headers.origin !== origin.origin) {
    respond(res, 403, "Access denied");
    return;
  }
  if (!req.url?.startsWith("/") || req.url.startsWith("//")) {
    respond(res, 400, "Invalid request");
    return;
  }

  // Never send Easy Auth tokens, session cookies or user-supplied forwarding
  // headers to Next or through its private API rewrite.
  const nominated = new Set(String(req.headers.connection ?? "").toLowerCase().split(",").map((x) => x.trim()));
  const headers = {};
  for (const [name, value] of Object.entries(req.headers)) {
    if (hopHeaders.has(name) || nominated.has(name) ||
        name.startsWith("x-ms-") || name.startsWith("x-zumo-") ||
        name.startsWith("x-forwarded-") || name.startsWith("x-middleware-") ||
        ["authorization", "cookie", "forwarded", "host"].includes(name)) continue;
    headers[name] = value;
  }
  headers.host = origin.host;
  headers["x-forwarded-host"] = origin.host;
  headers["x-forwarded-proto"] = "https";

  const upstream = request({
    hostname: "127.0.0.1",
    port: 3001,
    path: req.url,
    method: req.method,
    headers,
  }, (reply) => {
    const out = {};
    for (const [name, value] of Object.entries(reply.headers)) {
      if (!hopHeaders.has(name)) out[name] = value;
    }
    out["cache-control"] = "private, no-store";
    res.writeHead(reply.statusCode ?? 502, out);
    reply.on("error", () => res.destroy());
    reply.pipe(res);
  });
  upstream.setTimeout(150_000, () => upstream.destroy(new Error("timeout")));
  upstream.on("error", () => {
    if (!res.headersSent) respond(res, 502, "Application unavailable");
    else res.destroy();
  });
  req.on("aborted", () => upstream.destroy());
  res.on("close", () => {
    if (!res.writableEnded) upstream.destroy();
  });
  req.pipe(upstream);
});
server.on("error", () => stop(1));
server.on("upgrade", (_req, socket) => socket.destroy());
server.on("connect", (_req, socket) => socket.destroy());

// Listen only once the loopback-only Next process can accept connections.
let ready = false;
for (let i = 0; i < 120; i++) {
  ready = await new Promise((resolve) => {
    const socket = connect({ host: "127.0.0.1", port: 3001 });
    socket.setTimeout(500);
    socket.once("connect", () => { socket.destroy(); resolve(true); });
    socket.once("error", () => { socket.destroy(); resolve(false); });
    socket.once("timeout", () => { socket.destroy(); resolve(false); });
  });
  if (ready) break;
  await delay(500);
}
if (!ready) {
  console.error("Frontend startup failed.");
  stop(1);
} else {
  server.listen(3000, "0.0.0.0");
}
