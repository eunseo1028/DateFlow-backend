# DateFlow Backend API

> **AI 기반 개인화 데이트 코스 추천 서비스 백엔드 API 서버**

## 프로젝트 개요

사용자의 취향(분위기, 음식, 예산, 기피 요소)과 실시간 기상청 단기예보, 이동 동선을 결합하여 최적의 데이트 코스를 제안하는 FastAPI 기반 백엔드 API 서버입니다.

## 배경과 내 역할

- 캡스톤(5인 팀) DateFlow에서 백엔드 API(B1) 파트를 담당했고, 내가 구현한 코드만 분리한 저장소입니다.
- 담당 범위: 인증, 사용자 취향 관리, 코스 생성/채팅 API, 기상청 단기예보 연동

## 기술 스택

- **Framework:** Python 3, FastAPI, Uvicorn
- **Database & ORM:** SQLite, SQLAlchemy
- **Validation & Security:** Pydantic v2, JWT (`python-jose`), `bcrypt` (`passlib`)
- **External API & Async HTTP:** `httpx` (기상청 단기예보 API, 카카오 모빌리티/로컬 API)

## 아키텍처 및 주요 기능

1. **인증 및 보안 (`/auth`)**
   - `bcrypt` 단방향 비밀번호 해싱 및 `HS256` JWT Bearer 인증 구현
   - Pydantic `@field_validator` 기반 아이디·비밀번호 정책 서버 단 검증
2. **사용자 취향 관리 (`/user`)**
   - JSON 컬럼을 활용한 다중 음식 카테고리 저장 및 커플 파트너 연동 스키마 설계
   - 기존 취향 존재 여부에 따른 자동 갱신(Upsert) API 제공
3. **다중 폴백(Fallback) 코스 생성 엔진 (`/course`, `/chat`)**
   - AI 추천 엔진 장애 또는 외부 데이터 서버 미연결 시에도 서비스가 중단되지 않도록 **AI 추천 → 장소 API 연동 → 기본 추천 및 하버사인(Haversine) 직선거리 계산**으로 이어지는 3단계 Graceful Fallback 설계
   - 커플 양측 만족도 점수 산출 및 분위기별 복수 코스(A/B안) 동시 생성
4. **기상청 단기예보 비동기 연동 (`/weather`)**
   - WGS84 위경도 좌표를 기상청 5km 격자 좌표(`nx, ny`)로 변환하는 투영 알고리즘 구현
   - 기상청 1일 8회 발표 주기 및 반영 지연 시간을 고려한 기준 시각 자동 보정

## 구현 범위와 한계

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

## 로컬 실행 방법

```bash
# 1. 패키지 설치
pip install -r requirements.txt

# 2. 서버 실행 (SQLite DB 및 테이블 자동 생성)
uvicorn app.main:app --reload
```

- API 문서 (Swagger UI): `http://127.0.0.1:8000/docs`

## 검증

## API 명세 (Swagger UI)

![Swagger UI 1](./images/swagger_1.png)
![Swagger UI 2](./images/swagger_2.png)
