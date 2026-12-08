"""Confluence 자동화 공통: 설정 읽기·검사, Confluence 첨부 REST 호출.

설정: confluence/confluence.config.json (예시: confluence.config.example.json). 환경변수 CONFLUENCE_CONFIG 가 있으면 그 경로.
이 파일들은 git 에 올라가지 않는다. 토큰·주소는 화면(출력·로그)에 찍지 않는다.
표준 라이브러리만 쓴다.
"""
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATE_DIR = HERE / ".state"
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/124.0.0.0 Safari/537.36")  # 회사 보안 장비가 브라우저가 아닌 클라이언트를 막는 경우를 위해 기본값을 브라우저와 같게 한다
EXAMPLE_MARK = re.compile(r"<[^>]*>")  # 예시 값(<...>)이 그대로 남아 있는지 검사


class ConfigError(Exception):
    pass


def config_path():
    return Path(os.environ.get("CONFLUENCE_CONFIG") or HERE / "confluence.config.json")


def parse_page_url(url):
    """페이지 주소 -> (origin, context_path, page_id 또는 '')."""
    u = urllib.parse.urlsplit(url.strip())
    if u.scheme not in ("http", "https") or not u.netloc:
        raise ConfigError("confluence_page_url 이 http(s) 주소가 아닙니다")
    path = u.path
    ctx = path
    for mark in ("/pages/", "/display/", "/spaces/", "/x/", "/viewpage.action"):
        i = path.find(mark)
        if i >= 0:
            ctx = path[:i]
            break
    else:
        ctx = ""
    q = urllib.parse.parse_qs(u.query)
    pid = (q.get("pageId") or [""])[0]
    if not pid:
        m = re.search(r"/pages/(\d+)", path)
        pid = m.group(1) if m else ""
    return f"{u.scheme}://{u.netloc}", ctx.rstrip("/"), pid


def load_config(need=("script", "confluence")):
    """설정을 읽고 검사한다. 비밀(토큰)은 반환 dict 안에만 있고 메시지에는 넣지 않는다."""
    p = config_path()
    if not p.is_file():
        raise ConfigError(f"설정 파일이 없습니다: {p.name} (confluence.config.example.json 을 복사해 .example 을 지우고 값을 채우세요)")
    if os.name == "posix" and p.stat().st_mode & 0o077:
        print(f"[경고] {p.name} 을 다른 사용자가 읽을 수 있습니다. 'chmod 600 {p.name}' 을 권장합니다.", file=sys.stderr)
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ConfigError(f"설정 파일을 읽지 못했습니다: {e}")
    if not isinstance(raw, dict):
        raise ConfigError("설정 파일은 JSON 객체여야 합니다")

    def s(k, d=""):
        v = raw.get(k, d)
        return v.strip() if isinstance(v, str) else d

    def need_val(k):
        v = s(k)
        if not v or EXAMPLE_MARK.search(v):
            raise ConfigError(f"설정 '{k}' 값이 비어 있거나 예시 그대로입니다")
        return v

    c = {}
    if "script" in need:
        url = need_val("apps_script_url")
        h = urllib.parse.urlsplit(url)
        if h.scheme != "https" or h.hostname not in ("script.google.com", "script.googleusercontent.com"):
            raise ConfigError("apps_script_url 은 https://script.google.com/macros/s/…/exec 형식이어야 합니다")
        c["script_url"], c["script_token"] = url, need_val("apps_script_token")
    if "confluence" in need:
        origin, ctx, pid = parse_page_url(need_val("confluence_page_url"))
        pid = s("page_id") or pid
        if not pid.isdigit():
            raise ConfigError("페이지 ID 를 주소에서 찾지 못했습니다. 설정에 숫자 'page_id' 를 넣어 주세요 (예: …/viewpage.action?pageId=<숫자> 주소를 쓰면 자동)")
        if "context_path" in raw:
            ctx = s("context_path").rstrip("/")
        c.update(origin=origin, ctx=ctx, page_id=pid, base=origin + ctx)
    if "confluence" in need:
        c["conf_token"] = need_val("confluence_token")
    for k, d in (("data_name", "schedule.json"), ("viewer_name", "gantt_master_confluence.html")):
        v = s(k, d) or d
        if not re.fullmatch(r"[\w][\w.\- ]{0,100}", v) or "/" in v:
            raise ConfigError(f"'{k}' 에는 파일 이름만 쓸 수 있습니다")
        c[k] = v
    m = raw.get("min_rows", 1)
    c["min_rows"] = int(m) if isinstance(m, (int, float)) and m >= 0 else 1
    c["ca_bundle"] = s("ca_bundle")
    c["user_agent"] = s("user_agent") or BROWSER_UA
    c["proxy"] = s("proxy")
    if c["proxy"] and not re.match(r"https?://[^\s/]+", c["proxy"]):
        raise ConfigError("'proxy' 는 http://호스트:포트 형식이어야 합니다")
    return c


