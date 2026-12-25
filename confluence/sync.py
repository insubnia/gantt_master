#!/usr/bin/env python3
"""Apps Script(구글 시트 DB) -> Confluence 페이지 첨부 동기화(대상마다 Confluence 주소·토큰 한 쌍, 데이터 출처(Apps Script 주소·토큰)도 대상별로 지정 가능). 주기 실행용(launchd/cron).

  python3 confluence/sync.py            # 데이터가 바뀌었으면 schedule.json 을, 뷰어(out/gantt_master_confluence.html)가 바뀌었으면 뷰어를 올린다
  python3 confluence/sync.py --check    # 설정·접속만 확인(아무것도 올리지 않음)
  python3 confluence/sync.py --dry-run  # 무엇을 올릴지만 보여 준다
  python3 confluence/sync.py --force    # 바뀌지 않았어도 다시 올린다
  python3 confluence/sync.py --only 2   # 2번째 대상만 (대상은 설정의 confluence_targets)

안전장치: Apps Script 가 오류·빈 데이터를 돌려주면 Confluence 의 기존 파일을 덮어쓰지 않는다. 출력에는 주소·토큰을 찍지 않는다.
"""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

# pythonw.exe(Windows 에서 콘솔 창 없이 실행)는 표준 출력이 없으므로 로그 파일로 돌린다. import 단계의 오류도 남도록 가장 먼저 한다
if sys.stdout is None or sys.stderr is None:
    _d = Path(__file__).resolve().parent / ".state"
    _d.mkdir(exist_ok=True)
    _lf = open(_d / "sync.log", "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or _lf
    sys.stderr = sys.stderr or _lf
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] (pythonw) 시작", file=_lf, flush=True)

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


def tkey(t):
    """대상 구분용 키: 주소·페이지 ID 의 해시(상태 파일에 주소를 남기지 않는다)."""
    return sha((t["base"] + "|" + t["page_id"]).encode("utf-8"))[:12]


def main():
    ap = argparse.ArgumentParser(description="구글 시트(Apps Script) -> Confluence 첨부 동기화 (대상 여러 개)")
    ap.add_argument("--check", action="store_true", help="설정·접속 확인만")
    ap.add_argument("--dry-run", action="store_true", help="올리지 않고 계획만 출력")
    ap.add_argument("--force", action="store_true", help="바뀌지 않았어도 다시 올림")
    ap.add_argument("--only", type=int, metavar="N", help="N 번째 대상만 처리 (1부터)")
    a = ap.parse_args()
    try:
        c = C.load_config()
        targets = c["targets"]
        if a.only is not None:
            if not 1 <= a.only <= len(targets):
                raise C.ConfigError(f"--only 는 1~{len(targets)} 사이여야 합니다")
            targets = [targets[a.only - 1]]
        if a.check:
            log("연결 방식: " + C.proxy_note(c) + f" · Confluence 대상 {len(targets)}개")
            log("뷰어 파일: " + ("있음" if VIEWER_FILE.is_file() else "없음 (python3 make_gantt.py 로 빌드하면 생김)"))
        vb = VIEWER_FILE.read_bytes() if VIEWER_FILE.is_file() else None
        if vb is None and not a.check:
            log("[안내] 뷰어 파일이 없어 올리지 않습니다 (python3 make_gantt.py 로 빌드 필요)")
        srcs = {}  # (주소, 토큰) 이 같은 대상끼리는 데이터를 한 번만 받는다. 값은 (본문, 행 수, 해시) 또는 예외

        def source(d):
            key = (d["script_url"], d["script_token"])
            if key not in srcs:
                try:
                    body, rows = C.fetch_script(d)
                    if len(rows) < C.MIN_ROWS and not a.force:
                        raise C.HttpError(f"행이 {len(rows)}개뿐이라 올리지 않습니다 (빈 데이터로 기존 첨부를 덮어쓰지 않음; --force 로 무시)")
                    # 'updated'(요청 시각)는 매번 달라지므로 비교에서 뺀다: 행 내용이 같으면 올리지 않는다
                    srcs[key] = (body, len(rows), sha(json.dumps(rows, sort_keys=True, ensure_ascii=False).encode("utf-8")))
                except (C.ConfigError, C.HttpError) as e:
                    srcs[key] = e
            if isinstance(srcs[key], Exception):
                raise srcs[key]
            return srcs[key]

        st, bad = load_state(), 0
        for t in targets:
            d = C.target_cfg(c, t)
            lab = t["label"]
            try:
                body, nrows, dsha = source(d)
                if a.check:
                    log(f"[{lab}] Apps Script 정상: {nrows}행")
                    emb = C.embed_viewer(d)
                    log(f"[{lab}] Confluence 정상: 페이지 '{C.page_info(d)}' (ID {d['page_id']}), 첨부 파일 이름 {d['data_name']} · {d['viewer_name']}"
                        + (f" · 페이지 임베드 코드의 뷰어 이름 {emb}" + ("" if emb == d["viewer_name"] else " (다름: 뷰어 생략)") if emb else " · 임베드 코드 못 찾음(뷰어 올림)"))
                    log(f"[{lab}] 경로: Apps Script {C.route_note(d['script_url'], d)} · Confluence {C.route_note(d['base'], d)}")
                    continue
                ts = st.setdefault("targets", {}).setdefault(tkey(t), {})
                todo = []
                if a.force or ts.get("data") != dsha:
                    todo.append(("data", d["data_name"], body, "application/json", dsha, f"{nrows}행"))
                emb = C.embed_viewer(d) if vb is not None else None
                if emb and emb != d["viewer_name"]:  # 이 페이지의 임베드 코드가 다른 이름의 뷰어를 읽으므로 뷰어는 건드리지 않고 데이터만 올린다
                    log(f"[{lab}] 뷰어 생략: 페이지의 임베드 코드는 '{emb}' 를 읽는데 설정 이름은 '{d['viewer_name']}' 입니다 (데이터만 올립니다)")
                elif vb is not None and (a.force or ts.get("viewer") != sha(vb)):
                    todo.append(("viewer", d["viewer_name"], vb, "text/html", sha(vb), f"{len(vb) // 1024}KB"))
                if not todo:
                    log(f"[{lab}] 변경 없음 ({nrows}행)")
                    continue
                for key, name, data, ctype, h, info in todo:
                    if a.dry_run:
                        log(f"[{lab}] [dry-run] {name} 을 올릴 예정 ({info})")
                        continue
                    how = C.upload_attachment(d, name, data, ctype, "Gantt Master 자동 동기화 " + time.strftime("%Y-%m-%d %H:%M"))
                    ts[key] = h
                    save_state(st)
                    log(f"[{lab}] {name} {how} ({info})")
            except (C.ConfigError, C.HttpError) as e:
                bad += 1
                log(f"[{lab}] 실패: {e}")  # 한 대상이 실패해도 다음 대상은 계속한다
        return 1 if bad else 0
    except (C.ConfigError, C.HttpError) as e:
        log(f"실패: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
