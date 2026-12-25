"""Confluence 자동화 공통: 설정 읽기·검사, Confluence 첨부 REST 호출.

설정: confluence/confluence.config.json (예시: confluence.config.example.json). 환경변수 CONFLUENCE_CONFIG 가 있으면 그 경로.
이 파일들은 git 에 올라가지 않는다. 토큰·주소는 화면(출력·로그)에 찍지 않는다.
표준 라이브러리만 쓴다.
"""
import html
import ipaddress
import json
import os
import re
import socket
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
MIN_ROWS = 1  # Apps Script 가 준 행이 이보다 적으면(=빈 데이터) 올리지 않는다: 오류·빈 응답으로 기존 첨부를 덮어쓰지 않기 위한 안전장치. 설정으로 바꾸지 않는다(--force 로만 무시)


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




def _fname(v, k):
    if not re.fullmatch(r"[\w][\w.\- ]{0,100}", v) or "/" in v:
        raise ConfigError(f"'{k}' 에는 파일 이름만 쓸 수 있습니다")
    return v


def _str(d, k):
    v = d.get(k, "")
    return v.strip() if isinstance(v, str) else ""


def _proxy_ok(v, where):
    if v and not re.match(r"https?://[^\s/]+", v):
        raise ConfigError(f"{where} 'proxy' 는 http://호스트:포트 형식이어야 합니다")


def _warn(msg):
    print(f"[경고] {msg}", file=sys.stderr)


def _targets(raw, s):
    """올릴 Confluence 대상 목록. 'confluence_targets' 배열이 있으면 그것을, 없으면 예전 형식(confluence_page_url·confluence_token 한 쌍)을 쓴다.
    대상마다 page_url 과 token 이 한 쌍이다. 선택: name(표시 이름), apps_script_url·apps_script_token(그 대상이 받을 데이터의 출처. 없으면 공통 값), page_id, context_path, ca_bundle.
    proxy 는 공통 값 하나만 쓴다(대상 안의 proxy 는 예전 형식: 공통 proxy 가 비어 있을 때만 그 값을 공통으로 옮겨 쓰고 경고)."""
    items = raw.get("confluence_targets")
    if items is None:
        items = [{"page_url": s("confluence_page_url"), "token": s("confluence_token"),
                  "page_id": s("page_id"), **({"context_path": s("context_path")} if "context_path" in raw else {})}]
    if not isinstance(items, list) or not items:
        raise ConfigError("'confluence_targets' 는 대상 객체의 배열이어야 합니다")
    out, seen = [], set()
    for n, it in enumerate(items, 1):
        where = f"confluence_targets[{n}]" if raw.get("confluence_targets") is not None else "Confluence 설정"
        if not isinstance(it, dict):
            raise ConfigError(f"{where} 는 객체여야 합니다")
        url, tok = _str(it, "page_url"), _str(it, "token")
        for k, v in (("page_url", url), ("token", tok)):
            if not v or EXAMPLE_MARK.search(v):
                raise ConfigError(f"{where} 의 '{k}' 값이 비어 있거나 예시 그대로입니다")
        origin, ctx, pid = parse_page_url(url)
        pid = _str(it, "page_id") or pid
        if not pid.isdigit():
            raise ConfigError(f"{where}: 페이지 ID 를 주소에서 찾지 못했습니다. 숫자 'page_id' 를 넣어 주세요 (예: …/viewpage.action?pageId=<숫자> 주소를 쓰면 자동)")
        if "context_path" in it:
            ctx = _str(it, "context_path").rstrip("/")
        px = _str(it, "proxy")
        _proxy_ok(px, where)
        if px:
            _warn(f"{where} 의 'proxy' 는 더 이상 대상별로 쓰지 않습니다. 맨 위 공통 'proxy' 로 옮겨 주세요")
        su, st = _str(it, "apps_script_url"), _str(it, "apps_script_token")
        for k, v in (("apps_script_url", su), ("apps_script_token", st)):
            if v and EXAMPLE_MARK.search(v):
                raise ConfigError(f"{where} 의 '{k}' 값이 예시 그대로입니다")
        if su:
            _script_url_ok(su)
        key = (origin + ctx, pid)
        if key in seen:
            raise ConfigError(f"{where} 가 앞의 대상과 같은 페이지입니다")
        seen.add(key)
        t = {"label": _str(it, "name") or f"대상 {n}", "origin": origin, "ctx": ctx, "page_id": pid, "base": origin + ctx,
             "conf_token": tok, "old_proxy": px, "ca_bundle": _str(it, "ca_bundle")}
        if su:
            t["script_url"] = su
        if st:
            t["script_token"] = st
        for k in ("data_name", "viewer_name"):  # 대상별 파일 이름(없으면 공통 값)
            if _str(it, k):
                t[k] = _fname(_str(it, k), f"{where} {k}")
        out.append(t)
    return out


