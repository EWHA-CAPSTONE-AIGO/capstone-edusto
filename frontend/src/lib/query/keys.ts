/** query key는 여기서만 만듭니다. 형식: [기능, 종류, 조건] */
export const queryKeys = {
  system: { health: () => ["system", "health"] as const },
};
