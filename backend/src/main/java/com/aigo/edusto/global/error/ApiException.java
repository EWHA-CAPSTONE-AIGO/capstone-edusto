package com.aigo.edusto.global.error;

/** 정해진 오류 코드로 응답해야 할 때 던지는 예외. */
public class ApiException extends RuntimeException {

    private final ErrorCode code;

    public ApiException(ErrorCode code) {
        this(code, null);
    }

    public ApiException(ErrorCode code, Throwable cause) {
        super(code.message(), cause);
        this.code = code;
    }

    public ErrorCode code() {
        return code;
    }
}
