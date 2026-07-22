/**
 * Typed fetch wrapper for the KIRA backend API.
 *
 * Centralizes base URL, JSON handling, auth-token injection, and the standard
 * error envelope ({ error: { code, message, details } }). Feature hooks build
 * on top of this in later phases.
 */

// In prod the web + API are served same-origin behind Caddy, so a relative
// "/api/v1" works on any domain — no rebuild per host. Local dev overrides
// via NEXT_PUBLIC_API_BASE_URL (see docker-compose.yml).
export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL || "/api/v1";

export interface ApiErrorBody {
  code: string;
  message: string;
  details?: unknown;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details?: unknown;

  constructor(status: number, body: ApiErrorBody) {
    super(body.message);
    this.name = "ApiError";
    this.status = status;
    this.code = body.code;
    this.details = body.details;
  }
}

export interface RequestOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  token?: string | null;
}

export async function apiFetch<T>(
  path: string,
  { body, token, headers, ...init }: RequestOptions = {},
): Promise<T> {
  const finalHeaders = new Headers(headers);
  if (body !== undefined && !finalHeaders.has("Content-Type")) {
    finalHeaders.set("Content-Type", "application/json");
  }
  if (token) {
    finalHeaders.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: finalHeaders,
    body: body === undefined ? undefined : JSON.stringify(body),
  });

  if (!response.ok) {
    let parsed: { error?: ApiErrorBody } | null = null;
    try {
      parsed = await response.json();
    } catch {
      // non-JSON error body
    }
    throw new ApiError(
      response.status,
      parsed?.error ?? { code: "unknown", message: response.statusText },
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

/**
 * Consume a Server-Sent Events stream, invoking `onEvent` for each parsed JSON
 * `data:` payload. Used by KIRA's progressive thinking + answer stream.
 */
export async function streamSSE(
  path: string,
  body: unknown,
  onEvent: (data: unknown) => void,
  token?: string | null,
): Promise<void> {
  const finalHeaders = new Headers({ "Content-Type": "application/json" });
  if (token) finalHeaders.set("Authorization", `Bearer ${token}`);

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "POST",
    headers: finalHeaders,
    body: JSON.stringify(body),
  });
  if (!response.ok || !response.body) {
    throw new Error(`Stream failed: ${response.status}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let nl: number;
    while ((nl = buffer.indexOf("\n")) >= 0) {
      const line = buffer.slice(0, nl).trim();
      buffer = buffer.slice(nl + 1);
      if (!line.startsWith("data:")) continue;
      const payload = line.slice(5).trim();
      if (payload === "[DONE]") return;
      try {
        onEvent(JSON.parse(payload));
      } catch {
        // ignore malformed keep-alive lines
      }
    }
  }
}
