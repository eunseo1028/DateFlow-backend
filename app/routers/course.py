import math
import os
import sys
import uuid
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import UserPreference
from app.schemas.course import CourseItem, CourseRequest, CourseResponse, PlaceItem
from app.services.weather import get_weather

load_dotenv()
KAKAO_KEY = os.getenv("KAKAO_REST_API_KEY", "")

# AI 모듈 경로 설정 (선택적 연동)
AI_PATH = os.getenv("AI_MODULE_PATH", "")
if AI_PATH and os.path.exists(AI_PATH):
    if AI_PATH not in sys.path:
        sys.path.insert(0, AI_PATH)
    load_dotenv(Path(AI_PATH) / ".env")

router = APIRouter()

B2_URL = os.getenv("B2_API_URL", "http://localhost:8001")


async def fetch_places(category: str, area: str) -> list[dict]:
    """B2 API에서 실제 장소 데이터 가져오기 (없으면 실시간 수집)"""
    clean_area = area.replace("공원", "").replace("입구", "").replace("역", "").strip()
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            res = await client.get(
                f"{B2_URL}/places",
                params={"category": category, "area": clean_area, "size": 5},
            )
            data = res.json()
            places = data.get("places", [])
            if not places:
                await client.post(
                    f"{B2_URL}/places/collect",
                    json={"query": f"{clean_area} {category}", "crawl_supplement": False},
                )
                res = await client.get(
                    f"{B2_URL}/places",
                    params={"category": category, "area": clean_area, "size": 5},
                )
                data = res.json()
                places = data.get("places", [])
            return places
    except Exception:
        return []


async def calc_transport_minutes(lat1, lon1, lat2, lon2):
    """카카오 모빌리티 API로 자동차/도보 이동 시간 계산 (실패 시 직선거리 폴백)"""
    if not all([lat1, lon1, lat2, lon2]):
        return None, None

    kakao_key = os.getenv("KAKAO_REST_API_KEY", "")
    headers = {"Authorization": f"KakaoAK {kakao_key}"}

    # 자동차 이동시간
    car_minutes = None
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                "https://apis-navi.kakaomobility.com/v1/directions",
                headers=headers,
                params={
                    "origin": f"{lon1},{lat1}",
                    "destination": f"{lon2},{lat2}",
                    "priority": "RECOMMEND",
                },
            )
            data = resp.json()
            car_minutes = round(data["routes"][0]["summary"]["duration"] / 60)
    except Exception:
        pass

    # 도보 이동시간
    walk_minutes = None
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                "https://apis-navi.kakaomobility.com/v1/directions",
                headers=headers,
                params={
                    "origin": f"{lon1},{lat1}",
                    "destination": f"{lon2},{lat2}",
                    "priority": "WALK",
                },
            )
            data = resp.json()
            walk_minutes = round(data["routes"][0]["summary"]["duration"] / 60)
    except Exception:
        # 폴백: 하버사인(Haversine) 직선거리 기반 도보 시간 계산
        R = 6371000
        phi1, phi2 = math.radians(lat1), math.radians(lat2)
        dphi = math.radians(lat2 - lat1)
        dlam = math.radians(lon2 - lon1)
        a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
        distance = R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        walk_minutes = round(distance / 67)

    return car_minutes, walk_minutes


def calc_satisfaction(tags: list, category: str) -> int:
    """취향 태그와 장소 카테고리 매칭해서 만족도 계산"""
    score = 60  # 기본 점수

    MATCH = {
        "카페": ["감성 카페", "여유로운 카페", "디저트 맛집", "브런치", "조용한 분위기"],
        "식당": ["맛집 탐방", "디저트 맛집", "브런치", "활기찬 분위기"],
        "레스토랑": ["맛집 탐방", "로맨틱", "고급스러운", "조용한 분위기"],
        "바": ["활기찬 분위기", "핫플 방문", "캐주얼"],
        "전시": ["전시·문화", "조용한 분위기", "감성 카페", "로맨틱"],
        "공연": ["전시·문화", "활기찬 분위기", "활동적인 코스"],
        "체험": ["활동적인 코스", "핫플 방문"],
        "기타": ["핫플 방문", "산책·자연"],
    }

    matches = MATCH.get(category, [])
    for tag in tags:
        if tag in matches:
            score += 10

    return min(95, max(55, score))