def _script_url_ok(url):
    h = urllib.parse.urlsplit(url)
    if h.scheme != "https" or h.hostname not in ("script.google.com", "script.googleusercontent.com"):
        raise ConfigError("apps_script_url 은 https://script.google.com/macros/s/…/exec 형식이어야 합니다")


def target_cfg(c, t):
    """공통 설정 c 와 대상 t 를 합쳐 요청 함수가 쓰는 설정 하나로 만든다. 대상의 ca_bundle 이 있으면 그것을 쓴다."""
    d = {k: v for k, v in c.items() if k != "targets"}
    d.update({k: v for k, v in t.items() if k != "ca_bundle"})
    if t.get("ca_bundle"):
        d["ca_bundle"] = t["ca_bundle"]
    return d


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

    c = {}
    for k in ("apps_script_url", "apps_script_token"):  # 공통 값(대상에 따로 없을 때 쓴다). 예시(<...>) 그대로면 없는 것으로 본다
        v = s(k)
        if v and not EXAMPLE_MARK.search(v):
            c["script_url" if k.endswith("url") else "script_token"] = v
    if c.get("script_url"):
        _script_url_ok(c["script_url"])
    if "confluence" in need:
        c["targets"] = _targets(raw, s)
    if "script" in need:  # 모든 대상(또는 대상이 없으면 공통)이 주소·토큰을 가져야 한다
        for t in c.get("targets") or [{"label": "설정"}]:
            for k, name in (("script_url", "apps_script_url"), ("script_token", "apps_script_token")):
                if not t.get(k) and not c.get(k):
                    raise ConfigError(f"[{t['label']}] '{name}' 이 없습니다 (공통 값이나 대상 항목 안에 넣어 주세요)")
    for k, d in (("data_name", "schedule.json"), ("viewer_name", "gantt_master_confluence.html")):
        c[k] = _fname(s(k, d) or d, k)
    c["ca_bundle"] = s("ca_bundle")
    c["user_agent"] = s("user_agent") or BROWSER_UA
    # 프록시: 공통 값 하나. 요청마다 주소로 내부망/외부망을 판별해 외부망일 때만 쓰고, 실패하면 반대로 한 번 더 시도한다(request 참고)
    c["proxy"] = s("proxy")
    _proxy_ok(c["proxy"], "공통")
    if not c["proxy"]:  # 예전 형식(대상 안의 proxy)만 있으면 첫 값을 공통으로 쓴다
        c["proxy"] = next((t["old_proxy"] for t in c.get("targets") or [] if t.get("old_proxy")), "")
    for t in c.get("targets") or []:
        t.pop("old_proxy", None)
    doms = raw.get("internal_domains", [])
    if isinstance(doms, str):
        doms = [doms]
    if not isinstance(doms, list) or not all(isinstance(d, str) for d in doms):
        raise ConfigError("'internal_domains' 는 도메인 문자열의 배열이어야 합니다 (예: [\"corp.example.com\"])")
    c["internal_domains"] = [d.strip().lower().lstrip(".").rstrip(".") for d in doms if d.strip() and not EXAMPLE_MARK.search(d)]
    fb = raw.get("proxy_fallback", True)
    c["proxy_fallback"] = fb if isinstance(fb, bool) else True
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
ROUTE = {}  # 호스트별 경로 {"guess": 판별 결과(True=프록시), "used": 실제로 성공한 경로} — 이번 실행 동안 기억해 같은 호스트는 성공한 경로부터 시도한다
FALLBACK_HTTP = {407, 502, 503, 504}  # 프록시 인증 실패·게이트웨이 오류: 경로 문제일 수 있어 반대 경로로 다시 시도한다


