"""Table을 템플릿에 내장해 단일 HTML을 만든다."""
import re
import sys
from pathlib import Path

TEMPLATE_VERSION = "0.29.0"  # 정확히 이 버전의 템플릿이 필요
MARKER = '<script id="data" type="text/plain"></script>'
THEMES = ("system", "light", "dark")
THEME_META = '<meta name="theme-default" content="system">'


def _cell(c):
    """TSV 셀. 줄바꿈(soft enter)은 보존해야 하므로 따옴표로 감싼다 (템플릿 parse 가 따옴표 안 줄바꿈을 처리)."""
    c = c.replace("\t", " ").replace("\r", "").strip()
    return '"' + c.replace('"', '""') + '"' if "\n" in c or '"' in c else c


def to_tsv(table):
    return "\n".join("\t".join(_cell(c) for c in r) for r in table.as_rows())


def build(table, template, output, theme="system"):
    """theme: 결과물을 처음 열었을 때의 테마. system은 OS 설정을 따르고, 사용자는 화면에서 바꿀 수 있다."""
    if theme not in THEMES:
        sys.exit(f"테마는 {', '.join(THEMES)} 중 하나여야 합니다: {theme}")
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
    if THEME_META in html:
        html = html.replace(THEME_META, THEME_META.replace("system", theme))
    elif theme != "system":
        print("[경고] 템플릿에 theme-default 메타가 없어 --theme 을 적용하지 못했습니다.", file=sys.stderr)
    out = Path(output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out
