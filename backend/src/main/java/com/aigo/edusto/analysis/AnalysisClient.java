package com.aigo.edusto.analysis;

import com.aigo.edusto.global.error.ApiException;
import com.aigo.edusto.global.error.ErrorCode;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.function.Function;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

/** Python 분석 서버 호출을 맡는 유일한 창구. */
@Component
public class AnalysisClient {

    /** 분석·보고서 요청용. */
    private final RestClient client;

    /** 상태 확인용. 응답 제한 시간이 짧습니다. */
    private final RestClient healthClient;

    public AnalysisClient(RestClient.Builder builder, AnalysisProperties properties) {
        // 분석 서버(uvicorn)가 HTTP/2 업그레이드 요청을 지원하지 않아 1.1로 고정합니다.
        HttpClient http =
                HttpClient.newBuilder()
                        .version(HttpClient.Version.HTTP_1_1)
                        .connectTimeout(properties.connectTimeout())
                        .build();
        RestClient.Builder base = builder.baseUrl(properties.baseUrl());
        this.client = build(base, http, properties.readTimeout());
        this.healthClient = build(base, http, properties.healthTimeout());
    }

    private static RestClient build(
            RestClient.Builder base, HttpClient http, Duration readTimeout) {
        JdkClientHttpRequestFactory factory = new JdkClientHttpRequestFactory(http);
        factory.setReadTimeout(readTimeout);
        return base.clone().requestFactory(factory).build();
    }

    /** 분석 서버가 응답하지 않으면 예외를 던집니다. */
    public void checkHealth() {
        call(healthClient, c -> c.get().uri("/health").retrieve().toBodilessEntity());
    }

    private <T> T call(RestClient target, Function<RestClient, T> request) {
        try {
            return request.apply(target);
        } catch (ResourceAccessException e) {
            throw new ApiException(ErrorCode.ANALYSIS_UNAVAILABLE, e);
        } catch (RestClientException e) {
            throw new ApiException(ErrorCode.ANALYSIS_REJECTED, e);
        }
    }
}
