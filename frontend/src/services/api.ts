export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly code?: string,
    public readonly detailStatus?: string,
    public readonly reason?: string | null,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export async function apiRequest<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const response = await fetch(path, {
    credentials: "include",
    ...init,
    headers: {
      ...(init.body instanceof FormData
        ? {}
        : { "Content-Type": "application/json" }),
      ...init.headers,
    },
  });
  if (!response.ok) {
    const body = (await response.json().catch(() => ({}))) as {
      detail?:
        | string
        | {
            code?: string;
            status?: string;
            reason?: string | null;
            message?: string;
          };
    };
    const detail = body.detail;
    const message =
      typeof detail === "string"
        ? detail
        : detail?.message ?? "请求失败，请稍后重试";
    throw new ApiError(
      message,
      response.status,
      typeof detail === "object" ? detail?.code : undefined,
      typeof detail === "object" ? detail?.status : undefined,
      typeof detail === "object" ? detail?.reason : undefined,
    );
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export function jsonBody(value: unknown): RequestInit {
  return {
    method: "POST",
    body: JSON.stringify(value),
  };
}
