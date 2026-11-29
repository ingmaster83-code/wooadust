# -*- coding: utf-8 -*-
"""우아미세먼지 정적 사이트 생성기 — 에어코리아 측정소별 실시간 일평균(2026-07~, 매월 누적).
입력: data/dust.json.gz ({"days": {날짜: {측정소: [SO2,CO,O3,NO2,PM10,PM2.5]}}, "stations": [...]})
출력: 측정소(≈660) · 측정소×월(일별 표) · 시도·시군구 · 날짜별 전국 · 월별 순위 · 안내 · sitemap. 데이터가 쌓일수록 페이지가 늘어난다.
등급(한국 환경기준): PM2.5 15/35/75, PM10 30/80/150 (좋음/보통/나쁨/매우나쁨). 자료는 최종 확정 전 실시간 일평균이다.
"""
import collections, gzip, json, re, shutil, sys
from datetime import datetime, timedelta, timezone

from common import *  # noqa

sys.stdout.reconfigure(encoding="utf-8")
DATA = ROOT / "data"
TODAY = (datetime.now(timezone.utc) + timedelta(hours=9)).date()
SO2, CO, O3, NO2, PM10, PM25 = range(6)
SHORT = {"서울특별시": "서울", "서울": "서울", "부산광역시": "부산", "부산": "부산", "대구광역시": "대구", "대구": "대구", "인천광역시": "인천", "인천": "인천", "광주광역시": "광주", "광주": "광주", "대전광역시": "대전", "대전": "대전",
         "울산광역시": "울산", "울산": "울산", "세종특별자치시": "세종", "세종": "세종", "경기도": "경기", "경기": "경기", "강원특별자치도": "강원", "강원도": "강원", "강원": "강원", "충청북도": "충북", "충북": "충북",
         "충청남도": "충남", "충남": "충남", "전북특별자치도": "전북", "전북": "전북", "전라북도": "전북", "전라남도": "전남", "전남": "전남", "경상북도": "경북", "경북": "경북", "경상남도": "경남", "경남": "경남",
         "제주특별자치도": "제주", "제주": "제주", "전남광주통합특별시": "전남광주"}
ORDER = ["서울", "부산", "대구", "인천", "광주", "전남광주", "대전", "울산", "세종", "경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주"]
WD = "월화수목금토일"


def grade25(v):
    return None if v is None else ("좋음" if v <= 15 else "보통" if v <= 35 else "나쁨" if v <= 75 else "매우나쁨")


def grade10(v):
    return None if v is None else ("좋음" if v <= 30 else "보통" if v <= 80 else "나쁨" if v <= 150 else "매우나쁨")


def f(v, nd=0, u=""):
    return "-" if v is None else ("%.*f%s" % (nd, v, u))


