# 저장소 작업 규칙

AI 도구와 팀원이 함께 보는 코드 작업 규칙입니다. 프로젝트 배경, 기능 정의, 데이터 원칙은 `CLAUDE.md`, 브랜치·커밋·PR 규칙은 `docs/convention.md`를 보세요.

## 구조
| 폴더 | 역할 |
| --- | --- |
| `frontend/` | Next.js + TypeScript. 화면 |
| `backend/` | Java Spring Boot. 요청 처리, 권한 검사, 심사 관리, 저장 |
| `analysis/` | Python FastAPI. F1~F6 계산, 보고서 생성 |
| `scripts/` | 데이터 수집·전처리·검증 |
| `data/`, `docs/` | 데이터(원본은 git 제외), 문서 |

## 규칙
- 요청은 `frontend` → `backend` → `analysis` 순서로만 흐릅니다. 화면에서 `analysis`를 직접 부르지 않습니다.
- DB와 파일 저장소는 `backend`만 접근합니다. `analysis`는 받은 데이터로 계산만 합니다.
- 매출·유지율·가치 계산은 `analysis`에만 둡니다. 화면과 `backend`에서 다시 계산하지 않습니다.
- 비밀 키는 각 폴더의 `.env`에만 둡니다. 새 변수를 추가하면 `.env.example`에도 이름을 적습니다.
- 이 저장소는 공개 저장소입니다. KKBox 원본과 행 단위 가공 데이터, 실제 기업 자료를 커밋하지 않습니다.

## 명령어
- `pnpm install`: 커밋 검사 도구 설치 (저장소 루트에서 한 번)
- `backend/`에서 `./gradlew build`: 백엔드 형식 검사·테스트·빌드 (실행 방법은 `backend/README.md`)
- `frontend/`에서 `pnpm lint`, `pnpm typecheck`, `pnpm build`: 프론트엔드 검사
- `analysis/`에서 `uv run ruff check .`, `uv run pytest`: 분석 서버 검사
