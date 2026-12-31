# backend

Java 21 + Spring Boot. 웹 요청 처리, 권한 검사, 심사 관리, DB·파일 저장을 맡습니다.

## 실행

`backend/` 폴더에서 실행합니다.

```bash
# Supabase 없이 실행 (내장 DB, 서버를 끄면 데이터가 사라짐)
./gradlew bootRun --args='--spring.profiles.active=local'

# Supabase에 연결해 실행 (.env.example을 .env로 복사하고 값을 채운 뒤)
./gradlew bootRun
```

- 연결 확인: http://localhost:8080/api/health
- API 문서: http://localhost:8080/swagger-ui/index.html

## 검사

```bash
./gradlew spotlessApply   # 코드 정리
./gradlew build           # 형식 검사 + 테스트 + 빌드
```

## 패키지 (`com.aigo.edusto`)

| 패키지 | 역할 |
| --- | --- |
| `submission` | 자료 접수 |
| `run` | 분석 실행·재계산 |
| `review` | 심사 관리 |
| `report` | 결과 조회·내려받기 |
| `analysis` | Python 분석 서버 호출 |
| `storage` | Supabase Storage |
| `global` | 보안, 공통 오류 형식, 설정 |

## 규칙

- 성공 응답은 데이터를 그대로, 오류 응답은 `{ code, message, fieldErrors }` 형식으로 보냅니다. 오류는 `ApiException`에 `ErrorCode`를 담아 던집니다.
- 테이블은 `src/main/resources/db/migration/V1__설명.sql` 형식의 Flyway 파일로만 바꿉니다. 병합된 파일은 고치지 않고 새 번호를 추가합니다.
- 테이블은 `public`이 아닌 `edusto` 스키마에 만듭니다. `public`은 Supabase 공개 API로 노출될 수 있습니다.
- 역할은 Supabase 사용자의 `app_metadata.role` 값(`company`, `reviewer`)으로 구분합니다. 사용자가 고칠 수 있는 `user_metadata`는 쓰지 않습니다.
