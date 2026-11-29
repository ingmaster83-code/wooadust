# -*- coding: utf-8 -*-
"""
우아미세먼지 수집기 — 한국환경공단 에어코리아 측정소별 실시간 일평균 (data.go.kr 15073855, apis.data.go.kr/B552584/ArpltnStatsSvc/getMsrstnAcctoRDyrg)
+ 측정소 정보 (15073877, MsrstnInfoInqireSvc/getMsrstnList).
이 API는 최종 확정 이전 자료만 주며 약 5개월(2026-07-01~)만 조회된다 → 측정소명을 생략하면 하루치 전체 측정소(약 660곳)가 한 번에 나오므로
날짜별로 1호출씩 받아 data/dust.json.gz 에 누적한다(매월 돌리면 조회 가능 기간 밖으로 밀려나기 전에 계속 쌓인다).
저장: {"days": {"YYYY-MM-DD": {측정소명: [so2, co, o3, no2, pm10, pm25]}}, "stations": [...]}
키: 환경변수 API_KEY → DATA_GO_KR_API_KEY → 로컬 ../hosppass/.env.  사용: python scripts/fetch_data.py [--from YYYYMMDD]
"""
import gzip, json, os, re, sys, time
from datetime import date, timedelta
from pathlib import Path

import requests

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
P = DATA / "dust.json.gz"
FIRST = date(2026, 7, 1)
B1 = "https://apis.data.go.kr/B552584/ArpltnStatsSvc/getMsrstnAcctoRDyrg"
B2 = "https://apis.data.go.kr/B552584/MsrstnInfoInqireSvc/getMsrstnList"


def api_key():
    for n in ("API_KEY", "DATA_GO_KR_API_KEY"):
        if os.environ.get(n):
            return os.environ[n].strip()
    for p in (ROOT / ".env", ROOT.parent / "hosppass" / ".env"):
        if p.exists():
            m = re.search(r"^API_KEY\s*=\s*(\S+)", p.read_text(encoding="utf-8"), re.M)
            if m:
                return m.group(1).strip("\"'")
    sys.exit("API_KEY 필요")


KEY = api_key()


def call(url, **params):
    last = ""
    for k in range(6):
        try:
            r = requests.get(url, params=dict(serviceKey=KEY, returnType="json", **params), timeout=90)
            if "LIMITED_NUMBER" in r.text:
                sys.exit("일일 한도 도달")
            j = r.json()["response"]
            if j["header"]["resultCode"] not in ("00",):
                raise RuntimeError(j["header"]["resultMsg"])
            return j["body"]
        except SystemExit:
            raise
        except Exception as e:
            last = str(e)
            time.sleep(2 + 3 * k)
    raise RuntimeError("실패 %s %s" % (params, last))


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def main():
    cur = {"days": {}, "stations": []}
    if P.exists():
        cur = json.loads(gzip.open(P, "rt", encoding="utf-8").read())
    first = FIRST
    if "--from" in sys.argv:
        s = sys.argv[sys.argv.index("--from") + 1]
        first = date(int(s[:4]), int(s[4:6]), int(s[6:]))
    d = max(first, date.fromisoformat(max(cur["days"])) + timedelta(days=1)) if cur["days"] else first
    end = date.today() - timedelta(days=1)
    n = 0
    while d <= end:
        body = call(B1, numOfRows=1000, pageNo=1, inqBginDt=d.strftime("%Y%m%d"), inqEndDt=d.strftime("%Y%m%d"))
        items = body.get("items") or []
        if items:
            cur["days"][d.isoformat()] = {x["msrstnName"]: [num(x.get("so2Value")), num(x.get("coValue")), num(x.get("o3Value")), num(x.get("no2Value")), num(x.get("pm10Value")), num(x.get("pm25Value"))] for x in items}
            n += 1
        d += timedelta(days=1)
        time.sleep(0.15)
    body = call(B2, numOfRows=1000, pageNo=1)
    st = [dict(name=x["stationName"], addr=x.get("addr", ""), net=x.get("mangName", ""), item=x.get("item", ""), year=x.get("year", ""), x=x.get("dmY", ""), y=x.get("dmX", "")) for x in body["items"]]
    if len(st) > 300:
        cur["stations"] = st
    with gzip.GzipFile(P, "wb", compresslevel=9, mtime=0) as f:
        f.write(json.dumps(cur, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    print("새 날짜 %d일, 보유 %d일(%s~%s), 측정소 %d곳" % (n, len(cur["days"]), min(cur["days"]), max(cur["days"]), len(cur["stations"])))


if __name__ == "__main__":
    main()
