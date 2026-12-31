import type { ErrorResponse } from "@/types/api";

const BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8080";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly fieldErrors: ErrorResponse["fieldErrors"] = [],
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type Options = Omit<RequestInit, "body"> & { json?: unknown; body?: FormData; token?: string };

/** 백엔드 호출 공통 함수. 실패하면 항상 ApiError를 던집니다. */
export async function api<T>(path: `/api/${string}`, options: Options = {}): Promise<T> {
  const { json, token, headers: initHeaders, body, ...init } = options;
  const headers = new Headers(initHeaders);
  if (json !== undefined) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);

  let response: Response;
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      ...init,
      headers,
      body: json !== undefined ? JSON.stringify(json) : body,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(0, "NETWORK_ERROR", "서버에 연결할 수 없습니다.");
  }

  if (!response.ok) {
    const data = (await response.json().catch(() => null)) as ErrorResponse | null;
    throw new ApiError(
      response.status,
      data?.code ?? "UNKNOWN",
      data?.message ?? "요청을 처리하지 못했습니다.",
      data?.fieldErrors,
    );
  }
  const text = await response.text();
  return (text ? JSON.parse(text) : undefined) as T;
}
