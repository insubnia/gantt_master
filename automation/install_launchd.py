#!/usr/bin/env python3
"""macOS launchd 에 sync.py 주기 실행을 등록/해제한다. (사용자 로그인 중에만 실행되는 LaunchAgent)

  python3 automation/install_launchd.py              # 5분마다 실행 등록
  python3 automation/install_launchd.py --minutes 10
  python3 automation/install_launchd.py --uninstall
  python3 automation/install_launchd.py --print      # 등록하지 않고 plist 만 출력

로그: automation/.state/sync.log (주소·토큰은 기록되지 않음). 토큰은 plist 에 넣지 않고 confluence.config.json 에서 읽는다.
"""
import argparse
import plistlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LABEL = "com.gantt-master.confluence-sync"
PLIST = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=int, default=5)
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--print", action="store_true", dest="show")
    a = ap.parse_args()
    if a.uninstall:
        subprocess.run(["launchctl", "unload", str(PLIST)], check=False)
        PLIST.unlink(missing_ok=True)
        print("해제했습니다")
        return
    log = ROOT / "automation" / ".state" / "sync.log"
    log.parent.mkdir(exist_ok=True)
    d = {"Label": LABEL, "ProgramArguments": [sys.executable, str(ROOT / "automation" / "sync.py")],
         "StartInterval": max(1, a.minutes) * 60, "RunAtLoad": True, "WorkingDirectory": str(ROOT),
         "StandardOutPath": str(log), "StandardErrorPath": str(log)}
    if a.show:
        print(plistlib.dumps(d).decode())
        return
    PLIST.parent.mkdir(parents=True, exist_ok=True)
    PLIST.write_bytes(plistlib.dumps(d))
    subprocess.run(["launchctl", "unload", str(PLIST)], check=False, stderr=subprocess.DEVNULL)
    subprocess.run(["launchctl", "load", str(PLIST)], check=True)
    print(f"등록했습니다: {a.minutes}분마다 실행 (로그: {log})")


if __name__ == "__main__":
    main()
