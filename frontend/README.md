# frontend

Next.js + TypeScript. 기업 담당자와 심사 담당자가 쓰는 화면입니다.

```bash
pnpm install   # 저장소 루트 또는 이 폴더에서
pnpm dev       # http://localhost:3000
```

백엔드 없이 화면만 볼 때는 `.env.example`을 `.env.local`로 복사하고 `NEXT_PUBLIC_API_MOCKING=enabled`로 바꿉니다.

| 폴더 (`src/`)                 | 내용                               |
| ----------------------------- | ---------------------------------- |
| `app/company`, `app/reviewer` | 기업 담당자용 / 심사 담당자용 화면 |
| `components`                  | 여러 화면에서 쓰는 컴포넌트        |
| `features`                    | 기능별 컴포넌트와 훅               |
| `lib`                         | API 클라이언트, query 설정         |
| `mocks`                       | MSW 목 API                         |
| `stores`, `types`             | 전역 상태, 공통 타입               |

검사: `pnpm lint`, `pnpm typecheck`, `pnpm format:check`, `pnpm build`
