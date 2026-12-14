// Private development gateway. Not a user authentication or authorization boundary.
export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type Context = { params: Promise<{ path: string[] }> };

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

    const headers = new Headers();
    for (const name of ["accept", "content-type"]) {
      const value = request.headers.get(name);
      if (value) headers.set(name, value);
    }
    const init: RequestInit & { duplex?: "half" } = {
      method: request.method,
      headers,
      cache: "no-store",
      redirect: "manual",
      signal: AbortSignal.timeout(120_000),
    };
    if (request.method !== "GET" && request.method !== "HEAD" && request.body) {
      init.body = request.body;
      init.duplex = "half";
    }

    const upstream = await fetch(target, init);
    if (upstream.status >= 300 && upstream.status < 400 && upstream.status !== 304) {
      return Response.json({ detail: "Unexpected API redirect" }, { status: 502 });
    }
    const responseHeaders = new Headers({ "Cache-Control": "no-store" });
    for (const name of ["content-type", "content-disposition"]) {
      const value = upstream.headers.get(name);
      if (value) responseHeaders.set(name, value);
    }
    return new Response(upstream.body, {
      status: upstream.status,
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
