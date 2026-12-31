export type ErrorResponse = {
  code: string;
  message: string;
  fieldErrors: { field: string; reason: string }[];
};

export type HealthResponse = { backend: "UP"; analysis: "UP" | "DOWN" };