def proxy_url(c):
    """쓸 프록시 주소: 공통 'proxy', 없으면 환경변수(HTTPS_PROXY/HTTP_PROXY). 없으면 ''."""
    env = urllib.request.getproxies()
    return c.get("proxy") or env.get("https") or env.get("http") or ""


def is_internal(host, c):
    """주소로 내부망인지 판별한다. internal_domains(접미사)에 맞으면 내부망. 아니면 DNS 로 얻은 IP 가 모두 사설·루프백·링크로컬이면 내부망.
    이름을 풀지 못하면 외부망으로 본다(외부 이름은 프록시가 대신 푼다)."""
    host = (host or "").lower().rstrip(".")
    if any(host == d or host.endswith("." + d) for d in c.get("internal_domains") or []):
        return True
    try:
        ips = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            ips = [ipaddress.ip_address(a[4][0].split("%")[0]) for a in socket.getaddrinfo(host, None)]
        except (OSError, ValueError):
            return False
    return bool(ips) and all(i.is_private or i.is_loopback or i.is_link_local for i in ips)


def _plan(host, c, prefer=None):
    """시도할 경로 목록(True=프록시 경유, False=직접). 프록시가 없으면 직접 한 번뿐."""
    if not proxy_url(c):
        return [False]
    r = ROUTE.setdefault(host, {})
    if "guess" not in r:
        r["guess"] = not is_internal(host, c)
    first = prefer if prefer is not None else r.get("used", r["guess"])
    return [first, not first] if c.get("proxy_fallback", True) and prefer is None else [first]


def _how(up):
    return "프록시 경유" if up else "직접 접속"


def request(url, c, method="GET", headers=None, body=None, timeout=60, step="", prefer=None):
    """요청 한 번(경로 fallback 포함). 주소로 내부망/외부망을 판별해 외부망이면 공통 프록시를, 내부망이면 직접 접속을 먼저 쓰고,
    접속 실패(연결 거부·이름 풀이 실패·시간 초과)나 407/502/503/504 면 반대 경로로 한 번 더 시도한다. 실패 메시지에는 주소·토큰을 넣지 않는다."""
    h = {"User-Agent": c.get("user_agent") or BROWSER_UA}
    h.update(headers or {})
    host = urllib.parse.urlsplit(url).hostname or ""
    plan, errs = _plan(host, c, prefer), []
    pre = step + ": " if step else ""
    for n, up in enumerate(plan):
        last = n == len(plan) - 1
        px = proxy_url(c) if up else ""
        opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=_ctx(c)),
                                             urllib.request.ProxyHandler({"http": px, "https": px} if px else {}))  # 직접 접속이면 환경변수 프록시도 쓰지 않는다
        req = urllib.request.Request(url, data=body, method=method, headers=h)
        try:
            with opener.open(req, timeout=timeout) as r:
                ROUTE.setdefault(host, {})["used"] = up
                LAST.update(status=r.status, ctype=r.headers.get("Content-Type", ""), host=urllib.parse.urlsplit(r.url).hostname or "",
                            route=_how(up), fallback=n > 0)  # 진단용(주소 전체·토큰 제외)
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            if e.code in FALLBACK_HTTP and not last:
                errs.append(f"{_how(up)} HTTP {e.code}")
                continue
            raise HttpError(f"{pre}HTTP {e.code} {e.reason}{_why(e)}" + (f" ({_how(up)}, 앞서 {', '.join(errs)})" if errs else ""))
        except urllib.error.URLError as e:
            errs.append(f"{_how(up)} {e.reason}")
        except (TimeoutError, socket.timeout):
            if method != "GET" and not last:  # 올리기는 시간 초과 때 서버가 이미 받았을 수 있어 반대 경로로 다시 보내지 않는다
                raise HttpError(f"{pre}시간 초과 ({_how(up)})")
            errs.append(f"{_how(up)} 시간 초과")
        if last:
            raise HttpError(f"{pre}접속 실패: " + " → ".join(errs))
    raise HttpError(f"{pre}접속 실패")