async def _build_place_item(
    data: dict | None,
    fallback_name: str,
    category: str,
    region: str,
    time: str,
    price: int,
    tags_a: list,
    tags_b: list,
) -> PlaceItem:
    """장소 데이터 생성 및 누락된 좌표 카카오 Local API 보완"""
    name = data["name"] if data else fallback_name
    lat = float(data["latitude"]) if data and data.get("latitude") else None
    lon = float(data["longitude"]) if data and data.get("longitude") else None

    if not lat or not lon:
        try:
            kakao_key = os.getenv("KAKAO_REST_API_KEY", "")
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(
                    "https://dapi.kakao.com/v2/local/search/keyword.json",
                    headers={"Authorization": f"KakaoAK {kakao_key}"},
                    params={"query": f"{region} {name}", "size": 1},
                )
                result = resp.json()
                if result.get("documents"):
                    doc = result["documents"][0]
                    lat = float(doc["y"])
                    lon = float(doc["x"])
        except Exception:
            pass

    return PlaceItem(
        name=name,
        category=category,
        region=region,
        time=time,
        price=price,
        is_open=True,
        latitude=lat,
        longitude=lon,
        satisfaction_a=calc_satisfaction(tags_a, category),
        satisfaction_b=calc_satisfaction(tags_b, category),
    )


