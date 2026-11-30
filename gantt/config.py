"""설정 파일(gantt.config.json) 읽기.

위치: 환경변수 GANTT_CONFIG 가 있으면 그 경로, 없으면 저장소 맨 위의 gantt.config.json. (git 에 올라가지 않는다. 예시: gantt.config.example.json)

  {"google": {"client_id": "…apps.googleusercontent.com", "client_secret": "GOCSPX-…"}}

  - client_id    : 구글 시트 편집(브라우저 로그인)에 쓴다. 비밀이 아니다. serve_https.py 가 화면에 알려 준다(/gantt.config.public.json).
  - client_secret: 서버 쪽 로그인 방식(방법 B)에서만 쓴다. HTML·공개 응답에는 절대 넣지 않는다.
"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CID_RE = re.compile(r"[\w.-]+\.apps\.googleusercontent\.com")


def config_path():
    return Path(os.environ.get("GANTT_CONFIG") or ROOT / "gantt.config.json")


def load_config():
    p = config_path()
    if not p.is_file():
        return {}
    try:
        c = json.loads(p.read_text(encoding="utf-8"))
        return c if isinstance(c, dict) else {}
    except (OSError, ValueError) as e:
        print(f"[경고] 설정 파일을 읽지 못했습니다: {p} ({e})", file=sys.stderr)
        return {}


def google_client_id(cfg=None):
    """형식이 맞는 client_id, 없거나 틀리면 빈 문자열."""
    g = (cfg if cfg is not None else load_config()).get("google")
    v = g.get("client_id") if isinstance(g, dict) else ""
    return v.strip() if isinstance(v, str) and CID_RE.fullmatch(v.strip()) else ""


def public_config(cfg=None):
    """화면(브라우저)에 알려도 되는 값만 모은 것. client_secret 등 비밀은 넣지 않는다."""
    cid = google_client_id(cfg)
    return {"google": {"client_id": cid}} if cid else {}
