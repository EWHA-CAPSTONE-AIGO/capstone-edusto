package com.aigo.edusto.system;

import com.aigo.edusto.analysis.AnalysisClient;
import com.aigo.edusto.global.error.ApiException;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class HealthController {

    private final AnalysisClient analysisClient;

    public HealthController(AnalysisClient analysisClient) {
        this.analysisClient = analysisClient;
    }

    public record HealthResponse(String backend, String analysis) {}

    /** 화면 → 백엔드 → 분석 서버 연결을 확인합니다. */
    @GetMapping("/api/health")
    HealthResponse health() {
        try {
            analysisClient.checkHealth();
            return new HealthResponse("UP", "UP");
        } catch (ApiException e) {
            return new HealthResponse("UP", "DOWN");
        }
    }
}
