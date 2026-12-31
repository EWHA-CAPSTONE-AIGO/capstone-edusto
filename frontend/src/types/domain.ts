/** 사업 유형. 기준은 "사용자가 언제, 왜 떠나는가"입니다. */
export const BUSINESS_TYPES = {
  A: "학년진급형",
  B: "입시형",
  C: "자격·공시형",
  D: "상시형",
} as const;
export type BusinessType = keyof typeof BUSINESS_TYPES;
