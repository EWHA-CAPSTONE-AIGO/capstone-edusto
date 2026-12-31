"use client";

import { type ReactNode, useEffect, useState } from "react";

const ENABLED = process.env.NEXT_PUBLIC_API_MOCKING === "enabled";

/** 목 API를 켰을 때, 준비가 끝난 뒤에 화면을 그립니다. 껐을 때는 아무 일도 하지 않습니다. */
export function MockGate({ children }: { children: ReactNode }) {
  const [ready, setReady] = useState(!ENABLED);

  useEffect(() => {
    // window 검사가 있어야 브라우저 전용 코드인 msw/browser가 서버 빌드에서 빠집니다.
    if (!ENABLED || typeof window === "undefined") return;
    import("./browser")
      .then(({ worker }) => worker.start({ onUnhandledFrame: "bypass" }))
      .catch((error: unknown) => console.error("목 API를 시작하지 못했습니다.", error))
      .finally(() => setReady(true));
  }, []);

  return ready ? children : null;
}
