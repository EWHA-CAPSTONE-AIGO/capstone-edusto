# analysis

Python FastAPI. F1~F6 계산과 보고서 생성을 맡습니다.

패키지 관리 도구 [uv](https://docs.astral.sh/uv/)가 필요합니다 (`brew install uv`). Python 3.13은 uv가 알아서 받습니다.

```bash
uv sync                                    # 설치
uv run uvicorn app.main:app --reload       # http://localhost:8000/docs
uv run ruff check . && uv run ruff format --check . && uv run pytest   # 검사
```

| 폴더 | 내용 |
| --- | --- |
| `app/` | API. 요청을 받아 `engine`을 부릅니다 |
| `engine/` | 계산 코드. FastAPI와 DB를 쓰지 않습니다 (Ruff가 검사) |
| `engine/profiles/` | 사업 유형 A~D 프로필 |

백테스트 스크립트에서 엔진을 쓸 때는 이 폴더에서 `uv run python ../scripts/파일.py`로 실행합니다.
