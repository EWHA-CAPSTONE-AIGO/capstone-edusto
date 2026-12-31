package com.aigo.edusto.analysis;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatCode;
import static org.assertj.core.api.Assertions.catchThrowableOfType;

import com.aigo.edusto.global.error.ApiException;
import com.aigo.edusto.global.error.ErrorCode;
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.time.Duration;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class AnalysisClientTest {

    private HttpServer server;
    private volatile int status = 200;
    private volatile long delayMillis = 0;

    @BeforeEach
    void start() throws Exception {
        server = HttpServer.create(new InetSocketAddress("localhost", 0), 0);
        server.createContext(
                "/health",
                exchange -> {
                    try {
                        Thread.sleep(delayMillis);
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                    }
                    exchange.sendResponseHeaders(status, -1);
                    exchange.close();
                });
        server.start();
    }

    @AfterEach
    void stop() {
        server.stop(0);
    }

    private AnalysisClient client() {
        return new AnalysisClient(
                RestClient.builder(),
                new AnalysisProperties(
                        "http://localhost:" + server.getAddress().getPort(),
                        Duration.ofMillis(300),
                        Duration.ofSeconds(10),
                        Duration.ofMillis(300)));
    }

    private ErrorCode failure() {
        return catchThrowableOfType(ApiException.class, () -> client().checkHealth()).code();
    }

    @Test
    void 정상_응답이면_예외가_없다() {
        assertThatCode(() -> client().checkHealth()).doesNotThrowAnyException();
    }

    @Test
    void 오류_응답과_시간_초과를_구분한다() {
        status = 500;
        assertThat(failure()).isEqualTo(ErrorCode.ANALYSIS_REJECTED);
        status = 200;
        delayMillis = 1500;
        assertThat(failure()).isEqualTo(ErrorCode.ANALYSIS_UNAVAILABLE);
    }
}
