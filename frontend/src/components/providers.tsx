"use client";

import { QueryClientProvider } from "@tanstack/react-query";
import { ReactQueryDevtools } from "@tanstack/react-query-devtools";
import { type ReactNode, useState } from "react";

import { createQueryClient } from "@/lib/query/client";
import { MockGate } from "@/mocks/mock-gate";

export function Providers({ children }: { children: ReactNode }) {
  const [queryClient] = useState(createQueryClient);
  return (
    <QueryClientProvider client={queryClient}>
      <MockGate>{children}</MockGate>
      <ReactQueryDevtools />
    </QueryClientProvider>
  );
}
