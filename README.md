# EduSTO

**에듀테크 구독 매출 수익권의 STO 사전 심사 패키지**

> "이 회사의 구독 매출, 앞으로도 이어질까?"
> 결제·정산 기록에서 실제 반복 매출을 가려내고, 학년 전환과 수능 같은 교육 서비스 특유의 이탈 구조를 반영해, 매출 연동 수익권의 가치와 산정 근거를 정리하는 웹 서비스입니다.

이화여자대학교 컴퓨터공학 캡스톤디자인 38조 **AI고(AIGO)**

**현재 단계**: 개발 환경과 서버 간 연결을 마쳤고, 핵심 기능(F1~F6)은 개발 전입니다. 아래에서 `예정`으로 표시한 것은 아직 동작하지 않습니다.

## 📖 프로젝트 소개

구독형 에듀테크 기업이 앞으로 생길 매출의 일부를 투자자에게 나누는 조건으로 자금을 조달하려면, 약정 기간에 얼마를 나눌 수 있는지 설명해야 합니다. 월별 결제 총액만으로는 알기 어렵습니다. 첫 결제와 갱신이 섞여 있고, 학년이 바뀌거나 시험이 끝나면 구독이 한꺼번에 끊길 수 있기 때문입니다.

| 사용자 | 하는 일 |
| --- | --- |
| **기업 담당자** | 결제·정산 기록을 올려 매출 건전성을 진단받고, 수익권 조건별 가치를 확인한 뒤 심사 패키지를 제출합니다 |
| **심사 담당자** (STO 플랫폼·증권사) | 수치의 근거와 수정 이력을 검토하고, 보완을 요청하거나 같은 버전으로 다시 계산합니다 |

EduSTO는 정식 평가 의견이나 법률 판단을 제공하지 않으며, 실제 증권의 발행·거래·정산을 하지 않습니다.

## 👥 Contributors

