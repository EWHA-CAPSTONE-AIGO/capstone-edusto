"""사업 유형 프로필. 엔진 코드는 하나이고 유형별 설정만 바꿔 끼웁니다."""

from enum import StrEnum


class BusinessType(StrEnum):
    """기준은 "사용자가 언제, 왜 떠나는가"입니다."""

    GRADE = "A"  # 학년진급형
    ENTRANCE = "B"  # 입시형
    CERTIFICATE = "C"  # 자격·공시형
    ALWAYS = "D"  # 상시형 (F4 대조군)
