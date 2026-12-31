package com.aigo.edusto.storage;

import com.aigo.edusto.global.error.ApiException;
import com.aigo.edusto.global.error.ErrorCode;
import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.Arrays;
import java.util.regex.Pattern;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.util.UriComponentsBuilder;

/**
 * Supabase Storage 비공개 버킷에 파일을 올리고 받습니다. 경로 예: {@code cases/12/original.csv}
 *
 * <p>Supabase가 한글 경로를 거부하므로 경로에는 영문·숫자만 쓰고, 사용자가 올린 파일 이름은 DB에 따로 저장합니다.
 */
@Component
public class StorageClient {

    private static final Pattern SEGMENT = Pattern.compile("[A-Za-z0-9._-]+");

    private final RestClient client;
    private final SupabaseProperties properties;

    public StorageClient(RestClient.Builder builder, SupabaseProperties properties) {
        JdkClientHttpRequestFactory factory =
                new JdkClientHttpRequestFactory(
                        HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(3)).build());
        factory.setReadTimeout(Duration.ofSeconds(30));
        this.properties = properties;
        // 새 비밀 키(sb_secret_...)는 JWT가 아니므로 Authorization이 아닌 apikey 헤더로만 보냅니다.
        this.client =
                builder.requestFactory(factory)
                        .defaultHeader("apikey", properties.secretKey())
                        .build();
    }

    /** 같은 경로에 파일이 이미 있으면 덮어쓰지 않고 실패합니다. 원본을 보존하기 위함입니다. */
    public void upload(String path, byte[] content, MediaType contentType) {
        try {
            client.post()
                    .uri(objectUri(path))
                    .contentType(contentType)
                    .body(content)
                    .retrieve()
                    .toBodilessEntity();
        } catch (RestClientException e) {
            throw new ApiException(ErrorCode.STORAGE_ERROR, e);
        }
    }

    public byte[] download(String path) {
        try {
            byte[] body = client.get().uri(objectUri(path)).retrieve().body(byte[].class);
            return body == null ? new byte[0] : body; // 빈 파일이면 null이 옵니다.
        } catch (RestClientException e) {
            throw new ApiException(ErrorCode.STORAGE_ERROR, e);
        }
    }

    private URI objectUri(String path) {
        String[] segments = path.split("/", -1);
        if (Arrays.stream(segments)
                .anyMatch(s -> !SEGMENT.matcher(s).matches() || s.equals(".") || s.equals(".."))) {
            throw new IllegalArgumentException("잘못된 저장 경로입니다.");
        }
        return UriComponentsBuilder.fromUriString(properties.url())
                .pathSegment("storage", "v1", "object", properties.bucket())
                .pathSegment(segments)
                .encode()
                .build()
                .toUri();
    }
}
