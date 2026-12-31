package com.aigo.edusto.storage;

import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties("supabase")
public record SupabaseProperties(
        @NotBlank String url, @NotBlank String serviceRoleKey, @NotBlank String bucket) {

    /** 로그에 비밀 키가 남지 않게 가립니다. */
    @Override
    public String toString() {
        return "SupabaseProperties[url=" + url + ", bucket=" + bucket + "]";
    }
}
