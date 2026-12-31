package com.aigo.edusto.storage;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.aigo.edusto.global.error.ApiException;
import com.aigo.edusto.global.error.ErrorCode;
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

class StorageClientTest {

    private final Map<String, byte[]> files = new ConcurrentHashMap<>();
    private HttpServer server;
    private StorageClient client;

    @BeforeEach
    void start() throws Exception {
        server = HttpServer.create(new InetSocketAddress("localhost", 0), 0);
        server.createContext(
                "/storage/v1/object/bucket/",
                exchange -> {
                    String path = exchange.getRequestURI().getPath();
                    byte[] body = exchange.getRequestBody().readAllBytes();
                    boolean authorized =
                            "key".equals(exchange.getRequestHeaders().getFirst("apikey"));
                    byte[] response = new byte[0];
                    int status = authorized ? 200 : 401;
                    if (exchange.getRequestMethod().equals("POST")) {
                        if (files.putIfAbsent(path, body) != null) {
                            status = 400;
                        }
                    } else if (files.containsKey(path)) {
                        response = files.get(path);
                    } else {
                        status = 404;
                    }
                    exchange.sendResponseHeaders(
                            status, response.length == 0 ? -1 : response.length);
                    if (response.length > 0) {
                        exchange.getResponseBody().write(response);
                    }
                    exchange.close();
                });
        server.start();
        client =
                new StorageClient(
                        RestClient.builder(),
                        new SupabaseProperties(
                                "http://localhost:" + server.getAddress().getPort(),
                                "key",
                                "bucket"));
    }

    @AfterEach
    void stop() {
        server.stop(0);
    }

    @Test
    void 올린_파일을_그대로_받고_덮어쓰지_않는다() {
        byte[] content = "금액,날짜".getBytes(java.nio.charset.StandardCharsets.UTF_8);
        client.upload("cases/1/original.csv", content, MediaType.parseMediaType("text/csv"));

        assertThat(files).containsKey("/storage/v1/object/bucket/cases/1/original.csv");
        assertThat(client.download("cases/1/original.csv")).isEqualTo(content);
        assertThatThrownBy(
                        () -> client.upload("cases/1/original.csv", content, MediaType.TEXT_PLAIN))
                .isInstanceOf(ApiException.class);
    }

    @Test
    void 빈_파일은_빈_배열로_받는다() {
        client.upload("cases/1/empty.csv", new byte[0], MediaType.TEXT_PLAIN);

        assertThat(client.download("cases/1/empty.csv")).isEmpty();
    }

    @Test
    void Supabase가_거부하는_한글_경로를_미리_막는다() {
        assertThatThrownBy(
                        () -> client.upload("cases/1/결제 내역.csv", new byte[1], MediaType.TEXT_PLAIN))
                .hasFieldOrPropertyWithValue("code", ErrorCode.INVALID_REQUEST);
        assertThat(files).isEmpty();
    }

    @Test
    void 상위_폴더로_벗어나는_경로를_막는다() {
        assertThatThrownBy(() -> client.download("cases/../../other/file"))
                .hasFieldOrPropertyWithValue("code", ErrorCode.INVALID_REQUEST);
    }
}
