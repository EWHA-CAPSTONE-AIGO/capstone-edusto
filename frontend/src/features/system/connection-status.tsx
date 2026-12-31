"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import { queryKeys } from "@/lib/query/keys";
import type { HealthResponse } from "@/types/api";

export function ConnectionStatus() {
  const { data, error, isPending } = useQuery({
    queryKey: queryKeys.system.health(),
    queryFn: ({ signal }) => api<HealthResponse>("/api/health", { signal }),
  });

  if (isPending) return <p role="status">서버 연결을 확인하는 중입니다.</p>;
  if (error) return <p role="status">{error.message}</p>;
  return (
    <p role="status">
      백엔드 {data.backend} · 분석 서버 {data.analysis}
    </p>
  );
}
