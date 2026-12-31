package com.aigo.edusto.global;

import static org.assertj.core.api.Assertions.assertThat;

import com.aigo.edusto.global.security.SupabaseRoleConverter;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.Jwt;

class SupabaseRoleConverterTest {

    private final SupabaseRoleConverter converter = new SupabaseRoleConverter();

    private static Jwt jwt(String claim, String role) {
        return Jwt.withTokenValue("t")
                .header("alg", "ES256")
                .claim(claim, Map.of("role", role))
                .build();
    }

    @Test
    void app_metadata의_정해진_역할만_인정한다() {
        assertThat(converter.convert(jwt("app_metadata", "reviewer")))
                .extracting("authority")
                .containsExactly("ROLE_REVIEWER");
        assertThat(converter.convert(jwt("app_metadata", "admin"))).isEmpty();
        assertThat(converter.convert(jwt("user_metadata", "reviewer"))).isEmpty();
    }
}
