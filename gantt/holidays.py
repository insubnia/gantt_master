"""구글 캘린더 '대한민국의 휴일'(공개 ICS)에서 공휴일을 받아 온다.

빌드 시점에 한 번 받아 HTML 에 내장한다 (브라우저에서는 CORS 때문에 직접 읽을 수 없다). 구글이 제공하는 연도까지만 담긴다.
- 공휴일만 쓴다 (설명이 '공휴일'인 항목. 어버이날·식목일 같은 기념일은 제외).
- 대체공휴일은 이름을 'OO (대체공휴일)' 로 통일한다 ('쉬는 날 OO', 'OO 대체공휴일' 등 표기가 섞여 있음).
"""
import json
import re
import sys
import urllib.request

CAL_ID = "ko.south_korea#holiday@group.v.calendar.google.com"
URL = "https://calendar.google.com/calendar/ical/ko.south_korea%23holiday%40group.v.calendar.google.com/public/basic.ics"


def _name(summary):
    s = summary.strip()
    m = re.fullmatch(r"쉬는 날\s+(.+)", s)
    if m:
        return f"{m.group(1)} (대체공휴일)"
    m = re.fullmatch(r"(.+?)\s*\(?대체\s*공휴일\)?", s)
    if m:
        return f"{m.group(1).strip()} (대체공휴일)"
    return s


def parse(ics):
    """ICS 텍스트 -> {'YYYY-MM-DD': 이름} (공휴일만, 하루짜리 날짜 이벤트)"""
    text = re.sub(r"\r?\n[ \t]", "", ics)  # 접힌 줄 펴기
    out = {}
    for ev in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", text, re.S):
        d = re.search(r"DTSTART;VALUE=DATE:(\d{4})(\d{2})(\d{2})", ev)
        s = re.search(r"^SUMMARY:(.*)$", ev, re.M)
        ds = re.search(r"^DESCRIPTION:(.*)$", ev, re.M)
        if not (d and s) or not ds or ds.group(1).split("\\n")[0].strip() != "공휴일":
            continue
        out["-".join(d.groups())] = _name(s.group(1).replace("\\,", ","))
    return dict(sorted(out.items()))


def fetch(timeout=15):
    """공휴일 {날짜: 이름}. 받지 못하면 {} (경고만 출력하고 빌드는 계속)."""
    try:
        with urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "gantt-master"}), timeout=timeout) as r:
            res = parse(r.read().decode("utf-8"))
        if not res:
            print("[경고] 받은 데이터에 공휴일이 없어 이번 빌드에는 넣지 않습니다.", file=sys.stderr)
        return res
    except Exception as e:  # 네트워크 없음 등
        print(f"[경고] 공휴일을 가져오지 못해 이번 빌드에는 넣지 않습니다: {e}", file=sys.stderr)
        return {}


def to_json(h):
    return json.dumps(h, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