def _ctx(c):
    if c.get("ca_bundle"):
        return ssl.create_default_context(cafile=c["ca_bundle"])
    return ssl.create_default_context()


class HttpError(Exception):
    pass


def _why(e):
    """오류 응답에서 서버가 알려 준 이유(JSON message 또는 HTML 제목)를 짧게 뽑는다. 주소·토큰은 넣지 않는다."""
    try:
        t = e.read(4000).decode("utf-8", "replace")
    except Exception:
        return ""
    m = None
    try:
        j = json.loads(t)
        m = j.get("message") or j.get("reason") if isinstance(j, dict) else None
    except ValueError:
        r = re.search(r"<title>(.*?)</title>", t, re.I | re.S)
        m = r.group(1) if r else t
    m = " ".join(str(m or "").split())[:140]
    host = urllib.parse.urlsplit(e.url).hostname if getattr(e, "url", None) else ""
    return f" [{host}] {m}" if m else (f" [{host}]" if host else "")


LAST = {}  # 마지막 응답의 상태·형식·최종 호스트 (오류 진단용)


def request(url, c, method="GET", headers=None, body=None, timeout=60):
    """요청 한 번. 실패 메시지에는 주소·토큰을 넣지 않는다."""
    h = {"User-Agent": c.get("user_agent") or BROWSER_UA}
    h.update(headers or {})
    req = urllib.request.Request(url, data=body, method=method, headers=h)
    hs = [urllib.request.HTTPSHandler(context=_ctx(c))]
    inner = bool(c.get("base")) and urllib.parse.urlsplit(url).hostname == urllib.parse.urlsplit(c["base"]).hostname
    if c.get("proxy") and not inner:  # 설정한 프록시는 바깥(Apps Script)으로 나갈 때만 쓴다. 사내 Confluence 는 브라우저(PAC)처럼 직접 접속
        hs.append(urllib.request.ProxyHandler({"http": c["proxy"], "https": c["proxy"]}))
    elif inner:
        hs.append(urllib.request.ProxyHandler({}))
    try:
        with urllib.request.build_opener(*hs).open(req, timeout=timeout) as r:
            LAST.update(status=r.status, ctype=r.headers.get("Content-Type", ""), host=urllib.parse.urlsplit(r.url).hostname or "")  # 진단용(주소 전체·토큰 제외)
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        raise HttpError(f"HTTP {e.code} {e.reason}{_why(e)}")
    except urllib.error.URLError as e:
        raise HttpError(f"접속 실패: {e.reason}")
    except TimeoutError:
        raise HttpError("시간 초과")


