"""분석 서버 진입점. backend(Spring Boot)만 호출합니다."""

from fastapi import FastAPI, HTTPException

app = FastAPI(title="EduSTO Analysis", version="0.0.1")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "UP"}


@app.post("/analyze", status_code=501)
def analyze() -> None:
    """F1~F5 계산. 요청·응답 형식을 정한 뒤 구현합니다."""
    raise HTTPException(status_code=501, detail="아직 구현하지 않은 기능입니다.")


@app.post("/reports", status_code=501)
def reports() -> None:
    """F6 PDF·JSON 생성. 요청·응답 형식을 정한 뒤 구현합니다."""
    raise HTTPException(status_code=501, detail="아직 구현하지 않은 기능입니다.")