| [@minnngo](https://github.com/minnngo) | [@csyjulia0478](https://github.com/csyjulia0478) | [@chuchu1214w](https://github.com/chuchu1214w) |
| :---: | :---: | :---: |
| <img src="https://github.com/minnngo.png" width="100" alt="minnngo 프로필"> | <img src="https://github.com/csyjulia0478.png" width="100" alt="csyjulia0478 프로필"> | <img src="https://github.com/chuchu1214w.png" width="100" alt="chuchu1214w 프로필"> |
| FE · BE | BE · Infra | BE · Data |

## 🔄 Core Flow

`예정`

1. **기록 업로드**: 사업 유형을 고르고 구독·결제·정산 CSV를 올립니다.
2. **검증·무료 진단**: 거래를 신규·갱신·해지·환불·중복으로 나누고, 결제와 정산의 차이를 설명되는 것과 미해결로 구분합니다.
3. **매출 예측**: 가입 월별 유지율로 기존 사용자 매출을 추정하고, 학년 전환과 시험 종료 시점을 반영합니다.
4. **가치 산정**: 배분 비율·기간·할인율을 입력하면 기준·낙관·비관 시나리오별 현재가치를 계산합니다.
5. **심사 패키지**: 결과와 근거를 PDF와 JSON으로 만들고, 심사 담당자가 검토·보완 요청·재계산을 합니다.

## ✨ Key Features

| ID | 기능 | 내용 | 상태 |
| --- | --- | --- | --- |
| F1 | 데이터 업로드·검증 | 출처 등급 기록, 거래 분류, 결제↔정산 대조, 원천 행까지 추적 | 예정 |
| F2 | 예측 가정 점검 | 공개 통계와 비교해 범위를 벗어나면 경고 (입력 수치는 바꾸지 않음) | 예정 |
| F3 | 구독 매출 예측 | 가입 월별 코호트 유지율, 최근 6개월을 가린 백테스트 | 예정 |
| F4 | 이탈 구조 반영 | 학습 단계가 끝나는 사용자 수와 매출 비중 계산, 양방향 검증 | 예정 |
| F5 | 수익권 가치 산정 | 시나리오별 현재가치, 할인율 민감도, 위험 표시 | 예정 |
| F6 | 사전 심사 패키지 | PDF·JSON 출력, 수정 이력, 같은 버전 재계산 | 예정 |

**지키는 원칙**

- 같은 데이터면 항상 같은 결과가 나옵니다. 숫자는 규칙·통계 기반 코드로만 계산합니다.
- 백테스트 오차(MAPE)가 15%를 넘으면 가치를 하나의 값이 아닌 범위로 보여 줍니다.
- 생성형 AI는 모의데이터 생성, 검수 보조, 결과 설명 문장에만 씁니다.

### 지원하는 사업 유형

"사용자가 언제, 왜 떠나는가"를 기준으로 나눕니다. 계산 코드는 하나이고 유형별 설정만 바꿉니다.

| 유형 | 예시 | 이탈이 몰리는 시점 | 지원 |
| --- | --- | --- | --- |
| A 학년진급형 | 초등 스마트학습, 중등 인강 | 학년·학교급 전환 | 1차 |
| B 입시형 | 대입 인강 패스 | 수능 | 1차 |
| C 자격·공시형 | 자격증·공무원·토익 인강 | 시험일·합격 발표 | 2차 |
| D 상시형 | 어학·취미 앱 | 없음 | 1차(검증용 대조군) → 2차 |

## 🛠️ Tech Stack

| 구분 | 기술 |
| --- | --- |
| Frontend | Next.js 16, React 19, TypeScript, TanStack Query, MSW |
| Backend | Java 21, Spring Boot 4.2, Spring Security, Spring Data JPA, Flyway, springdoc(Swagger) |
| Analysis | Python 3.13, FastAPI, uv |
| Database / Auth / Storage | Supabase (PostgreSQL, Auth, Storage) |
| 품질 관리 | ESLint, Prettier, Spotless, Ruff, JUnit, pytest, Husky, commitlint |
| 협업 / CI | GitHub Actions, CodeRabbit |

## 🏛️ System Architecture

```mermaid
flowchart LR
    U["기업 담당자<br/>심사 담당자"] --> F["frontend<br/>Next.js"]
    F -->|"REST API + JWT"| B["backend<br/>Spring Boot"]
    F -.->|"로그인 (예정)"| SA["Supabase Auth"]
    B -->|"토큰 검증"| SA
    B --> DB[("Supabase<br/>PostgreSQL")]
    B --> ST[("Supabase<br/>Storage")]
    B -->|"분석·보고서 요청"| A["analysis<br/>FastAPI"]
```

- 요청은 `frontend` → `backend` → `analysis` 순서로만 흐릅니다.
- DB와 파일 저장소는 `backend`만 접근합니다. `analysis`는 받은 데이터로 계산만 합니다.
- 계산 코드(`analysis/engine`)는 API와 분리해, 백테스트 스크립트에서도 같은 코드를 씁니다.

## 📂 Project Structure

```
capstone-edusto
├── frontend/          # 화면
│   └── src/
│       ├── app/       # 기업 담당자용(company), 심사 담당자용(reviewer) 화면
│       ├── features/  # 기능별 컴포넌트
│       ├── lib/       # API 클라이언트, query 설정
│       └── mocks/     # 백엔드 없이 개발할 때 쓰는 목 API
├── backend/           # 요청 처리, 권한 검사, 심사 관리, 저장
├── analysis/
│   ├── app/           # 분석 API
│   └── engine/        # F1~F6 계산 코드, 사업 유형 프로필
├── scripts/           # 데이터 수집·전처리·검증
├── data/              # 데이터 (원본은 커밋하지 않음)
└── docs/              # 계획·결정·규칙 문서
```

## 🚀 Getting Started

**준비물**: Node.js 24, pnpm 11, JDK 21, [uv](https://docs.astral.sh/uv/)

```bash
git clone https://github.com/EWHA-CAPSTONE-AIGO/capstone-edusto.git
cd capstone-edusto
pnpm install        # 프론트엔드 패키지와 커밋 검사 도구 설치
```

터미널 세 개에서 각각 실행합니다. Supabase 계정이 없어도 내장 DB로 실행됩니다.

```bash
# 1. 분석 서버 (http://localhost:8000)
cd analysis && uv sync && uv run uvicorn app.main:app --reload

# 2. 백엔드 (http://localhost:8080)
cd backend && ./gradlew bootRun --args='--spring.profiles.active=local'

# 3. 프론트엔드 (http://localhost:3000)
cd frontend && pnpm dev
```

http://localhost:3000 에 `백엔드 UP · 분석 서버 UP`이 보이면 세 서버가 모두 연결된 것입니다. 목 API를 켜 두면(`NEXT_PUBLIC_API_MOCKING=enabled`) 서버가 꺼져 있어도 `UP`으로 보이니, 끄고 프론트엔드를 다시 실행하고 열어 둔 탭은 새로고침한 뒤 확인하세요. API 문서는 http://localhost:8080/swagger-ui/index.html 에서 봅니다.

Supabase 연결과 환경 변수 등 자세한 내용은 [frontend](frontend/README.md), [backend](backend/README.md), [analysis](analysis/README.md) 문서를 참고하세요.

## 📊 Data

실제 교육기업의 결제 기록을 구하기 어려워, 공개 데이터로 개발하고 검증합니다.

| 역할 | 데이터 |
| --- | --- |
| 결제·갱신·해지의 실제 패턴 | KKBox 구독 거래, OULAD 학습·등록 기록 |
| 교육 특성 보정 | KOSIS 사교육비조사·장래인구추계, NEIS 학사일정 |
| 외부 점검·할인율 참고 | OpenDART 교육기업 분기 매출, ECOS 국고채 금리 |

원본과 행 단위 가공 데이터는 저장소에 올리지 않습니다. 출처와 이용 조건은 [데이터 계획](docs/data_plan.md)과 [확보 현황](docs/data_status.md)에 있습니다.

## 📚 Documents

| 문서 | 내용 |
| --- | --- |
| [**협업 컨벤션**](docs/convention.md) | 브랜치, 커밋, PR, 이슈 규칙 |
| [결정 기록](docs/decisions.md) | 주요 결정과 이유 |
| [데이터 계획](docs/data_plan.md) | 데이터 출처와 매핑 |
| [데이터 확보 현황](docs/data_status.md) | 데이터별 뜻, 쓰는 곳, 파일 구조, 행 수와 기간 |
| [KKBox 전처리 설명서](docs/kkbox_preprocessing.md) | 정제 규칙, 정의, 한계 |
| [KKBox 열 사전](docs/kkbox_data_dictionary.md) | 전처리 결과의 열 설명 |

## 📌 현재 구현 범위

- [x] 공개 데이터 수집, KKBox 거래 데이터 전처리
- [x] 세 서버의 기본 구조와 연결
- [x] Supabase DB·파일 저장소 연결, 로그인 토큰 검증
- [x] 커밋·코드 형식 검사와 CI 설정
- [ ] 로그인 화면, DB 테이블
- [ ] F1~F6 핵심 기능
- [ ] 배포
