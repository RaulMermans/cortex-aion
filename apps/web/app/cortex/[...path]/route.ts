// Private development gateway. Not a user authentication or authorization boundary.
import { request as httpRequest, type IncomingMessage } from "node:http";
import { request as httpsRequest } from "node:https";
import { Readable } from "node:stream";
import type { ReadableStream as NodeReadableStream } from "node:stream/web";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type Context = { params: Promise<{ path: string[] }> };

// Use Node's transport directly: application API reads must not participate in
// Next's patched fetch, request memoization, or development HMR cache.
function forward(target: URL, request: Request): Promise<IncomingMessage> {
  const headers: Record<string, string> = {};
  for (const name of ["accept", "content-type"]) {
    const value = request.headers.get(name);
    if (value) headers[name] = value;
  }
  return new Promise((resolve, reject) => {
    const transport = target.protocol === "https:" ? httpsRequest : httpRequest;
    const outgoing = transport(target, {
      method: request.method,
      headers,
      signal: AbortSignal.any([request.signal, AbortSignal.timeout(120_000)]),
    }, resolve);
    outgoing.on("error", reject);
    if (request.method !== "GET" && request.method !== "HEAD" && request.body) {
      const body = Readable.fromWeb(request.body as unknown as NodeReadableStream);
      body.on("error", (error) => outgoing.destroy(error));
      outgoing.on("error", () => body.destroy());
      body.pipe(outgoing);
    } else {
      outgoing.end();
    }
  });
}

async function proxy(request: Request, context: Context): Promise<Response> {
  const { path } = await context.params;
  if (path[0] !== "api" || path.some((part) => !part || part === "." || part === ".." || /[/\\]/.test(part))) {
    return Response.json({ detail: "Not found" }, { status: 404 });
  }

  try {
    const target = new URL(process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000");
    if (!["http:", "https:"].includes(target.protocol) || target.username || target.password) {
      throw new Error("Invalid API origin");
    }
    target.pathname = "/" + path.map(encodeURIComponent).join("/");
    target.search = new URL(request.url).search;
    target.hash = "";

    const upstream = await forward(target, request);
    const status = upstream.statusCode ?? 502;
    if (status >= 300 && status < 400 && status !== 304) {
      upstream.resume();
      return Response.json({ detail: "Unexpected API redirect" }, { status: 502 });
    }
    const responseHeaders = new Headers({ "Cache-Control": "no-store" });
    for (const name of ["content-type", "content-disposition", "content-encoding"]) {
      const value = upstream.headers[name];
      if (typeof value === "string") responseHeaders.set(name, value);
    }
    if (request.method === "HEAD" || [204, 205, 304].includes(status)) {
      upstream.resume();
      return new Response(null, { status, headers: responseHeaders });
    }
    return new Response(Readable.toWeb(upstream) as unknown as ReadableStream<Uint8Array>, {
      status,
      headers: responseHeaders,
    });
  } catch {
    return Response.json({ detail: "API unavailable" }, { status: 503 });
  }
}

export const GET = proxy;
export const POST = proxy;
export const PUT = proxy;
export const PATCH = proxy;
export const DELETE = proxy;
export const HEAD = proxy;
