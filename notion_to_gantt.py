#!/usr/bin/env python3
"""Master Schedule 표 -> Gantt HTML 변환기

입력 (둘 중 하나)
  1) CSV/TSV 파일  : Notion 표를 복사해 .tsv로 저장했거나, CSV로 export한 파일
  2) Notion API    : 표가 들어 있는 페이지 ID + 통합(Integration) 토큰

사용 예
  python notion_to_gantt.py schedule.tsv -o gantt.html
  NOTION_TOKEN=secret_xxx python notion_to_gantt.py --page-id 415086dcd073805792a4d63bfdf5ce49 -o gantt.html

템플릿(master-schedule-gantt.html)이 이 스크립트와 같은 폴더에 있어야 합니다.
결과물은 데이터가 내장된 단일 HTML 파일이라 브라우저로 열기만 하면 됩니다.

변경 이력
  0.9.0  템플릿 0.9.0 필요 (변환 로직 변경 없음)
         (템플릿: 기간이 겹치는 행은 의도된 입력으로 보고 겹침 경고 제거, 샘플 데이터를 최신 Notion 표로 갱신)
  0.8.0  템플릿 0.8.0 필요 (변환 로직 변경 없음)
         (템플릿: L1/L2 병합 셀 우측 상단의 작은 +/- 버튼으로 그룹 접기/펼치기,
          접힌 그룹은 요약 행(전체 기간 막대 + 마일스톤 + 행 개수)으로 표시,
          왼쪽 헤더 우측 상단 ⇕ 버튼으로 L1 전체 접기/펼치기)
  0.7.0  템플릿 0.7.0 필요 (변환 로직 변경 없음, 입력 열 Color 선택 지원)
         (템플릿: 마일스톤 도형과 기간 막대에 검은 얇은 경계선(-/= 선 제외),
          기간 막대는 기본 3색 순환으로 이어진 구간 구분, Color 열(#hex 또는 색 이름)로 개별 지정 가능)
  0.6.0  존재하지 않는 날짜(예: 2026-11-31)는 가장 가까운 전날(월말)로 보정된다는 안내 출력, 템플릿 0.6.0 필요
         (템플릿: 존재하지 않는 날짜를 월말로 보정해서 그리고, 경고 목록에 보정 내용 표시)
  0.5.0  템플릿 0.5.0 필요
         (템플릿: 시간축 헤더를 2행으로 분리 - 위 행은 연도(병합), 아래 행은 월만 표시,
          연도 경계는 헤더와 본문 전체에 걸친 굵은 선으로 표시)
  0.4.0  요약 출력을 "행 N개 -> lane M개 (마일스톤 K개)"로 변경, 템플릿 0.4.0 필요
         (템플릿: L1~L3 경로가 같은 항목(막대+마일스톤)은 모두 한 행에 표시,
          L3 등 하위 레벨이 비면 상위 레벨 셀과 가로 병합)
  0.3.0  템플릿 버전 확인(구버전 템플릿이면 경고)
         (템플릿: Name이 - 인 행은 얇은 막대, = 인 행은 두꺼운 막대만 표시. 이름/날짜 글자 없음)
  0.2.0  변환 시 마일스톤 개수와 lane(같은 L1~L3 경로) 개수 요약 출력, --version 추가
         (템플릿: 마일스톤을 최대 깊이 레벨 기준 한 lane에 표시)
  0.1.0  최초 버전 (CSV/TSV, Notion API 입력, 존재하지 않는 날짜 경고)
"""
__version__ = "0.9.0"
TEMPLATE_VERSION = "0.9.0"  # 이 버전 이상의 템플릿이 필요
import argparse
import calendar
import csv
import io
import json
import os
import re
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

MARKER = '<script id="data" type="text/plain"></script>'


def read_table_file(path):
    text = Path(path).read_text(encoding="utf-8-sig")
    first = text.splitlines()[0] if text else ""
    delim = "\t" if "\t" in first else ","
    rows = csv.reader(io.StringIO(text), delimiter=delim)
    return [r for r in rows if any(c.strip() for c in r)]


def notion_get(url, token):
    req = urllib.request.Request(
        url,
        headers={"Authorization": f"Bearer {token}", "Notion-Version": "2022-06-28"},
    )
    with urllib.request.urlopen(req) as res:
        return json.load(res)


def children(block_id, token):
    out, cursor = [], None
    while True:
        url = f"https://api.notion.com/v1/blocks/{block_id}/children?page_size=100"
        if cursor:
            url += f"&start_cursor={cursor}"
        data = notion_get(url, token)
        out += data["results"]
        if not data.get("has_more"):
            return out
        cursor = data["next_cursor"]