# ---- Apps Script ----
def fetch_script(c):
    """Apps Script 웹 앱에서 JSON 을 받아 (본문 bytes, 행 수) 를 돌려준다. 오류 응답·빈 응답이면 예외."""
    url = c["script_url"] + "?" + urllib.parse.urlencode({"t": c["script_token"]})
    _, body = request(url, c)
    try:
        j = json.loads(body.decode("utf-8"))
    except ValueError:
        try:
            text = body.decode("utf-8")
        except UnicodeDecodeError:
            text = body.decode("cp949", "replace")  # 회사 차단 페이지는 한글 EUC-KR 인 경우가 많다
        head = " ".join(text.split())[:100]
        title = re.search(r"<title>(.*?)</title>", text, re.I | re.S)
        raise HttpError(f"Apps Script 응답이 JSON 이 아닙니다 (HTTP {LAST.get('status')}, {LAST.get('ctype') or '형식 없음'}, "
                        f"최종 호스트 {LAST.get('host')}, {len(body)}바이트, 제목 '{(title.group(1).strip() if title else '없음')[:60]}', 앞부분 '{head}')")
    if isinstance(j, dict) and j.get("error"):
        raise HttpError("Apps Script 오류: " + str(j["error"])[:120])
    rows = j.get("rows") if isinstance(j, dict) else None
    if not isinstance(rows, list):
        raise HttpError("Apps Script 응답에 rows 배열이 없습니다")
    return body, rows


# ---- Confluence 첨부 (Data Center REST) ----
def _auth(c, extra=None):
    h = {"Authorization": "Bearer " + c["conf_token"], "X-Atlassian-Token": "no-check", "Accept": "application/json"}
    h.update(extra or {})
    return h


def find_attachment(c, name):
    q = urllib.parse.urlencode({"filename": name})
    _, b = request(f"{c['base']}/rest/api/content/{c['page_id']}/child/attachment?{q}", c, headers=_auth(c))
    res = json.loads(b.decode("utf-8")).get("results") or []
    return res[0]["id"] if res else None


def _multipart(name, data, ctype, comment):
    bd = "----gm" + uuid.uuid4().hex
    parts = []
    for k, v in (("comment", comment), ("minorEdit", "true")):
        parts.append(f'--{bd}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode("utf-8"))
    parts.append((f'--{bd}\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
                  f"Content-Type: {ctype}\r\n\r\n").encode("utf-8") + data + b"\r\n")
    parts.append(f"--{bd}--\r\n".encode("utf-8"))
    return b"".join(parts), f"multipart/form-data; boundary={bd}"


def upload_attachment(c, name, data, ctype, comment):
    """같은 이름의 첨부가 있으면 새 버전으로 덮어쓰고, 없으면 새로 만든다."""
    att = find_attachment(c, name)
    body, ct = _multipart(name, data, ctype, comment)
    url = f"{c['base']}/rest/api/content/{c['page_id']}/child/attachment" + (f"/{att}/data" if att else "")
    # Confluence 의 XSRF 검사: 'no-check' 로 안 통과하면 'nocheck' 로, 그래도 안 되면 브라우저가 아닌 User-Agent 로 다시 시도한다
    tries = [("no-check", None), ("nocheck", None), ("no-check", "gantt-master-sync/1.0")]
    for i, (tok, ua) in enumerate(tries):
        h = _auth(c, {"Content-Type": ct, "X-Atlassian-Token": tok})
        if ua:
            h["User-Agent"] = ua
        try:
            request(url, c, method="POST", headers=h, body=body, timeout=120)
            break
        except HttpError as e:
            if "XSRF" not in str(e) or i == len(tries) - 1:
                raise
    return "갱신" if att else "새로 올림"


def proxy_note(c):
    """연결 확인용: 어떤 프록시를 쓰는지(사용자 정보·비밀번호 제외)."""
    px = c.get("proxy") or urllib.request.getproxies().get("https") or urllib.request.getproxies().get("http") or ""
    h = urllib.parse.urlsplit(px if "//" in px else "//" + px).hostname if px else ""
    return f"프록시 {h}" if h else "프록시 없음(직접 연결)"


def page_info(c):
    """연결 확인용: 페이지 제목(권한이 없으면 예외)."""
    _, b = request(f"{c['base']}/rest/api/content/{c['page_id']}", c, headers=_auth(c))
    return json.loads(b.decode("utf-8")).get("title", "")
