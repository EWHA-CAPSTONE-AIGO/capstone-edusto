import { http, HttpResponse } from "msw";

import type { HealthResponse } from "@/types/api";

export const handlers = [
  http.get("*/api/health", () =>
    HttpResponse.json<HealthResponse>({ backend: "UP", analysis: "UP" }),
  ),
];