def read_notion_table(page_id, token):
    for block in children(page_id, token):
        if block["type"] == "table":
            return [
                ["".join(t.get("plain_text", "") for t in cell) for cell in row["table_row"]["cells"]]
                for row in children(block["id"], token)
            ]
    sys.exit("페이지에서 표(table) 블록을 찾지 못했습니다. 페이지 ID와 통합 연결 권한을 확인하세요.")


def norm(s):
    return re.sub(r"[\s_]", "", s.lower())


def warn_bad_dates(rows):
    """존재하지 않는 날짜(예: 2026-11-31)를 변환 단계에서 알려준다. 차트에서는 월말로 보정해 그린다."""
    header = [norm(c) for c in rows[0]]
    cols = {n: header.index(n) for n in ("startdate", "enddate", "착수일", "완료일") if n in header}
    for i, row in enumerate(rows[1:], start=2):
        for name, idx in cols.items():
            v = row[idx].strip() if idx < len(row) else ""
            m = re.search(r"(\d{4})[-./](\d{1,2})[-./](\d{1,2})", v)
            if not m:
                continue
            y, mo, d = map(int, m.groups())
            try:
                datetime(y, mo, d)
            except ValueError:
                if 1 <= mo <= 12:
                    fixed = f"{y:04d}-{mo:02d}-{min(d, calendar.monthrange(y, mo)[1]):02d}"
                    print(f"[보정] {i}행 {rows[0][idx]}: 존재하지 않는 날짜 '{v}' -> {fixed}로 그림", file=sys.stderr)
                else:
                    print(f"[경고] {i}행 {rows[0][idx]}: 월 값이 잘못된 날짜 '{v}'", file=sys.stderr)


def summarize(rows):
    """행 수, lane(같은 L1~L3 경로) 수, 마일스톤(날짜가 하나뿐이거나 시작=종료인 행) 수를 요약한다."""
    header = [norm(c) for c in rows[0]]
    get = lambda r, n: r[header.index(n)].strip() if n in header and header.index(n) < len(r) else ""
    lanes, ms = set(), 0
    for r in rows[1:]:
        s, e = get(r, "startdate"), get(r, "enddate")
        if bool(s) != bool(e) or (s and s == e):
            ms += 1
        lanes.add(tuple(get(r, n) for n in ("l1", "l2", "l3")))
    print(f"행 {len(rows) - 1}개 -> lane {len(lanes)}개 (마일스톤 {ms}개)")


def build(rows, template, output):
    tsv = "\n".join(
        "\t".join(c.replace("\t", " ").replace("\n", " ").strip() for c in r) for r in rows
    )
    if "</script" in tsv.lower():
        sys.exit("데이터에 '</script' 문자열이 있어 삽입할 수 없습니다.")
    html = Path(template).read_text(encoding="utf-8")
    m = re.search(r'<meta name="template-version" content="([^"]+)">', html)
    if not m or m.group(1) != TEMPLATE_VERSION:
        print(f"[경고] 템플릿 버전이 {m.group(1) if m else '표시 없음'} 입니다 (필요: {TEMPLATE_VERSION}). "
              "최신 master-schedule-gantt.html을 사용하세요.", file=sys.stderr)
    if MARKER not in html:
        sys.exit("템플릿에서 데이터 삽입 위치를 찾지 못했습니다. 최신 템플릿을 사용하세요.")
    html = html.replace(MARKER, f'<script id="data" type="text/plain">{tsv}</script>')
    Path(output).write_text(html, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="Master Schedule 표를 Gantt HTML로 변환")
    ap.add_argument("input", nargs="?", help="CSV/TSV 파일")
    ap.add_argument("--page-id", help="Notion 페이지 ID (API 사용 시)")
    ap.add_argument("--token", default=os.environ.get("NOTION_TOKEN"), help="Notion 통합 토큰 (기본: $NOTION_TOKEN)")
    ap.add_argument("--template", default=str(Path(__file__).with_name("master-schedule-gantt.html")))
    ap.add_argument("-o", "--output", default="gantt.html")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args()

    if args.input:
        rows = read_table_file(args.input)
    elif args.page_id and args.token:
        rows = read_notion_table(args.page_id, args.token)
    else:
        ap.error("CSV/TSV 파일을 주거나, --page-id 와 토큰(NOTION_TOKEN)을 지정하세요.")

    if len(rows) < 2:
        sys.exit("헤더 아래에 데이터 행이 없습니다.")
    warn_bad_dates(rows)
    summarize(rows)
    build(rows, args.template, args.output)
    print(f"완료: {args.output} (데이터 {len(rows) - 1}행)")


if __name__ == "__main__":
    main()
