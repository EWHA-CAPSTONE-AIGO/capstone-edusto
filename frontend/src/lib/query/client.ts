import { QueryClient } from "@tanstack/react-query";

import { ApiError } from "@/lib/api/client";

export function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        // 4xx는 다시 보내도 결과가 같으므로 연결 실패와 5xx만 한 번 더 시도합니다.
        retry: (count, error) =>
          count < 1 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
      },
    },
  });
}
