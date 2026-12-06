"""변환 전 검사·요약. 소스와 무관하게 Table만 본다."""
import calendar
import re
import sys
from datetime import datetime

DATE_RE = re.compile(r"(\d{4})\s*[-./년]\s*(\d{1,2})\s*[-./월]\s*(\d{1,2})")  # 2027-1-15, 2027. 1. 15(구글 시트 한국어 표시), 2027년 1월 15일


def warn(msg):
    print(msg, file=sys.stderr)


def check_columns(table):
    """필수 열 누락은 오류, 모르는 열은 안내만."""
    miss = table.missing_required()
    if miss:
        sys.exit(f"{table.origin}: 필수 열이 없습니다: {', '.join(miss)}\n현재 열: {', '.join(table.header)}")
    unk = table.unknown_columns()
    if unk:
        warn(f"[안내] 템플릿이 사용하지 않는 열 (무시됨): {', '.join(unk)}")
    for n in table.notes:
        warn(f"[안내] {n}")


def warn_bad_dates(table):
    """존재하지 않는 날짜(예: 2026-11-31)를 알려준다. 차트는 월말로 보정해 그린다."""
    for i, row in enumerate(table.rows, start=2):
        for name in ("Start Date", "Finish Date", "Completed Date", "Actual Start"):
            v = table.get(row, name)
            m = DATE_RE.search(v)
            if not m:
                continue
            y, mo, d = map(int, m.groups())
            try:
                datetime(y, mo, d)
            except ValueError:
                if 1 <= mo <= 12:
                    fixed = f"{y:04d}-{mo:02d}-{min(d, calendar.monthrange(y, mo)[1]):02d}"
                    warn(f"[보정] {i}행 {name}: 존재하지 않는 날짜 '{v}' -> {fixed}로 그림")
                else:
                    warn(f"[경고] {i}행 {name}: 월 값이 잘못된 날짜 '{v}'")


LEVELS = ("L1", "L2", "L3", "L4", "L5")


def summarize(table):
    """행 수, 사용 깊이, lane(같은 L1~L5 경로) 수, 마일스톤(날짜 하나뿐이거나 시작=종료) 수."""
    lanes, ms, depth, vl = set(), 0, 0, 0
    for r in table.rows:
        s, e = table.get(r, "Start Date"), table.get(r, "Finish Date")
        path = tuple(table.get(r, n) for n in LEVELS)
        depth = max(depth, max((j + 1 for j, v in enumerate(path) if v), default=0))
        if any(c in table.get(r, "Shape") for c in "|｜│┃"):  # 세로선은 행을 차지하지 않는다
            vl += 1
            continue
        if bool(s) != bool(e) or (s and s == e):
            ms += 1
        lanes.add(path)
    extra = f", 세로선 {vl}개" if vl else ""
    print(f"행 {len(table.rows)}개 -> lane {len(lanes)}개 (마일스톤 {ms}개{extra}, 깊이 L{depth}까지 사용)")
