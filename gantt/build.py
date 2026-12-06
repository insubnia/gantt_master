"""Table을 템플릿에 내장해 단일 HTML을 만든다."""
import os
import re
import sys
from pathlib import Path

from .holidays import to_json as holidays_json

TEMPLATE_VERSION = "0.46.1"  # 정확히 이 버전의 템플릿이 필요
MARKER = '<script id="data" type="text/plain"></script>'
HOL_MARKER = '<script id="holidays" type="application/json"></script>'
THEMES = ("system", "light", "dark")
THEME_META = '<meta name="theme-default" content="system">'


def _cell(c):
    """TSV 셀. 줄바꿈(soft enter)은 보존해야 하므로 따옴표로 감싼다 (템플릿 parse 가 따옴표 안 줄바꿈을 처리)."""
    c = c.replace("\t", " ").replace("\r", "").strip()
    return '"' + c.replace('"', '""') + '"' if "\n" in c or '"' in c else c


def to_tsv(table):
    return "\n".join("\t".join(_cell(c) for c in r) for r in table.as_rows())


def build(table, template, output, theme="system", notion_token=None, db_url=None, holidays=None, transform=None):
    """theme: 결과물을 처음 열었을 때의 테마. system은 OS 설정을 따르고, 사용자는 화면에서 바꿀 수 있다."""
    if theme not in THEMES:
        sys.exit(f"테마는 {', '.join(THEMES)} 중 하나여야 합니다: {theme}")
    tsv = to_tsv(table) if table is not None else ""  # table=None: 데이터 없이 만든다 (열면 템플릿 내장 예시가 오늘 기준으로 그려진다)
    if "</script" in tsv.lower():
        sys.exit("데이터에 '</script' 문자열이 있어 삽입할 수 없습니다.")
    html = Path(template).read_text(encoding="utf-8")
    m = re.search(r'<meta name="template-version" content="([^"]+)">', html)
    if not m or m.group(1) != TEMPLATE_VERSION:
        print(f"[경고] 템플릿 버전이 {m.group(1) if m else '표시 없음'} 입니다 (필요: {TEMPLATE_VERSION}). "
              "최신 template/master-schedule-gantt.html을 사용하세요.", file=sys.stderr)
    if MARKER not in html:
        sys.exit("템플릿에서 데이터 삽입 위치를 찾지 못했습니다. 최신 템플릿을 사용하세요.")
    if tsv:
        html = html.replace(MARKER, f'<script id="data" type="text/plain">{tsv}</script>')
    if holidays and HOL_MARKER in html:  # 구글 캘린더 '대한민국의 휴일' 공휴일 (빌드 시점에 받은 만큼)
        html = html.replace(HOL_MARKER, f'<script id="holidays" type="application/json">{holidays_json(holidays)}</script>')
    if notion_token:  # 환경변수 NOTION_TOKEN(또는 --token)이 있을 때만 화면에서 Notion DB 를 직접 읽을 수 있도록 토큰을 넣는다 (내보내기 파일에는 넣지 않음)
        if re.search(r"[<>&\s]", notion_token):
            sys.exit("Notion 토큰 형식이 올바르지 않습니다.")
        html = html.replace('<script id="data"', f'<script id="ntok" type="text/plain">{notion_token}</script>\n<script id="data"', 1)
        print("[주의] 시험용 파일에는 Notion 토큰이 들어갑니다. 공유하지 마세요 (동적/정적 내보내기 파일에는 들어가지 않습니다).", file=sys.stderr)
    gcid = os.environ.get("GOOGLE_CLIENT_ID", "").strip()  # Google OAuth 클라이언트 ID (비밀 아님): 구글 시트 편집 로그인에 쓴다
    if gcid:
        if not re.fullmatch(r"[\w.-]+\.apps\.googleusercontent\.com", gcid):
            sys.exit("GOOGLE_CLIENT_ID 형식이 올바르지 않습니다 (…apps.googleusercontent.com).")
        html = html.replace('<meta name="google-client-id" content="">', f'<meta name="google-client-id" content="{gcid}">', 1)
    if db_url:  # 시험용 파일: DB URL 입력칸을 미리 채운다
        if re.search(r'[<>&"\s]', db_url) or 'id="dburl"' not in html:
            sys.exit("DB URL 을 넣을 수 없습니다.")
        html = html.replace('id="dburl"', f'id="dburl" value="{db_url}"', 1)
    if THEME_META in html:
        html = html.replace(THEME_META, THEME_META.replace("system", theme))
    elif theme != "system":
        print("[경고] 템플릿에 theme-default 메타가 없어 --theme 을 적용하지 못했습니다.", file=sys.stderr)
    if transform:  # Confluence 뷰어처럼 기능을 뺀 변형(transform 이 /*@PRO*/ 구간을 지우고 /*@VIEWER 구간을 살린다)
        html = transform(html)
    else:  # Pro: 뷰어 전용 코드는 넣지 않는다. 동적 HTML 내보내기가 편집 코드를 잘라낼 수 있도록 PRO·IMPORT 구간 표시는 남긴다
        html = re.sub(r"/\*@VIEWER[\s\S]*?@\*/\n?", "", html).replace("/*@READLIB*/\n", "").replace("/*@/READLIB*/\n", "")
    out = Path(output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html, encoding="utf-8")
    return out
