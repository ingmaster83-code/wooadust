# 우아미세먼지 (wooadust)

한국환경공단 에어코리아 측정소별 실시간 일평균(data.go.kr 15073855 `B552584/ArpltnStatsSvc/getMsrstnAcctoRDyrg`)과 측정소정보(15073877)로 만든 미세먼지 기록 사이트(Python 정적 생성). https://wooadust.wooahouse.com
- **API는 최종 확정 전 자료만, 약 5개월(2026-07-01~)만 제공** → 측정소명을 생략하면 하루치 전체 측정소(약 660곳)가 1호출로 나오므로 날짜별 1호출을 `data/dust.json.gz`에 누적. **매월 돌리지 않으면 조회 가능 기간 밖으로 밀려나 이력이 끊긴다.**
- `scripts/build_site.py` — 측정소·측정소×월·시도/시군구·날짜별 전국·월별 순위(데이터가 쌓일수록 페이지가 늘어남). 등급 PM2.5 15/35/75, PM10 30/80/150.
- Actions: push 빌드, 매월 5일 06:00 KST 증분 수집→커밋→빌드(시크릿 `API_KEY`). 네이버 토큰은 `scripts/common.py` `NAVER_TOKEN`.
