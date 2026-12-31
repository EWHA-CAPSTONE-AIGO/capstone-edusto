"use client";

type Props = { error: unknown; retry: () => void };

/** 최상위 레이아웃에서 오류가 났을 때 쓰는 화면. 레이아웃을 대신하므로 html, body를 직접 그립니다. */
export default function GlobalError({ retry }: Props) {
  return (
    <html lang="ko">
      <body>
        <h1>화면을 불러오지 못했습니다</h1>
        <button type="button" onClick={() => retry()}>
          다시 시도
        </button>
      </body>
    </html>
  );
}
