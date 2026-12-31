package com.aigo.edusto.global.error;

import org.springframework.http.HttpStatus;

public enum ErrorCode {
    INVALID_REQUEST(HttpStatus.BAD_REQUEST, "요청 값이 올바르지 않습니다."),
    UNAUTHORIZED(HttpStatus.UNAUTHORIZED, "로그인이 필요합니다."),
    FORBIDDEN(HttpStatus.FORBIDDEN, "접근 권한이 없습니다."),
    NOT_FOUND(HttpStatus.NOT_FOUND, "요청한 정보를 찾을 수 없습니다."),
    ANALYSIS_REJECTED(HttpStatus.BAD_GATEWAY, "분석 서버가 요청을 처리하지 못했습니다."),
    ANALYSIS_UNAVAILABLE(HttpStatus.SERVICE_UNAVAILABLE, "분석 서버에 연결할 수 없습니다."),
    STORAGE_ERROR(HttpStatus.BAD_GATEWAY, "파일 저장소 처리에 실패했습니다."),
    INTERNAL_ERROR(HttpStatus.INTERNAL_SERVER_ERROR, "서버 오류가 발생했습니다.");

    private final HttpStatus status;
    private final String message;

    ErrorCode(HttpStatus status, String message) {
        this.status = status;
        this.message = message;
    }

    public HttpStatus status() {
        return status;
    }

    public String message() {
        return message;
    }
}
