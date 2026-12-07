#!/usr/bin/env python3
"""Apps Script(구글 시트 DB) -> Confluence 페이지 첨부 동기화. 주기 실행용(launchd/cron).

  python3 confluence/sync.py            # 데이터가 바뀌었으면 schedule.json 을, 뷰어(out/gantt_master_confluence.html)가 바뀌었으면 뷰어를 올린다
  python3 confluence/sync.py --check    # 설정·접속만 확인(아무것도 올리지 않음)
  python3 confluence/sync.py --dry-run  # 무엇을 올릴지만 보여 준다
  python3 confluence/sync.py --force    # 바뀌지 않았어도 다시 올린다

안전장치: Apps Script 가 오류·빈 데이터를 돌려주면 Confluence 의 기존 파일을 덮어쓰지 않는다. 출력에는 주소·토큰을 찍지 않는다.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from confluence import common as C  # noqa: E402

VIEWER_FILE = ROOT / "out" / "gantt_master_confluence.html"
STATE = C.STATE_DIR / "state.json"


def log(msg):
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}", flush=True)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def load_state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_state(s):
    C.STATE_DIR.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(s), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="구글 시트(Apps Script) -> Confluence 첨부 동기화")
    ap.add_argument("--check", action="store_true", help="설정·접속 확인만")
    ap.add_argument("--dry-run", action="store_true", help="올리지 않고 계획만 출력")
    ap.add_argument("--force", action="store_true", help="바뀌지 않았어도 다시 올림")
    a = ap.parse_args()
    try:
        c = C.load_config()
        if a.check:
            log("연결 방식: " + C.proxy_note(c))
        body, rows = C.fetch_script(c)
        if len(rows) < c["min_rows"] and not a.force:
            raise C.HttpError(f"행이 {len(rows)}개뿐이라 올리지 않습니다 (min_rows={c['min_rows']}; --force 로 무시)")
        if a.check:
            log(f"Apps Script 정상: {len(rows)}행")
            log(f"Confluence 정상: 페이지 '{C.page_info(c)}' (ID {c['page_id']}), 첨부 파일 이름 {c['data_name']} · {c['viewer_name']}")
            log("뷰어 파일: " + ("있음" if VIEWER_FILE.is_file() else "없음 (python3 make_gantt.py 로 빌드하면 생김)"))
            return 0
        st, todo = load_state(), []
        # 'updated'(요청 시각)는 매번 달라지므로 비교에서 뺀다: 행 내용이 같으면 올리지 않는다
        dsha = sha(json.dumps(rows, sort_keys=True, ensure_ascii=False).encode("utf-8"))
        if a.force or st.get("data") != dsha:
            todo.append(("data", c["data_name"], body, "application/json", dsha, f"{len(rows)}행"))
        if VIEWER_FILE.is_file():
            vb = VIEWER_FILE.read_bytes()
            if a.force or st.get("viewer") != sha(vb):
                todo.append(("viewer", c["viewer_name"], vb, "text/html", sha(vb), f"{len(vb) // 1024}KB"))
        else:
            log(f"[안내] 뷰어 파일이 없어 올리지 않습니다 (python3 make_gantt.py 로 빌드 필요)")
        if not todo:
            log(f"변경 없음 ({len(rows)}행)")
            return 0
        for key, name, data, ctype, h, info in todo:
            if a.dry_run:
                log(f"[dry-run] {name} 을 올릴 예정 ({info})")
                continue
            how = C.upload_attachment(c, name, data, ctype, "Gantt Master 자동 동기화 " + time.strftime("%Y-%m-%d %H:%M"))
            st[key] = h
            save_state(st)
            log(f"{name} {how} ({info})")
        return 0
    except (C.ConfigError, C.HttpError) as e:
        log(f"실패: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
