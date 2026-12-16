# DateFlow Backend API

> **AI 기반 개인화 데이트 코스 추천 서비스 백엔드 API 서버**

## 프로젝트 개요

사용자의 취향(분위기, 음식, 예산, 기피 요소)과 기상청 단기예보, 장소 간 이동 시간을 결합하여 데이트 코스를 제안하는 FastAPI 기반 백엔드 API 서버입니다.

## 배경과 내 역할

- 캡스톤(5인 팀, 2026.03.18 ~ 06.10) 프로젝트 DateFlow에서 백엔드 API(B1) 파트를 담당했고, 본인이 작성한 코드만 분리해 저장한 저장소입니다.
- 담당 범위: 인증, 사용자 취향 관리, 코스 생성·채팅 API, 기상청 단기예보 연동
- 구현에는 AI 코딩 도구를 활용했으며, 코드 검토와 동작 확인, 설정 보안 개선(JWT 서명 키 기본값 제거)은 직접 수행했습니다.

## 기술 스택

- **Framework:** Python 3, FastAPI, Uvicorn
- **Database & ORM:** SQLite, SQLAlchemy
- **Validation & Security:** Pydantic v2, JWT (`python-jose`), `bcrypt` (`passlib`)
- **External API & Async HTTP:** `httpx` (기상청 단기예보 API, 카카오 모빌리티·로컬 API)

## 아키텍처 및 주요 기능

1. **인증 및 보안 (`/auth`)**
   - `bcrypt` 단방향 비밀번호 해싱 및 `HS256` JWT Bearer 인증 구현
   - Pydantic `@field_validator` 기반 아이디·비밀번호 정책 서버 단 검증
2. **사용자 취향 관리 (`/user`)**
   - JSON 컬럼을 활용한 다중 음식 카테고리 저장 및 커플 파트너 연동 스키마 설계
   - 기존 취향 존재 여부에 따른 자동 갱신(Upsert) API 제공
3. **코스 생성 (`/course`, `/chat`)**
   - A안: AI 모듈로 코스 구성 → 실패 시 장소 데이터 서버(B2) 조회 → 장소가 없으면 기본 장소명으로 구성하는 3단계 폴백
   - B안: B2 장소 데이터의 다른 후보로 순서를 바꾼 변형 코스(카페 → 바 → 식당)
   - 커플 두 사람의 취향 태그와 장소 카테고리를 매칭해 각자의 만족도 점수 산출 (기본 60점, 55~95점)
   - 이동시간: 자동차는 카카오 모빌리티 길찾기로 조회(실패 시 비움), 도보는 카카오가 도보 모드를 지원하지 않아(`invalid priority`) Haversine 직선거리 기반으로 추정(67m/분 가정)
   - 날씨 조회에 실패해도 코스 생성은 중단되지 않음
4. **날씨 (`/weather`)**
   - 코스 시간대의 날씨를 반영하기 위해 기상청 단기예보 API 사용
   - WGS84 위경도 좌표를 기상청 5km 격자 좌표(`nx, ny`)로 변환하는 투영 알고리즘 구현
   - 기상청 1일 8회 발표 주기 및 반영 지연 시간을 고려한 기준 시각 자동 보정

## API 목록

| 구분        | 메서드 | 경로                            |
| ----------- | ------ | ------------------------------- |
| 인증        | POST   | `/auth/register`, `/auth/login` |
| 인증        | GET    | `/auth/me`                      |
| 사용자 취향 | POST   | `/user/prefs`                   |
| 사용자 취향 | GET    | `/user/prefs/{user_id}`         |
| 코스 생성   | POST   | `/course/generate`              |
| 코스 생성   | GET    | `/course/{course_id}`           |
| 날씨        | GET    | `/weather`                      |
| 챗봇        | POST   | `/chat/message`                 |
| 기타        | GET    | `/health`                       |

※ `GET /course/{course_id}`는 응답 형태만 있는 스텁(조회 기능 구현 예정)입니다. 구현한 엔드포인트는 8개입니다.

## 구현 범위와 한계