@router.post("/generate", response_model=CourseResponse)
async def generate_course(req: CourseRequest, db: Session = Depends(get_db)):
    # 1. 사용자 취향 조회
    prefs = db.query(UserPreference).filter(
        UserPreference.user_id == req.user_id
    ).first()

    mood = prefs.mood if prefs else "감성적"
    budget = prefs.budget if prefs else req.budget_max

    if prefs:
        tags_a = prefs.mood.split(",") if prefs.mood else ["감성 카페"]
        tags_b = req.tags_f if req.tags_f else ["맛집 탐방"]
    else:
        tags_a = req.tags_m if req.tags_m else ["감성 카페", "로맨틱"]
        tags_b = req.tags_f if req.tags_f else ["맛집 탐방", "활기찬 분위기"]

    # 2. 예산 검증
    if req.budget_max < 10000:
        raise HTTPException(status_code=400, detail="예산은 최소 10,000원 이상이어야 합니다.")

    # 3. 날씨 조회
    weather = await get_weather(req.lat, req.lon, req.region)

    # 4. AI 추천 시도 (1순위)
    ai_places = []
    try:
        from agents.pipeline1 import recommend_events

        ai_result = recommend_events(
            natural_language=req.natural_input or f"{req.region}에서 {mood} 데이트",
            weather={
                "condition": weather.get("description", ""),
                "temp_celsius": weather.get("temperature", 20),
            },
            area=req.region,
        )
        ai_events = ai_result.get("events", [])
        if ai_events:
            times = ["13:00", "15:00", "17:00", "19:00"]
            for i, event in enumerate(ai_events[:4]):
                lat, lon = None, None
                place_id = event.get("place_id", "")
                if place_id.startswith("kakao:"):
                    try:
                        async with httpx.AsyncClient(timeout=5.0) as client:
                            r = await client.get(
                                "https://dapi.kakao.com/v2/local/search/keyword.json",
                                params={"query": event.get("name", ""), "size": 1},
                                headers={"Authorization": f"KakaoAK {KAKAO_KEY}"},
                            )
                            d = r.json()
                            if d.get("documents"):
                                lat = float(d["documents"][0]["y"])
                                lon = float(d["documents"][0]["x"])
                    except Exception:
                        pass

                ai_places.append(
                    PlaceItem(
                        name=event.get("name", ""),
                        category=event.get("category", "기타"),
                        region=req.region,
                        time=times[i] if i < len(times) else "20:00",
                        price=int(budget / len(ai_events[:4])),
                        is_open=True,
                        latitude=lat,
                        longitude=lon,
                        satisfaction_a=calc_satisfaction(tags_a, event.get("category", "기타")),
                        satisfaction_b=calc_satisfaction(tags_b, event.get("category", "기타")),
                    )
                )

            for i in range(len(ai_places) - 1):
                car_min, walk_min = await calc_transport_minutes(
                    ai_places[i].latitude,
                    ai_places[i].longitude,
                    ai_places[i + 1].latitude,
                    ai_places[i + 1].longitude,
                )
                ai_places[i].walk_minutes_to_next = walk_min if walk_min else 10
                ai_places[i].car_minutes_to_next = car_min
    except Exception:
        pass

    # 5. A안 코스 구성 (AI 성공 시 AI 기반, 실패 시 B2/기본 폴백)
    cafe_budget = int(budget * 0.15)
    dinner_budget = int(budget * 0.50)
    bar_budget = int(budget * 0.35)

    if ai_places:
        place_list = ai_places
    else:
        cafes = await fetch_places("카페", req.region)
        restaurants = await fetch_places("레스토랑", req.region)
        bars = await fetch_places("바/펍", req.region)
        if not bars:
            bars = await fetch_places("기타", req.region)

        cafe_data = cafes[0] if cafes else None
        restaurant_data = restaurants[0] if restaurants else None
        bar_data = bars[0] if bars else None

        place_list = [
            await _build_place_item(cafe_data, f"{req.region} 카페", "카페", req.region, "13:00", cafe_budget, tags_a, tags_b),
            await _build_place_item(restaurant_data, f"{req.region} 레스토랑", "식당", req.region, "18:00", dinner_budget, tags_a, tags_b),
            await _build_place_item(bar_data, f"{req.region} 바", "바", req.region, "20:00", bar_budget, tags_a, tags_b),
        ]

        for i in range(len(place_list) - 1):
            car_min, walk_min = await calc_transport_minutes(
                place_list[i].latitude,
                place_list[i].longitude,
                place_list[i + 1].latitude,
                place_list[i + 1].longitude,
            )
            place_list[i].walk_minutes_to_next = walk_min
            place_list[i].car_minutes_to_next = car_min

    course_a = CourseItem(
        title=f"차분한 감성 코스 ({weather['description']})",
        total_price=budget,
        places=place_list,
    )

    # 6. B안 코스 구성 (동선 및 분위기 변형 코스)
    cafes2 = await fetch_places("카페", req.region)
    bars2 = await fetch_places("바/펍", req.region)
    restaurants2 = await fetch_places("레스토랑", req.region)

    cafe_data2 = cafes2[1] if len(cafes2) > 1 else cafes2[0] if cafes2 else None
    bar_data2 = bars2[0] if bars2 else None
    restaurant_data2 = restaurants2[1] if len(restaurants2) > 1 else restaurants2[0] if restaurants2 else None

    place_list2 = [
        await _build_place_item(cafe_data2, f"{req.region} 카페", "카페", req.region, "13:00", cafe_budget, tags_a, tags_b),
        await _build_place_item(bar_data2, f"{req.region} 바", "바", req.region, "17:00", bar_budget, tags_a, tags_b),
        await _build_place_item(restaurant_data2, f"{req.region} 레스토랑", "식당", req.region, "20:00", dinner_budget, tags_a, tags_b),
    ]
    for i in range(len(place_list2) - 1):
        car_min2, walk_min2 = await calc_transport_minutes(
            place_list2[i].latitude,
            place_list2[i].longitude,
            place_list2[i + 1].latitude,
            place_list2[i + 1].longitude,
        )
        place_list2[i].walk_minutes_to_next = walk_min2
        place_list2[i].car_minutes_to_next = car_min2

    course_b = CourseItem(
        title=f"액티브 핫플 코스 ({weather['description']})",
        total_price=budget,
        places=place_list2,
    )

    return CourseResponse(
        course_id=str(uuid.uuid4()),
        user_id=req.user_id,
        region=req.region,
        budget_max=budget,
        courses=[course_a, course_b],
    )


@router.get("/{course_id}")
def get_course(course_id: str):
    return {"course_id": course_id, "message": "코스 조회 기능 구현 예정"}