// 커밋 메시지 규칙: "타입: 작업 내용 [#이슈번호]" (README.md 협업 컨벤션 3번)
export default {
  parserPreset: {
    parserOpts: {
      headerPattern: /^(\w+): (.+) \[#(\d+)\]$/,
      headerCorrespondence: ["type", "subject", "ticket"],
    },
  },
  plugins: [
    {
      rules: {
        "header-format": ({ type, subject, ticket }) => [
          Boolean(type && subject && ticket),
          '"타입: 작업 내용 [#이슈번호]" 형식으로 써 주세요. 예: Feat: 로그인 페이지 구현 [#7]',
        ],
      },
    },
  ],
  rules: {
    "header-format": [2, "always"],
    "type-enum": [
      2,
      "always",
      ["Feat", "Fix", "Refactor", "Design", "Chore", "Hotfix"],
    ],
    "subject-max-length": [2, "always", 50],
    "body-leading-blank": [2, "always"],
  },
};
