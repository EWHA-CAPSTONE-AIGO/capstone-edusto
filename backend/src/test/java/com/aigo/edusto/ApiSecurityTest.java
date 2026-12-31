package com.aigo.edusto;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.ECDSASigner;
import com.nimbusds.jose.jwk.Curve;
import com.nimbusds.jose.jwk.ECKey;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.gen.ECKeyGenerator;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Date;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class ApiSecurityTest {

    private static HttpServer supabase;
    private static ECKey key;
    private static String supabaseUrl;

    @Autowired private MockMvc mvc;

    @DynamicPropertySource
    static void startFakeSupabase(DynamicPropertyRegistry registry) throws Exception {
        key = new ECKeyGenerator(Curve.P_256).keyID("test").generate();
        byte[] jwks = new JWKSet(key.toPublicJWK()).toString().getBytes(StandardCharsets.UTF_8);
        supabase = HttpServer.create(new InetSocketAddress("localhost", 0), 0);
        supabase.createContext(
                "/auth/v1/.well-known/jwks.json",
                exchange -> {
                    exchange.getResponseHeaders().add("Content-Type", "application/json");
                    exchange.sendResponseHeaders(200, jwks.length);
                    exchange.getResponseBody().write(jwks);
                    exchange.close();
                });
        supabase.start();
        supabaseUrl = "http://localhost:" + supabase.getAddress().getPort();
        registry.add("supabase.url", () -> supabaseUrl);
    }

    @AfterAll
    static void stop() {
        supabase.stop(0);
    }

    private static String token(ECKey signingKey, String issuer, String audience, long seconds)
            throws Exception {
        JWTClaimsSet claims =
                new JWTClaimsSet.Builder()
                        .subject("user-1")
                        .issuer(issuer)
                        .audience(audience)
                        .expirationTime(Date.from(Instant.now().plusSeconds(seconds)))
                        .build();
        SignedJWT jwt =
                new SignedJWT(
                        new JWSHeader.Builder(JWSAlgorithm.ES256).keyID("test").build(), claims);
        jwt.sign(new ECDSASigner(signingKey));
        return "Bearer " + jwt.serialize();
    }

    private void expect(String token, int status) throws Exception {
        mvc.perform(get("/api/unknown").header("Authorization", token))
                .andExpect(status().is(status));
    }

    @Test
    void 상태_확인은_로그인_없이_된다() throws Exception {
        mvc.perform(get("/api/health"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.backend").value("UP"))
                .andExpect(jsonPath("$.analysis").value("DOWN"));
    }

    @Test
    void 토큰이_없으면_공통_형식의_401을_준다() throws Exception {
        mvc.perform(get("/api/unknown"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.code").value("UNAUTHORIZED"));
    }

    @Test
    void 로그인_후_없는_주소는_공통_형식의_404를_준다() throws Exception {
        mvc.perform(get("/api/unknown").with(jwt()))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("NOT_FOUND"));
    }

    @Test
    void 올바른_토큰만_통과한다() throws Exception {
        String issuer = supabaseUrl + "/auth/v1";
        ECKey otherKey = new ECKeyGenerator(Curve.P_256).keyID("test").generate();

        expect(token(key, issuer, "authenticated", 600), 404); // 인증 통과 후 없는 주소
        expect(token(key, issuer, "authenticated", -600), 401); // 만료
        expect(token(key, "https://other.example", "authenticated", 600), 401); // 발급자 다름
        expect(token(key, issuer, "other", 600), 401); // 대상 다름
        expect(token(otherKey, issuer, "authenticated", 600), 401); // 서명 위조
    }

    @Test
    void 허용한_화면_주소만_CORS를_통과한다() throws Exception {
        mvc.perform(
                        options("/api/health")
                                .header("Origin", "http://localhost:3000")
                                .header("Access-Control-Request-Method", "GET"))
                .andExpect(status().isOk())
                .andExpect(header().string("Access-Control-Allow-Origin", "http://localhost:3000"));
        mvc.perform(
                        options("/api/health")
                                .header("Origin", "https://evil.example")
                                .header("Access-Control-Request-Method", "GET"))
                .andExpect(status().isForbidden())
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
                .andExpect(jsonPath("$.code").value("FORBIDDEN"));
    }
}
