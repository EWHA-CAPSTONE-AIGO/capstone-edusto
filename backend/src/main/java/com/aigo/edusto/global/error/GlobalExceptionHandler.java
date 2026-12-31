package com.aigo.edusto.global.error;

import java.util.List;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.AuthenticationException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;

@RestControllerAdvice
public class GlobalExceptionHandler extends ResponseEntityExceptionHandler {

    private static final Logger log = LoggerFactory.getLogger(GlobalExceptionHandler.class);

    @ExceptionHandler(ApiException.class)
    ResponseEntity<ErrorResponse> handleApi(ApiException e) {
        if (e.code().status().is5xxServerError()) {
            log.error("{}", e.code(), e);
        }
        return ResponseEntity.status(e.code().status()).body(ErrorResponse.of(e.code()));
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ErrorResponse> handleUnexpected(Exception e) throws Exception {
        // 인증·권한 예외는 Spring Security가 401·403으로 처리하게 넘깁니다.
        if (e instanceof AccessDeniedException || e instanceof AuthenticationException) {
            throw e;
        }
        log.error("처리하지 못한 예외", e);
        return ResponseEntity.internalServerError()
                .body(ErrorResponse.of(ErrorCode.INTERNAL_ERROR));
    }

    @Override
    protected ResponseEntity<Object> handleMethodArgumentNotValid(
            MethodArgumentNotValidException e,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {
        List<ErrorResponse.FieldError> fields =
                e.getBindingResult().getFieldErrors().stream()
                        .map(f -> new ErrorResponse.FieldError(f.getField(), f.getDefaultMessage()))
                        .toList();
        ErrorCode code = ErrorCode.INVALID_REQUEST;
        return ResponseEntity.badRequest()
                .body(new ErrorResponse(code.name(), code.message(), fields));
    }

    /** Spring이 직접 처리하는 오류(잘못된 경로, 지원하지 않는 메서드 등)도 같은 형식으로 바꿉니다. */
    @Override
    protected ResponseEntity<Object> handleExceptionInternal(
            Exception e,
            Object body,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {
        ErrorCode code = ErrorCode.INVALID_REQUEST;
        if (status.is5xxServerError()) {
            log.error("요청 처리 실패", e);
            code = ErrorCode.INTERNAL_ERROR;
        } else if (status.value() == HttpStatus.NOT_FOUND.value()) {
            code = ErrorCode.NOT_FOUND;
        }
        return new ResponseEntity<>(ErrorResponse.of(code), headers, status);
    }
}
