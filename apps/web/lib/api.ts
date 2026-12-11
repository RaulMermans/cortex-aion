const SERVER_API = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000";

export function apiUrl(path: string): string {
  const normalized = path.startsWith("/") ? path : `/${path}`;
  if (typeof window === "undefined") {
    return `${SERVER_API}${normalized}`;
  }
  return `/cortex${normalized}`;
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(apiUrl(path), {
    cache: "no-store",
    ...init,
    headers: { Accept: "application/json", ...init?.headers },
  });
  if (!response.ok) {
    throw new ApiError(
      response.status === 503
        ? "Investigation unavailable. Check server configuration and Azure access."
        : `Request failed (${response.status}).`,
      response.status,
    );
  }
  return (await response.json()) as T;
}
