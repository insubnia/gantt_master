"""빌드된 gantt_master.html -> Confluence 용 뷰어 HTML.

동적 내보내기(화면의 Export)와 같은 규칙으로 '읽기 전용 뷰어'를 만든다: Pro 표시·Sourced DB 영역 제거, 편집 기능 끔,
그리고 데이터 주소를 박아 넣어 열면 자동으로 그 주소(Confluence 첨부 schedule.json)를 불러오고 주기적으로 다시 읽는다.
박아 넣는 것은 '경로'뿐이다(호스트·토큰 없음).
"""
import json
import re

from .common import data_path

KEEP = '<div id="srcbox" hidden><textarea id="src"></textarea></div>'
GE = '<meta name="gantt-' + 'edit" content="off">'  # 소스 글자와 겹치지 않도록 조각을 이어 붙인다


def make_viewer(html, c):
    if not re.search(r"<details>\s*<summary>Sourced DB</summary>[\s\S]*?</details>", html):
        raise ValueError("Sourced DB 영역을 찾지 못했습니다 (템플릿 확인)")
    h = re.sub(r"<details>\s*<summary>Sourced DB</summary>[\s\S]*?</details>", lambda m: KEEP, html, count=1)
    h = re.sub(r'(id="dburl")\s+value="[^"]*"', r"\1", h)
    h = re.sub(r'<script id="ntok"[\s\S]*?</script>\n?', "", h)  # Notion 토큰은 넣지 않는다
    h = re.sub(r'(<h1>[^<]*?)\s*<span class="pro">Pro</span>', r"\1", h).replace("<title>Gantt Master Pro</title>", "<title>Gantt Master</title>")
    if GE not in h:
        h = re.sub(r'(<meta name="theme-default"[^>]*>)', lambda m: m.group(1) + "\n" + GE, h, count=1)
    conf = {"src": data_path(c)}
    if c["refresh"]:
        conf["refresh"] = c["refresh"]
    tag = "<script>window.GANTT_CONF=" + json.dumps(conf).replace("<", "\\u003c") + ";</script>\n"
    i = h.index('<script id="data"')
    return h[:i] + tag + h[i:]
