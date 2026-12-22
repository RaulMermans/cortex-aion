// Two profiles that cannot be combined.
// Private (default): single owner; only Azure Easy Auth ingress may supply identity.
// Public demo: anonymous visitors, and only in front of an API that says it runs the public profile.
import { spawn } from "node:child_process";
import { createServer, request } from "node:http";
import { connect } from "node:net";
import { setTimeout as delay } from "node:timers/promises";

const owner = process.env.CORTEX_WEB_ALLOWED_PRINCIPAL_ID;
const configuredOrigin = process.env.CORTEX_WEB_PUBLIC_ORIGIN;
const profile = process.env.CORTEX_WEB_PUBLIC_DEMO ?? "";
const publicDemo = profile === "1";
let origin;
try {
  origin = new URL(configuredOrigin ?? "");
  const ownerValid = owner && owner.length <= 256 && !/[,\s]/.test(owner);
  if (origin.protocol !== "https:" || origin.origin !== configuredOrigin ||
      !["", "0", "1"].includes(profile) || (publicDemo ? owner : !ownerValid)) {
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

const protective = {
  "x-content-type-options": "nosniff",
  "x-frame-options": "DENY",
  "referrer-policy": "same-origin",
  ...(publicDemo ? { "x-robots-tag": "noindex" } : {}),
};
function respond(res, status, message) {
  res.writeHead(status, {
    "content-type": "application/json; charset=utf-8",
    "cache-control": "private, no-store",
    ...protective,
  });
  res.end(JSON.stringify({ detail: message }));
}

const hopHeaders = new Set([
  "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
  "te", "trailer", "transfer-encoding", "upgrade",
]);
const safeMethods = new Set(["GET", "HEAD"]);

// Public demo only. The API enforces what visitors may do; these limits protect this process and the API behind it.
const PUBLIC_PATHS = /^\/(?:$|w\/horizon-hospitality(?:\/|$)|cortex\/api\/v1\/|_next\/static\/|brand\/|favicon\.ico$|(?:apple-)?icon\.png$|opengraph-image\.png$)/;
const VISITOR_REQUESTS_PER_MINUTE = 300;
// shortcut: counted in this process, so the demo gateway must run exactly one replica
const seen = new Map();
if (publicDemo) setInterval(() => seen.clear(), 60_000).unref();
function clientAddress(req) {
  // Azure ingress appends the address it saw, so only the last entry can be trusted.
  return String(req.headers["x-forwarded-for"] ?? "").split(",").at(-1).trim() || req.socket.remoteAddress;
}
function overLimit(req) {
  const client = clientAddress(req);
  const count = (seen.get(client) ?? 0) + 1;
  seen.set(client, count);
  return count > VISITOR_REQUESTS_PER_MINUTE;
}
function demoCookie(req) {
  return String(req.headers.cookie ?? "").match(/(?:^|;\s*)(cortex_demo=[A-Za-z0-9_-]{20,64})(?:;|$)/)?.[1];
}
let demoApiCheckedAt = 0;
async function demoApi() {
  if (Date.now() - demoApiCheckedAt < 60_000) return true;
  const reply = await fetch("http://127.0.0.1:3001/cortex/api/v1/health", { signal: AbortSignal.timeout(60_000) }).catch(() => null);
  if (reply?.headers.get("x-cortex-profile") !== "public-demo") return false;
  demoApiCheckedAt = Date.now();
  return true;
}

// A visitor has 15 seconds to send a request; the owner may upload larger files.
const server = createServer(publicDemo ? { requestTimeout: 15_000, headersTimeout: 15_000, connectionsCheckingInterval: 5_000 } : {}, (req, res) => {
  handle(req, res).catch(() => {
    if (!res.headersSent) respond(res, 500, "Request failed");
    else res.destroy();
  });
});
async function handle(req, res) {
  if (publicDemo) {
    if (overLimit(req)) {
      respond(res, 429, "Too many requests. Try again in a minute.");
      return;
    }
    // Resolved the way Next will resolve it, so dot segments and encodings cannot reach another page.
    let path;
    try {
      path = decodeURIComponent(new URL(req.url, origin).pathname);
    } catch {
      path = "";
    }
    if (!PUBLIC_PATHS.test(path) || path.includes("..") || req.url.includes("..") || path.includes("//") || path.includes("\\")) {
      respond(res, 404, "Not part of the public demonstration");
      return;
    }
    if (path.startsWith("/cortex/") && !(await demoApi())) {
      respond(res, 502, "The demonstration is starting or unavailable. Try again shortly.");
      return;
    }
    if (res.destroyed) return;
  } else {
    // No anonymous exception, including the Next rewrite and static routes.
    // Azure's auth sidecar handles /.auth endpoints before reaching this server.
    const principal = req.headers["x-ms-client-principal-id"];
    const provider = req.headers["x-ms-client-principal-idp"];
    if (principal !== owner || (provider !== undefined && provider !== "github")) {
      respond(res, 403, "Access denied");
      return;
    }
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
  // The body is passed on with its stated length. Without one, its bytes would reach Next as a second, unchecked request.
  if (req.headers["transfer-encoding"] !== undefined || nominated.has("content-length")) {
    res.setHeader("connection", "close");
    respond(res, 411, "The request must state its length");
    return;
  }
  const headers = {};
  for (const [name, value] of Object.entries(req.headers)) {
    if (hopHeaders.has(name) || nominated.has(name) ||
        name.startsWith("x-ms-") || name.startsWith("x-zumo-") ||
        name.startsWith("x-forwarded-") || name.startsWith("x-middleware-") || name.startsWith("x-cortex-") ||
        ["authorization", "cookie", "forwarded", "host"].includes(name)) continue;
    headers[name] = value;
  }
  headers.host = origin.host;
  headers["x-forwarded-host"] = origin.host;
  headers["x-forwarded-proto"] = "https";
  if (publicDemo) headers["x-cortex-client"] = clientAddress(req);
  if (publicDemo && demoCookie(req)) headers.cookie = demoCookie(req);

  const upstream = request({
    hostname: "127.0.0.1",
    port: 3001,
    path: req.url,
    method: req.method,
    headers,
    // One connection per request: nothing one client sends can touch another client's exchange.
    agent: false,
  }, (reply) => {
    const out = { ...protective };
    for (const [name, value] of Object.entries(reply.headers)) {
      if (!hopHeaders.has(name)) out[name] = value;
    }
    if (publicDemo && req.url.startsWith("/cortex/") && reply.headers["x-cortex-profile"] !== "public-demo") {
      demoApiCheckedAt = 0;
      reply.destroy();
      respond(res, 502, "The demonstration is unavailable.");
      return;
    }
    if (!publicDemo || !req.url.startsWith("/_next/static/")) out["cache-control"] = "private, no-store";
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
}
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
