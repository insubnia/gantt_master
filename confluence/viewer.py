"""템플릿 -> Confluence 읽기 전용 뷰어 HTML.

뷰어는 '보기만 가능한' 파일이라 편집·저장·DB 선택 코드를 숨기는 것이 아니라 아예 빼서 만든다.
  - 템플릿의 PRO 구간(표시: /*@PRO*/ ... /*@/PRO*/)(파일 연결·저장·편집 모드·끌기/붙여넣기/삭제·의존성 연결·편집 창·즐겨찾기·Notion·구글 시트·xlsx)을 통째로 삭제
  - 그 자리에 /*@VIEWER ... @*/ 안의 작은 읽기 전용 로더(GANTT_CONF.src 를 읽어 그리고 주기적으로 갱신)를 넣는다
  - DB URL·파일 선택·모드·저장 등 화면 요소(<!--FSRC-->)와 Sourced DB 영역·Pro 표시를 뺀다
페이지 ID·주소·토큰은 들어가지 않는다. 데이터 주소(window.GANTT_CONF)는 Confluence 임베드 코드(confluence_embed.html)가 넣어 준다.
"""
import re

KEEP = '<div id="srcbox" hidden><textarea id="src"></textarea></div>'
GE = '<meta name="gantt-' + 'edit" content="off">'  # 소스 글자와 겹치지 않도록 조각을 이어 붙인다
# 뷰어에 남아 있으면 안 되는 기능의 흔적. 하나라도 있으면 빌드를 멈춘다. (내보내기(CSV·HTML·draw.io·PPT)는 새 파일로 저장하는 보기 기능이라 남긴다: showSaveFilePicker·createWritable 허용)
FORBIDDEN = ["showOpenFilePicker", "accounts.google.com", "api.notion.com",
             "gsEnter", "buildXlsx", "attachGsheet", "readNotion", "openEd(", "commitRows", "queueSave", "function doPaste",
             "function addDep", "indexedDB", "notion.so", "xlsxParse", "readGsheet", "readUrlText", "docs.google.com"]


def make_viewer(html):
    for mk in ("/*@PRO*/", "/*@/PRO*/", "/*@READLIB*/", "/*@/READLIB*/", "/*@VIEWER", "/*@IMPORT"):
        if html.count(mk) != 1:
            raise ValueError(f"템플릿의 구간 표시를 찾지 못했습니다: {mk} (템플릿 확인)")
    h = re.sub(r"/\*@PRO\*/[\s\S]*?/\*@/PRO\*/", "", html, count=1)
    h = re.sub(r"/\*@READLIB\*/[\s\S]*?/\*@/READLIB\*/\n?", "", h, count=1)
    h = re.sub(r"/\*@IMPORT[\s\S]*?@\*/\n?", "", h, count=1)  # 가져오기(내보낸 동적 HTML 용) 코드는 뷰어에 넣지 않는다
    h = h.replace("/*@VIEWER", "", 1).replace("@*/", "", 1)
    if not re.search(r"<details>\s*<summary>Sourced DB</summary>[\s\S]*?</details>", h):
        raise ValueError("Sourced DB 영역을 찾지 못했습니다 (템플릿 확인)")
    h = re.sub(r"<details>\s*<summary>Sourced DB</summary>[\s\S]*?</details>", lambda m: KEEP, h, count=1)
    h, k = re.subn(r"<!--FSRC-->[\s\S]*?<!--/FSRC-->\n?", "", h, count=1)
    if not k:
        raise ValueError("DB 연결 영역(<!--FSRC-->)을 찾지 못했습니다 (템플릿 확인)")
    h = re.sub(r'<script id="ntok"[\s\S]*?</script>\n?', "", h)  # Notion 토큰은 넣지 않는다
    h = re.sub(r'(<h1>[^<]*?)\s*<span class="pro">Pro</span>', r"\1", h, count=1)
    h = h.replace("<title>Gantt Master Pro</title>", "<title>Gantt Master</title>", 1)  # 맨 앞 <title> 한 곳만 (스크립트 안의 같은 글자는 건드리지 않는다)
    h = re.sub(r'(<meta name="theme-default"[^>]*>)', lambda m: m.group(1) + "\n" + GE + '\n<meta name="gantt-viewer" content="1">', h, count=1)
    bad = [w for w in FORBIDDEN if w in h]
    if bad:
        raise ValueError("뷰어에 남아 있으면 안 되는 코드가 있습니다: " + ", ".join(bad))
    return h
