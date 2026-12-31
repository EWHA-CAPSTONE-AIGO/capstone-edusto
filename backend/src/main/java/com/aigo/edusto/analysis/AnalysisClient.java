package com.aigo.edusto.analysis;

import com.aigo.edusto.global.error.ApiException;
import com.aigo.edusto.global.error.ErrorCode;
import java.net.http.HttpClient;
import java.util.function.Function;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

/** Python 분석 서버 호출을 맡는 유일한 창구. */
@Component
public class AnalysisClient {

    private final RestClient client;

    public AnalysisClient(RestClient.Builder builder, AnalysisProperties properties) {
        // 분석 서버(uvicorn)가 HTTP/2 업그레이드 요청을 지원하지 않아 1.1로 고정합니다.
        HttpClient http =
                HttpClient.newBuilder()
                        .version(HttpClient.Version.HTTP_1_1)
                        .connectTimeout(properties.connectTimeout())
                        .build();
        JdkClientHttpRequestFactory factory = new JdkClientHttpRequestFactory(http);
        factory.setReadTimeout(properties.readTimeout());
        this.client = builder.baseUrl(properties.baseUrl()).requestFactory(factory).build();
    }

    /** 분석 서버가 응답하지 않으면 예외를 던집니다. */
    public void checkHealth() {
        call(c -> c.get().uri("/health").retrieve().toBodilessEntity());
    }

    private <T> T call(Function<RestClient, T> request) {
        try {
            return request.apply(client);
        } catch (ResourceAccessException e) {
            throw new ApiException(ErrorCode.ANALYSIS_UNAVAILABLE, e);
        } catch (RestClientException e) {
            throw new ApiException(ErrorCode.ANALYSIS_REJECTED, e);
        }
    }
}