| 구분                               | 상태                                                                                                                          |
| ---------------------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| 인증, 사용자 취향, 날씨            | 구현 및 동작 확인 (날씨는 최종 데모에 반영)                                                                                   |
| 코스 생성, 카카오 이동시간         | AI 모듈·장소 서버 없는 환경에서 폴백 동작 확인(200 응답), 카카오 자동차 경로 조회 동작 확인. 최종 데모 화면에는 연동하지 못함 |
| AI 추천 모듈, 장소 데이터 서버(B2) | 팀원 담당 모듈로 **이 저장소에는 포함되어 있지 않음** (`AI_MODULE_PATH`, `B2_API_URL`로 연결)                                 |

- 최종 데모는 지역을 성수·해운대로 고정하고 화면에 표시할 장소를 수동으로 선정했습니다.
- 개선 방향: 자동차 경로 조회 실패 시 대체 계산 추가(현재는 실패하면 값을 비움), 임의 지역 입력 지원, 프론트엔드 연동, 자동화 테스트 작성

## 디렉토리 구조

```text
app/
├── core/        # JWT 토큰 및 비밀번호 해싱 보안 모듈
├── models/      # SQLAlchemy ORM 모델 (인증, 사용자 취향)
├── routers/     # 도메인별 REST API 엔드포인트 (auth, user, course, chat, weather)
├── schemas/     # Pydantic 요청/응답 검증 스키마
├── services/    # 기상청 단기예보 격자 변환 및 외부 API 연동 비즈니스 로직
├── database.py  # SQLite 연결 및 세션 의존성 주입
└── main.py      # FastAPI 앱 초기화 및 라우터 통합

```

## 환경변수

| 이름                 | 필수 | 설명                                                   |
| -------------------- | ---- | ------------------------------------------------------ |
| `SECRET_KEY`         | 필수 | JWT 서명 키 (기본값 없음)                              |
| `KAKAO_REST_API_KEY` | 선택 | 카카오 모빌리티·로컬 API 키                            |
| `KMA_API_KEY`        | 선택 | 기상청 단기예보 API 키 (`/weather`에 필요)             |
| `DATABASE_URL`       | 선택 | 기본값 `sqlite:///./dateflow.db`                       |
| `AI_MODULE_PATH`     | 선택 | 팀 AI 모듈 경로 (이 저장소에 미포함)                   |
| `B2_API_URL`         | 선택 | 장소 데이터 서버 주소 (기본값 `http://localhost:8001`) |

## 로컬 실행 방법

```bash
# 1. 패키지 설치
pip install -r requirements.txt

# 2. 환경변수 설정
export SECRET_KEY="임의의 긴 문자열"
export KAKAO_REST_API_KEY="발급받은 키"
export KMA_API_KEY="발급받은 키"

# 3. 서버 실행 (SQLite DB와 테이블 자동 생성)
uvicorn app.main:app --reload
```

- API 문서 (Swagger UI): `http://127.0.0.1:8000/docs`

## 검증

- [x] AI 모듈·장소 서버(B2) 없이 `/course/generate` 호출 → 기본 장소명으로 200 응답, 폴백 경고 로그 출력

```text
AI 추천 실패, B2/기본 폴백으로 전환: No module named 'agents'
B2 장소 조회 실패 (카페 성수): All connection attempts failed
B2 장소 조회 실패 (레스토랑 성수): All connection attempts failed
...
INFO:     127.0.0.1:51708 - "POST /course/generate HTTP/1.1" 200 OK
```

- [x] 카카오 길찾기 직접 호출: 자동차 경로 정상, 도보(`priority=WALK`)는 `invalid priority` → 도보는 Haversine 추정으로 명시

- [x] 회원가입 → 로그인(JWT 발급) → `/auth/me` → 취향 저장·조회 호출 확인 (로컬, Swagger UI)

```text
INFO:     127.0.0.1:50380 - "POST /auth/register HTTP/1.1" 201 Created
INFO:     127.0.0.1:50383 - "POST /auth/login HTTP/1.1" 200 OK
INFO:     127.0.0.1:50436 - "GET /auth/me HTTP/1.1" 200 OK
INFO:     127.0.0.1:50446 - "POST /user/prefs HTTP/1.1" 200 OK
INFO:     127.0.0.1:50447 - "GET /user/prefs/demo01 HTTP/1.1" 200 OK
```

## API 명세 (Swagger UI)

![Swagger UI 1](./images/swagger_1.png)
![Swagger UI 2](./images/swagger_2.png)
![코스 생성 요청](./images/course_request.png)
![코스 생성 응답 1](./images/course_response_1.png)
![코스 생성 응답 2](./images/course_response_2.png)
