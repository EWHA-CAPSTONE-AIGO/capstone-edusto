"use client";

import { useEffect } from "react";

type Props = { error: unknown; retry: () => void };

export default function ErrorPage({ error, retry }: Props) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <main className="page">
      <h1>화면을 불러오지 못했습니다</h1>
      <button type="button" onClick={() => retry()}>
        다시 시도
      </button>
    </main>
  );
}
