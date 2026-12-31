package com.aigo.edusto.global.security;

import java.util.Collection;
import java.util.List;
import java.util.Map;
import org.springframework.core.convert.converter.Converter;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;

/**
 * Supabase 토큰의 {@code app_metadata.role}을 권한으로 바꿉니다.
 *
 * <p>{@code user_metadata}는 사용자가 직접 고칠 수 있으므로 권한 판단에 쓰지 않습니다.
 */
public class SupabaseRoleConverter implements Converter<Jwt, Collection<GrantedAuthority>> {

    private static final Map<String, String> ROLES =
            Map.of("company", "ROLE_COMPANY", "reviewer", "ROLE_REVIEWER");

    @Override
    public Collection<GrantedAuthority> convert(Jwt jwt) {
        if (jwt.getClaims().get("app_metadata") instanceof Map<?, ?> metadata
                && metadata.get("role") instanceof String role
                && ROLES.containsKey(role)) {
            return List.of(new SimpleGrantedAuthority(ROLES.get(role)));
        }
        return List.of();
    }
}