def avg(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def region(addr):
    t = (addr or "").split()
    if len(t) < 2 or t[0] not in SHORT:
        return "", ""
    sido = SHORT[t[0]]
    if sido == "세종":
        return sido, "세종시"
    if not re.search(r"(시|군|구)$", t[1]):
        return sido, ""
    if t[1].endswith("시") and len(t) > 2 and t[2].endswith("구"):
        return sido, t[1] + " " + t[2]
    return sido, t[1]


def slug(s):
    return s.replace(" ", "-")


def load():
    d = json.loads(gzip.open(DATA / "dust.json.gz", "rt", encoding="utf-8").read())
    sts = {}
    for x in d["stations"]:
        sd, sg = region(x["addr"])
        if sd:
            sts[x["name"]] = dict(name=x["name"], sido=sd, sgg=sg, addr=x["addr"], net=x["net"], item=x["item"], year=x["year"])
    return d["days"], sts


def day_row(date_s, v, link=None):
    dd = datetime.strptime(date_s, "%Y-%m-%d").date()
    lab = "%d일(%s)" % (dd.day, WD[dd.weekday()])
    if link:
        lab = '<a href="%s">%d월 %d일(%s)</a>' % (link, dd.month, dd.day, WD[dd.weekday()])
    return "<tr><th>%s</th><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (lab, f(v[PM25]), grade25(v[PM25]) or "-", f(v[PM10]), grade10(v[PM10]) or "-", f(v[O3], 3), f(v[NO2], 3))


HEAD = "<tr><th>날짜</th><th>초미세먼지(PM2.5)</th><th>등급</th><th>미세먼지(PM10)</th><th>등급</th><th>오존(ppm)</th><th>이산화질소(ppm)</th></tr>"


def tbl(rows):
    return '<div class="tbl-wrap"><table class="tbl">%s%s</table></div>' % (HEAD, "".join(rows))


def build():
    days, sts = load()
    dates = sorted(days)
    print("날짜", len(dates), dates[0], dates[-1], "측정소", len(sts))
    OUT.mkdir(parents=True, exist_ok=True)
    for ch in OUT.iterdir():
        shutil.rmtree(ch) if ch.is_dir() else ch.unlink()
    by_st = {n: {} for n in sts}
    for ds in dates:
        for n, v in days[ds].items():
            if n in by_st:
                by_st[n][ds] = v
    months = sorted({d[:7] for d in dates})
    mstat = {}   # (name, ym) → stats
    for n, rows in by_st.items():
        for ym in months:
            rs = [(d, v) for d, v in rows.items() if d[:7] == ym]
            if len(rs) >= 15:
                p25 = [v[PM25] for _, v in rs if v[PM25] is not None]
                mstat[(n, ym)] = dict(n=len(rs), pm25=avg(p25), pm10=avg([v[PM10] for _, v in rs]), o3=avg([v[O3] for _, v in rs]), bad=sum(1 for x in p25 if x > 35), good=sum(1 for x in p25 if x <= 15),
                                      worst=max(((v[PM25], d) for d, v in rs if v[PM25] is not None), default=(None, "")), best=min(((v[PM25], d) for d, v in rs if v[PM25] is not None), default=(None, "")))
    # ── 월 페이지
    for (n, ym), st in mstat.items():
        s = sts[n]
        y, m = int(ym[:4]), int(ym[5:])
        rs = sorted((d, v) for d, v in by_st[n].items() if d[:7] == ym)
        lead = "%s(%s %s) 측정소의 %d년 %d월 초미세먼지(PM2.5) 평균은 %s㎍/㎥, 미세먼지(PM10) 평균은 %s㎍/㎥였습니다. 초미세먼지가 '나쁨'(36㎍/㎥ 이상)인 날은 %d일, '좋음'(15 이하)인 날은 %d일이었습니다." % (
            n, s["sido"], s["sgg"], y, m, f(st["pm25"], 1), f(st["pm10"], 1), st["bad"], st["good"])
        if st["worst"][0] is not None:
            lead += " 가장 나빴던 날은 %s(%s㎍/㎥)입니다." % (st["worst"][1][5:].replace("-", "월 ") + "일", f(st["worst"][0]))
        prevs = months[months.index(ym) - 1] if months.index(ym) > 0 else None
        nxt = months[months.index(ym) + 1] if months.index(ym) < len(months) - 1 else None
        nav = ""
        if prevs and (n, prevs) in mstat:
            nav += '<a class="chip" href="/station/%s/%s/">‹ %s월</a> ' % (q(n), prevs, int(prevs[5:]))
        if nxt and (n, nxt) in mstat:
            nav += '<a class="chip" href="/station/%s/%s/">%s월 ›</a>' % (q(n), nxt, int(nxt[5:]))
        body = ['<div class="page-head"><h1>%s %d년 %d월 미세먼지 기록</h1><p>%s %s · 일평균(최종 확정 전 자료)</p></div>' % (esc(n), y, m, esc(s["sido"]), esc(s["sgg"])), '<p class="lead">%s</p>' % esc(lead), ad(), tbl(day_row(d, v) for d, v in rs),
                '<div class="chips">%s<a class="chip" href="/station/%s/">%s 측정소</a></div>' % (nav, q(n), esc(n)), '<div class="note-box">에어코리아 실시간 일평균(최종 확정 전)이라 확정값과 다를 수 있습니다. 등급은 PM2.5 좋음 15 · 보통 35 · 나쁨 75, PM10 좋음 30 · 보통 80 · 나쁨 150(㎍/㎥) 기준입니다.</div>']
        path = "/station/%s/%s/" % (n, ym)
        write(path, layout(path, "%s %d년 %d월 미세먼지 - 초미세먼지 평균 %s㎍/㎥" % (n, y, m, f(st["pm25"], 0)), "%s(%s %s) %d년 %d월 일별 미세먼지·초미세먼지 기록. PM2.5 평균 %s㎍/㎥, 나쁨 %d일." % (n, s["sido"], s["sgg"], y, m, f(st["pm25"], 1), st["bad"]),
                           "\n".join(body), [("%s %d월 초미세먼지 평균은 얼마였나요?" % (n, m), "PM2.5 평균 %s㎍/㎥, PM10 평균 %s㎍/㎥였습니다(에어코리아 실시간 일평균)." % (f(st["pm25"], 1), f(st["pm10"], 1)))],
                           [("홈", "/"), (s["sido"], "/region/%s/" % s["sido"]), (n, "/station/%s/" % n), ("%d월" % m, path)], coupang=True), "0.5")
    # ── 측정소 페이지
    for n, s in sts.items():
        rows = by_st[n]
        if not rows:
            continue
        last = max(rows)
        lv = rows[last]
        recent = sorted(rows.items())[-30:]
        a30 = avg([v[PM25] for _, v in recent])
        mrows = "".join('<tr><th><a href="/station/%s/%s/">%d년 %d월</a></th><td>%s</td><td>%s</td><td>%d일</td><td>%d일</td></tr>' % (q(n), ym, int(ym[:4]), int(ym[5:]), f(mstat[(n, ym)]["pm25"], 1), f(mstat[(n, ym)]["pm10"], 1), mstat[(n, ym)]["bad"], mstat[(n, ym)]["good"]) for ym in reversed(months) if (n, ym) in mstat)
        lead = "%s 측정소(%s %s, %s)의 %s 초미세먼지(PM2.5)는 %s㎍/㎥(%s), 미세먼지(PM10)는 %s㎍/㎥(%s)였습니다. 최근 30일 초미세먼지 평균은 %s㎍/㎥입니다." % (
            n, s["sido"], s["sgg"], s["net"], last[5:].replace("-", "월 ") + "일", f(lv[PM25]), grade25(lv[PM25]) or "-", f(lv[PM10]), grade10(lv[PM10]) or "-", f(a30, 1))
        body = ['<div class="page-head"><h1>%s 미세먼지 기록</h1><p>%s %s · %s 측정소</p></div>' % (esc(n), esc(s["sido"]), esc(s["sgg"]), esc(s["net"])), '<p class="lead">%s</p>' % esc(lead), ad(),
                '<h2 class="group-title">최근 30일</h2>' + tbl(day_row(d, v) for d, v in reversed(recent))]
        if mrows:
            body.append('<h2 class="group-title">월별 요약</h2><div class="tbl-wrap"><table class="tbl"><tr><th>월</th><th>PM2.5 평균</th><th>PM10 평균</th><th>PM2.5 나쁨 일수</th><th>좋음 일수</th></tr>%s</table></div>' % mrows)
        info = [("주소", s["addr"]), ("측정망", s["net"]), ("측정 항목", s["item"]), ("설치 연도", s["year"])]
        body.append('<h2 class="group-title">측정소 정보</h2><div class="tbl-wrap"><table class="tbl">%s</table></div>' % "".join("<tr><th>%s</th><td>%s</td></tr>" % (a, esc(b)) for a, b in info if b))
        body.append('<div class="chips"><a class="chip" href="/region/%s/">%s 측정소</a>%s</div>' % (q(s["sido"]), esc(s["sido"]), ('<a class="chip" href="/region/%s/%s/">%s %s 측정소</a>' % (q(s["sido"]), q(slug(s["sgg"])), esc(s["sido"]), esc(s["sgg"]))) if s["sgg"] else ""))
        body.append('<div class="note-box">에어코리아 실시간 일평균(최종 확정 전)이며 측정소 위치의 값입니다. 등급은 PM2.5 15/35/75, PM10 30/80/150㎍/㎥ 기준입니다.</div>')
        path = "/station/%s/" % n
        write(path, layout(path, "%s 미세먼지 - 오늘 초미세먼지 %s㎍/㎥·월별 기록" % (n, f(lv[PM25], 0)), "%s(%s %s) 측정소의 일별 미세먼지·초미세먼지 기록과 월별 평균. 최근 30일 PM2.5 평균 %s㎍/㎥." % (n, s["sido"], s["sgg"], f(a30, 1)), "\n".join(body),
                           [("%s의 미세먼지 농도는 어떤가요?" % n, lead)], [("홈", "/"), (s["sido"], "/region/%s/" % s["sido"]), (n, path)], coupang=True), "0.7")
    # ── 지역
    by_sd, by_sg = collections.defaultdict(list), collections.defaultdict(list)
    for n, s in sts.items():
        if by_st[n]:
            by_sd[s["sido"]].append(n)
            if s["sgg"]:
                by_sg[(s["sido"], s["sgg"])].append(n)
    last_d = dates[-1]

    def reg_table(names):
        rows = []
        for n in sorted(names, key=lambda x: -(avg([v[PM25] for _, v in sorted(by_st[x].items())[-30:]]) or 0)):
            rec = sorted(by_st[n].items())[-30:]
            lv = by_st[n].get(last_d) or rec[-1][1]
            rows.append('<tr><td><a href="/station/%s/">%s</a></td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (q(n), esc(n), esc(sts[n]["sgg"]), f(lv[PM25]), f(avg([v[PM25] for _, v in rec]), 1), f(avg([v[PM10] for _, v in rec]), 1)))
        return '<div class="tbl-wrap"><table class="tbl"><tr><th>측정소</th><th>시군구</th><th>최근 PM2.5</th><th>30일 평균 PM2.5</th><th>30일 평균 PM10</th></tr>%s</table></div>' % "".join(rows)

    for sd, names in by_sd.items():
        a = avg([avg([v[PM25] for _, v in sorted(by_st[n].items())[-30:]]) for n in names])
        gc = collections.Counter(sts[n]["sgg"] for n in names if sts[n]["sgg"])
        extra = '<h2 class="group-title">시군구별</h2><div class="chips">%s</div>' % "".join(('<a class="chip" href="/region/%s/%s/">%s <small>%d</small></a>' % (q(sd), q(slug(g)), esc(g), c)) for g, c in gc.most_common())
        body = ['<div class="page-head"><h1>%s 미세먼지 기록 — 측정소 %d곳</h1><p>최근 30일 초미세먼지 평균 %s㎍/㎥</p></div>' % (esc(sd), len(names), f(a, 1)), ad(), extra, reg_table(names)]
        path = "/region/%s/" % sd
        write(path, layout(path, "%s 미세먼지·초미세먼지 측정소별 기록 (%d곳)" % (sd, len(names)), "%s 대기측정소 %d곳의 미세먼지·초미세먼지 일평균과 최근 30일 평균을 비교합니다." % (sd, len(names)), "\n".join(body), None, [("홈", "/"), ("지역별", "/region/"), (sd, path)], coupang=True), "0.7")
    for (sd, sg), names in by_sg.items():
        a = avg([avg([v[PM25] for _, v in sorted(by_st[n].items())[-30:]]) for n in names])
        body = ['<div class="page-head"><h1>%s %s 미세먼지 기록</h1><p>측정소 %d곳 · 최근 30일 초미세먼지 평균 %s㎍/㎥</p></div>' % (esc(sd), esc(sg), len(names), f(a, 1)), ad(), reg_table(names)]
        path = "/region/%s/%s/" % (sd, slug(sg))
        write(path, layout(path, "%s %s 미세먼지·초미세먼지 기록 - 측정소 %d곳" % (sd, sg, len(names)), "%s %s 대기측정소 %d곳의 일별 미세먼지·초미세먼지와 최근 30일 평균." % (sd, sg, len(names)), "\n".join(body), None,
                           [("홈", "/"), (sd, "/region/%s/" % sd), (sg, path)], coupang=True), "0.6")
    ss = [s for s in ORDER if s in by_sd]
    write("/region/", layout("/region/", "지역별 미세먼지 기록", "시도·시군구별 미세먼지 측정소", '<div class="page-head"><h1>지역별 미세먼지 기록</h1></div>' + ad() + '<div class="card-grid">%s</div>' % "".join(
        '<a class="card" href="/region/%s/"><b>%s</b><span>측정소 %d곳</span></a>' % (q(s), esc(s), len(by_sd[s])) for s in ss), None, [("홈", "/"), ("지역별", "/region/")]), "0.7")
    # ── 날짜별 전국
    for ds in dates:
        rows = [(n, v) for n, v in days[ds].items() if n in sts and v[PM25] is not None]
        if len(rows) < 100:
            continue
        rows.sort(key=lambda x: -x[1][PM25])
        nat = avg([v[PM25] for _, v in rows])
        dd = datetime.strptime(ds, "%Y-%m-%d").date()
        sdm = collections.defaultdict(list)
        for n, v in rows:
            sdm[sts[n]["sido"]].append(v[PM25])
        srows = "".join("<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % (esc(s), f(avg(sdm[s]), 1), grade25(avg(sdm[s]))) for s in ORDER if s in sdm)
        def top(L):
            return '<div class="tbl-wrap"><table class="tbl"><tr><th>측정소</th><th>지역</th><th>PM2.5</th><th>PM10</th></tr>%s</table></div>' % "".join('<tr><td><a href="/station/%s/">%s</a></td><td>%s</td><td>%s</td><td>%s</td></tr>' % (q(n), esc(n), esc(sts[n]["sido"] + " " + sts[n]["sgg"]), f(v[PM25]), f(v[PM10])) for n, v in L)
        lead = "%d년 %d월 %d일(%s) 전국 측정소 %d곳의 초미세먼지(PM2.5) 평균은 %s㎍/㎥(%s)였습니다. 가장 나빴던 곳은 %s(%s㎍/㎥), 가장 깨끗했던 곳은 %s(%s㎍/㎥)입니다." % (
            dd.year, dd.month, dd.day, WD[dd.weekday()], len(rows), f(nat, 1), grade25(nat), rows[0][0], f(rows[0][1][PM25]), rows[-1][0], f(rows[-1][1][PM25]))
        body = ['<div class="page-head"><h1>%d년 %d월 %d일 전국 미세먼지</h1><p>측정소별 초미세먼지·미세먼지 일평균</p></div>' % (dd.year, dd.month, dd.day), '<p class="lead">%s</p>' % esc(lead), ad(),
                '<h2 class="group-title">시도별 평균</h2><div class="tbl-wrap"><table class="tbl"><tr><th>시도</th><th>PM2.5 평균</th><th>등급</th></tr>%s</table></div>' % srows,
                '<h2 class="group-title">가장 나빴던 측정소 20</h2>' + top(rows[:20]), '<h2 class="group-title">가장 깨끗했던 측정소 20</h2>' + top(rows[-20:][::-1])]
        path = "/date/%s/" % ds
        write(path, layout(path, "%d년 %d월 %d일 전국 미세먼지 - 초미세먼지 평균 %s㎍/㎥" % (dd.year, dd.month, dd.day, f(nat, 0)), "%d월 %d일 전국 측정소의 미세먼지·초미세먼지 일평균. 전국 평균 %s㎍/㎥(%s), 가장 나쁜 곳은 %s." % (dd.month, dd.day, f(nat, 1), grade25(nat), rows[0][0]), "\n".join(body),
                           [("%d월 %d일 미세먼지는 얼마나 나빴나요?" % (dd.month, dd.day), lead)], [("홈", "/"), ("날짜별", "/date/"), ("%d월 %d일" % (dd.month, dd.day), path)], coupang=True), "0.5")
    chips = "".join('<h2 class="group-title">%d년 %d월</h2><div class="chips">%s</div>' % (int(ym[:4]), int(ym[5:]), "".join('<a class="chip" href="/date/%s/">%d일</a>' % (d, int(d[8:])) for d in dates if d[:7] == ym)) for ym in reversed(months))
    write("/date/", layout("/date/", "날짜별 전국 미세먼지", "날짜별 전국 미세먼지·초미세먼지 일평균", '<div class="page-head"><h1>날짜별 전국 미세먼지</h1></div>' + ad() + chips, None, [("홈", "/"), ("날짜별", "/date/")]), "0.6")
    # ── 월별 순위
    for ym in months:
        L = [(n, mstat[(n, ym)]) for n in sts if (n, ym) in mstat and mstat[(n, ym)]["pm25"] is not None]
        if len(L) < 50:
            continue
        L.sort(key=lambda x: -x[1]["pm25"])
        def rk(items):
            return '<div class="tbl-wrap"><table class="tbl"><tr><th>순위</th><th>측정소</th><th>지역</th><th>PM2.5 평균</th><th>PM10 평균</th><th>나쁨 일수</th></tr>%s</table></div>' % "".join(
                '<tr><td>%d</td><td><a href="/station/%s/%s/">%s</a></td><td>%s</td><td>%s</td><td>%s</td><td>%d일</td></tr>' % (i + 1, q(n), ym, esc(n), esc(sts[n]["sido"] + " " + sts[n]["sgg"]), f(st["pm25"], 1), f(st["pm10"], 1), st["bad"]) for i, (n, st) in enumerate(items))
        y, m = int(ym[:4]), int(ym[5:])
        nat = avg([st["pm25"] for _, st in L])
        body = ['<div class="page-head"><h1>%d년 %d월 미세먼지 순위</h1><p>측정소 %d곳 · 전국 평균 초미세먼지 %s㎍/㎥</p></div>' % (y, m, len(L), f(nat, 1)), ad(), '<h2 class="group-title">가장 나빴던 측정소 30</h2>' + rk(L[:30]), '<h2 class="group-title">가장 깨끗했던 측정소 30</h2>' + rk(L[-30:][::-1])]
        path = "/ranking/%s/" % ym
        write(path, layout(path, "%d년 %d월 미세먼지 순위 - 가장 나빴던·깨끗했던 지역" % (y, m), "%d년 %d월 전국 측정소 %d곳의 초미세먼지 월평균 순위. 가장 나빴던 곳은 %s(%s㎍/㎥)." % (y, m, len(L), L[0][0], f(L[0][1]["pm25"], 1)), "\n".join(body), None, [("홈", "/"), ("순위", "/ranking/"), ("%d월" % m, path)], coupang=True), "0.7")
    write("/ranking/", layout("/ranking/", "월별 미세먼지 순위", "월별 초미세먼지 순위", '<div class="page-head"><h1>월별 미세먼지 순위</h1></div>' + ad() + '<div class="chips">%s</div>' % "".join('<a class="chip" href="/ranking/%s/">%d년 %d월</a>' % (ym, int(ym[:4]), int(ym[5:])) for ym in reversed(months)), None, [("홈", "/"), ("순위", "/ranking/")]), "0.7")
    # ── 홈
    lv = [(n, days[last_d][n]) for n in sts if n in days[last_d] and days[last_d][n][PM25] is not None]
    nat = avg([v[PM25] for _, v in lv])
    body = ['<div class="hero"><h1>우리 동네 미세먼지 기록</h1><p>에어코리아 측정소 %d곳의 일별 미세먼지·초미세먼지를 지역·월별로 확인하세요</p><div class="today-box"><div><small>%s 전국 PM2.5 평균</small><b>%s㎍/㎥</b></div><div><small>측정소</small><b>%d곳</b></div><div><small>기록 기간</small><b>%s~</b></div></div></div>' % (
        len(sts), last_d[5:].replace("-", "월 ") + "일", f(nat, 1), len(sts), dates[0][:7].replace("-", ".")),
            '<div class="search-box"><input id="q" type="search" placeholder="측정소 검색 (예: 종로구, 해운대, 안산)" autocomplete="off"><div id="sr" class="sr-list"></div></div>', ad(),
            '<h2 class="group-title">지역별</h2><div class="card-grid">%s</div>' % "".join('<a class="card" href="/region/%s/"><b>%s</b><span>측정소 %d곳</span></a>' % (q(s), esc(s), len(by_sd[s])) for s in ss),
            '<h2 class="group-title">최근 날짜</h2><div class="chips">%s</div>' % "".join('<a class="chip" href="/date/%s/">%s</a>' % (d, d[5:].replace("-", "월 ") + "일") for d in reversed(dates[-10:])),
            '<p><a class="chip" href="/ranking/">월별 순위</a> <a class="chip" href="/date/">날짜별 전국</a></p>', '<script src="/assets/js/search.js"></script>']
    faq = [("미세먼지 자료는 어디서 가져왔나요?", "한국환경공단 에어코리아가 공공데이터포털에 공개한 측정소별 실시간 일평균(최종 확정 전 자료)입니다. 이 API는 최근 몇 개월 자료만 제공해서 2026년 7월부터 매월 쌓아 갑니다."),
           ("확정값과 같은가요?", "아닙니다. 최종 확정 전 값이라 에어코리아의 확정 통계와 차이가 날 수 있습니다."),
           ("등급은 어떻게 정하나요?", "초미세먼지(PM2.5)는 15 이하 좋음·35 이하 보통·75 이하 나쁨·76 이상 매우나쁨, 미세먼지(PM10)는 30·80·150㎍/㎥ 기준입니다.")]
    write("/", layout("/", "우리 동네 미세먼지 기록 - 측정소별 일평균·월별 순위 | 우아미세먼지", "에어코리아 측정소 %d곳의 일별 미세먼지·초미세먼지 기록을 지역·월별로 확인하세요. 오늘 전국 초미세먼지 평균 %s㎍/㎥." % (len(sts), f(nat, 1)), "\n".join(body), faq, None, "website",
                      [{"@context": "https://schema.org", "@type": "WebSite", "name": "우아미세먼지", "url": BASE + "/", "potentialAction": {"@type": "SearchAction", "target": BASE + "/?q={q}", "query-input": "required name=q"}}]), "1.0")
    idx = [[n, "/station/%s/" % n, "%s %s" % (s["sido"], s["sgg"]), "", ""] for n, s in sts.items() if by_st[n]]
    (OUT / "search_index.json").write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    write("/guide/", layout("/guide/", "미세먼지 등급과 보는 방법", "미세먼지 등급 기준과 기록을 보는 방법", '<div class="page-head"><h1>미세먼지 등급과 보는 방법</h1></div>' + ad() +
          '<h2 class="group-title">등급 기준(㎍/㎥)</h2><div class="tbl-wrap"><table class="tbl"><tr><th>구분</th><th>좋음</th><th>보통</th><th>나쁨</th><th>매우나쁨</th></tr><tr><th>초미세먼지 PM2.5</th><td>0~15</td><td>16~35</td><td>36~75</td><td>76 이상</td></tr><tr><th>미세먼지 PM10</th><td>0~30</td><td>31~80</td><td>81~150</td><td>151 이상</td></tr></table></div>'
          '<h2 class="group-title">보는 법</h2><ol class="lead"><li><a href="/region/">지역별</a>에서 가까운 측정소를 찾습니다.</li><li>측정소 페이지에서 최근 30일과 월별 평균을 봅니다.</li><li><a href="/date/">날짜별</a>·<a href="/ranking/">순위</a>로 전국과 비교합니다.</li></ol>', None, [("홈", "/"), ("이용 안내", "/guide/")]), "0.4")
    write("/about/", layout("/about/", "데이터 설명", "우아미세먼지 데이터 설명", '<div class="page-head"><h1>데이터 설명</h1></div><p class="lead">우아미세먼지는 한국환경공단 에어코리아가 공공데이터포털에 공개한 <b>대기오염통계 현황(측정소별 실시간 일평균)</b>과 <b>측정소정보</b>를 정리합니다. 이 API는 최종 확정 전 자료만, 그것도 최근 몇 개월만 제공하므로 2026년 7월부터 매월 새로 받아 누적합니다. 값은 확정 통계와 다를 수 있고 측정소 위치 기준입니다.</p>', None, [("홈", "/"), ("데이터 설명", "/about/")]), "0.3")
    write("/privacy/", layout("/privacy/", "개인정보처리방침", "우아미세먼지 개인정보처리방침", '<div class="page-head"><h1>개인정보처리방침</h1></div><p class="lead">우아미세먼지는 회원가입·로그인 없이 이용하며 개인정보를 수집하지 않습니다. 사이트 개선을 위해 Google Analytics를 사용하고, 광고 게재를 위해 Google AdSense와 쿠팡 파트너스를 사용하며 이 과정에서 쿠키가 사용될 수 있습니다.</p>', None, [("홈", "/"), ("개인정보처리방침", "/privacy/")]), sitemap=False)
    shutil.copytree(ROOT / "assets", OUT / "assets")
    for nf in ROOT.glob("naver*.html"):
        shutil.copy(nf, OUT / nf.name)
    chunks = [WRITTEN[i:i + 40000] for i in range(0, len(WRITTEN), 40000)]
    names = []
    for i, ch in enumerate(chunks, 1):
        fn = "sitemap-%d.xml" % i
        names.append(fn)
        (OUT / fn).write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">%s</urlset>\n' % "".join("<url><loc>%s%s</loc><lastmod>%s</lastmod><priority>%s</priority></url>" % (BASE, q(p), TODAY.isoformat(), pr) for p, pr in ch), encoding="utf-8")
    (OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">%s</sitemapindex>\n' % "".join("<sitemap><loc>%s/%s</loc><lastmod>%s</lastmod></sitemap>" % (BASE, n, TODAY.isoformat()) for n in names), encoding="utf-8")
    (OUT / "robots.txt").write_text("User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % BASE, encoding="utf-8")
    (OUT / "CNAME").write_text("wooadust.wooahouse.com\n", encoding="utf-8")
    (OUT / "404.html").write_text(layout("/404.html", "페이지를 찾을 수 없습니다", "요청한 페이지를 찾을 수 없습니다.", '<div class="page-head"><h1>페이지를 찾을 수 없습니다</h1></div><div class="chips"><a class="chip" href="/">홈으로</a><a class="chip" href="/region/">지역별</a></div>', None, None, noindex=True), encoding="utf-8")
    print("페이지", len(WRITTEN), "(sitemap %d개)" % len(names))


if __name__ == "__main__":
    build()
