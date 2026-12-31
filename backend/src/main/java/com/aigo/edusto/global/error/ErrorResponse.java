package com.aigo.edusto.global.error;

import java.util.List;

/** 모든 오류 응답의 공통 형식. 성공 응답은 감싸지 않고 데이터를 그대로 반환합니다. */
public record ErrorResponse(String code, String message, List<FieldError> fieldErrors) {

    public record FieldError(String field, String reason) {}

    public static ErrorResponse of(ErrorCode code) {
        return new ErrorResponse(code.name(), code.message(), List.of());
    }
}