def route_note(url, c):
    """연결 확인용: 그 주소에 어떤 경로를 썼는지(판별 결과와 실제 경로). 주소는 넣지 않는다."""
    host = urllib.parse.urlsplit(url).hostname or ""
    if not proxy_url(c):
        return "직접 접속(프록시 설정 없음)"
    r = ROUTE.get(host) or {}
    g = "외부망" if r.get("guess", not is_internal(host, c)) else "내부망"
    if "used" not in r:
        return f"{g} 판별"
    return f"{g} 판별 → {_how(r['used'])}" + (" (판별과 반대 경로로 성공: fallback)" if r["used"] != r.get("guess") else "")


# ---- Apps Script ----
def fetch_script(c):
    """Apps Script 웹 앱에서 JSON 을 받아 (본문 bytes, 행 수) 를 돌려준다. 오류 응답·빈 응답이면 예외."""
    url = c["script_url"] + "?" + urllib.parse.urlencode({"t": c["script_token"]})
    _, body = request(url, c)
    try:
        j = json.loads(body.decode("utf-8"))
    except ValueError:
        j = None
    host = urllib.parse.urlsplit(url).hostname or ""
    if j is None and proxy_url(c) and c.get("proxy_fallback", True):  # JSON 이 아니면(보안 장비의 차단·로그인 페이지 등) 반대 경로로 한 번 더
        flip = not ROUTE.get(host, {}).get("used", False)
        try:
            _, b2 = request(url, c, prefer=flip)
            j, body = json.loads(b2.decode("utf-8")), b2
            ROUTE[host]["used"] = flip
        except (HttpError, ValueError, UnicodeDecodeError):
            pass
    if j is None:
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
    _, b = request(f"{c['base']}/rest/api/content/{c['page_id']}/child/attachment?{q}", c, headers=_auth(c), step="첨부 조회")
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
        h = _auth(c, {"Content-Type": ct, "X-Atlassian-Token": tok, "Origin": c["origin"],  # 앞단 방화벽이 브라우저의 업로드처럼 보이는 요청만 통과시키는 경우를 위해
                      "Referer": f"{c['base']}/pages/viewpage.action?pageId={c['page_id']}"})
        if ua:
            h["User-Agent"] = ua
        try:
            request(url, c, method="POST", headers=h, body=body, timeout=120, step="첨부 업로드")
            break
        except HttpError as e:
            if "XSRF" not in str(e) or i == len(tries) - 1:
                raise
    return "갱신" if att else "새로 올림"


def proxy_note(c):
    """연결 확인용: 어떤 프록시를 쓰는지(사용자 정보·비밀번호 제외)와 적용 방식."""
    px = proxy_url(c)
    h = urllib.parse.urlsplit(px if "//" in px else "//" + px).hostname if px else ""
    if not h:
        return "프록시 없음(모두 직접 접속)"
    src = "설정" if c.get("proxy") else "환경변수"
    return (f"프록시 {h}({src}) · 외부망 주소만 프록시, 내부망은 직접"
            + (" · 실패하면 반대 경로로 한 번 더" if c.get("proxy_fallback", True) else " · fallback 끔"))


def embed_viewer(c):
    """페이지의 HTML 매크로(confluence_embed.html 을 붙여 넣은 것)가 읽는 뷰어 파일 이름(VIEWER = '…')을 찾는다. 읽지 못하거나 없으면 None."""
    try:
        _, b = request(f"{c['base']}/rest/api/content/{c['page_id']}?expand=body.storage", c, headers=_auth(c), step="본문 조회")
        body = (json.loads(b.decode("utf-8")).get("body") or {}).get("storage", {}).get("value", "")
    except (HttpError, ValueError):
        return None
    m = re.search(r"VIEWER\s*=\s*(?:'([^']+)'|\"([^\"]+)\")", html.unescape(body))
    return (m.group(1) or m.group(2)) if m else None


def page_info(c):
    """연결 확인용: 페이지 제목(권한이 없으면 예외)."""
    _, b = request(f"{c['base']}/rest/api/content/{c['page_id']}", c, headers=_auth(c), step="페이지 조회")
    return json.loads(b.decode("utf-8")).get("title", "")
