import asyncio, os
os.environ.setdefault("SECRET_KEY", "test")
from app.routers.course import calc_transport_minutes

PAIRS = [  # 대략적인 좌표 (두 방식에 같은 좌표를 쓰므로 비교엔 문제없음)
    ("성수역→서울숲", 37.5446, 127.0560, 37.5444, 127.0374),
    ("홍대입구역→경의선숲길", 37.5572, 126.9245, 37.5619, 126.9250),
    ("해운대역→해운대해수욕장", 35.1634, 129.1586, 35.1587, 129.1604),
]

async def main():
    real = os.environ.get("KAKAO_REST_API_KEY", "")
    for name, a, b, c, d in PAIRS:
        os.environ["KAKAO_REST_API_KEY"] = real
        car, walk_real = await calc_transport_minutes(a, b, c, d)
        os.environ["KAKAO_REST_API_KEY"] = "invalid"
        _, walk_fb = await calc_transport_minutes(a, b, c, d)
        print(f"{name} | 자동차 {car}분 | 도보(정상키) {walk_real}분 | 도보(잘못된 키) {walk_fb}분")

asyncio.run(main())