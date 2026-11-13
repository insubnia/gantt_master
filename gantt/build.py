"""Table을 템플릿에 내장해 단일 HTML을 만든다."""
import re
import sys
from pathlib import Path

TEMPLATE_VERSION = "0.10.0"  # 정확히 이 버전의 템플릿이 필요
MARKER = '<script id="data" type="text/plain"></script>'


def to_tsv(table):
    return "\n".join(
        "\t".join(c.replace("\t", " ").replace("\n", " ").strip() for c in r) for r in table.as_rows()
    )


def build(table, template, output):
    tsv = to_tsv(table)
    if "</script" in tsv.lower():
        sys.exit("데이터에 '</script' 문자열이 있어 삽입할 수 없습니다.")
    html = Path(template).read_text(encoding="utf-8")
    m = re.search(r'<meta name="template-version" content="([^"]+)">', html)
    if not m or m.group(1) != TEMPLATE_VERSION:
        print(f"[경고] 템플릿 버전이 {m.group(1) if m else '표시 없음'} 입니다 (필요: {TEMPLATE_VERSION}). "
              "최신 template/master-schedule-gantt.html을 사용하세요.", file=sys.stderr)
    if MARKER not in html:
        sys.exit("템플릿에서 데이터 삽입 위치를 찾지 못했습니다. 최신 템플릿을 사용하세요.")
    html = html.replace(MARKER, f'<script id="data" type="text/plain">{tsv}</script>')
    out = Path(output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out
