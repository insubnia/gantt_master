#!/usr/bin/env python3
"""sync.py 주기 실행을 OS 스케줄러에 등록/해제한다. (macOS: launchd LaunchAgent, Windows: 작업 스케줄러, Linux: crontab)
macOS·Windows 는 사용자 로그인 중에만, Linux(cron)는 로그인 없이도 켜져 있는 동안 실행된다. 토큰은 등록 내용에 넣지 않고 confluence.config.json 에서 읽는다.

  python3 confluence/install_schedule.py              # 5분마다 실행 등록
  python3 confluence/install_schedule.py --minutes 10
  python3 confluence/install_schedule.py --uninstall
  python3 confluence/install_schedule.py --print      # 등록하지 않고 내용만 출력
  python3 confluence/install_schedule.py --console    # Windows: pythonw 를 쓰지 않고 cmd 로 등록

로그: confluence/.state/sync.log (주소·토큰은 기록되지 않음).
Windows 는 python 이 PATH 에 없어도 지금 쓰는 python 의 전체 경로로 등록한다.
"""
import argparse
import plistlib
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SYNC = ROOT / "confluence" / "sync.py"
LOG = ROOT / "confluence" / ".state" / "sync.log"
LABEL = "com.gantt-master.confluence-sync"
PLIST = Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"
WIN_TASK = "GanttMasterConfluenceSync"
CRON_TAG = "# gantt-master-confluence-sync"


def mac(a):
    if a.uninstall:
        subprocess.run(["launchctl", "unload", str(PLIST)], check=False)
        PLIST.unlink(missing_ok=True)
        print("해제했습니다")
        return
    d = {"Label": LABEL, "ProgramArguments": [sys.executable, str(SYNC)],
         "StartInterval": max(1, a.minutes) * 60, "RunAtLoad": True, "WorkingDirectory": str(ROOT),
         "StandardOutPath": str(LOG), "StandardErrorPath": str(LOG)}
    if a.show:
        print(plistlib.dumps(d).decode())
        return
    LOG.parent.mkdir(exist_ok=True)
    PLIST.parent.mkdir(parents=True, exist_ok=True)
    PLIST.write_bytes(plistlib.dumps(d))
    subprocess.run(["launchctl", "unload", str(PLIST)], check=False, stderr=subprocess.DEVNULL)
    subprocess.run(["launchctl", "load", str(PLIST)], check=True)
    print(f"등록했습니다: {a.minutes}분마다 실행 (로그: {LOG})")


def win(a):
    if a.uninstall:
        r = subprocess.run(["schtasks", "/Delete", "/TN", WIN_TASK, "/F"], check=False)
        print("해제했습니다" if r.returncode == 0 else "등록된 작업이 없거나 해제하지 못했습니다")
        return
    # pythonw.exe 는 콘솔 창을 만들지 않는다(출력은 sync.py 가 로그 파일로 돌린다). 없으면 cmd 를 거친다(창이 잠깐 보임)
    pyw = Path(sys.executable).with_name("pythonw.exe")
    if pyw.is_file() and not a.console:
        tr = f'"{pyw}" "{SYNC}"'
    else:
        tr = f'cmd /c "cd /d "{ROOT}" && "{sys.executable}" "{SYNC}" >> "{LOG}" 2>&1"'
    cmd = ["schtasks", "/Create", "/TN", WIN_TASK, "/TR", tr, "/SC", "MINUTE", "/MO", str(max(1, a.minutes)), "/F"]
    if a.show:
        print(" ".join(f'"{c}"' if " " in c else c for c in cmd))
        return
    LOG.parent.mkdir(exist_ok=True)
    subprocess.run(cmd, check=True)
    subprocess.run(["schtasks", "/Run", "/TN", WIN_TASK], check=False, stdout=subprocess.DEVNULL)
    print(f"등록했습니다: {a.minutes}분마다 실행 (로그: {LOG})")
    print("확인/해제: 작업 스케줄러 또는 --uninstall" + ("" if pyw.is_file() and not a.console else " (pythonw.exe 를 못 찾아 콘솔 창이 잠깐 보일 수 있습니다)"))


def linux(a):
    r = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    old = r.stdout.splitlines() if r.returncode == 0 else []  # 등록된 crontab 이 없으면 비어 있다
    keep = [ln for ln in old if CRON_TAG not in ln]
    if a.uninstall:
        _crontab(keep)
        print("해제했습니다")
        return
    m = max(1, a.minutes)
    when = f"*/{m} * * * *" if m < 60 else f"0 */{max(1, m // 60)} * * *"
    line = (f"{when} cd {shlex.quote(str(ROOT))} && {shlex.quote(sys.executable)} {shlex.quote(str(SYNC))} "
            f">> {shlex.quote(str(LOG))} 2>&1 {CRON_TAG}")
    if a.show:
        print(line)
        return
    LOG.parent.mkdir(exist_ok=True)
    _crontab(keep + [line])
    print(f"등록했습니다: {a.minutes}분마다 실행 (로그: {LOG}) — 확인: crontab -l")


def _crontab(lines):
    text = "\n".join(lines) + ("\n" if lines else "")
    subprocess.run(["crontab", "-"], input=text, text=True, check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=int, default=5)
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--print", action="store_true", dest="show")
    ap.add_argument("--console", action="store_true", help="Windows: pythonw 대신 cmd 로 실행(콘솔 창이 잠깐 보임)")
    a = ap.parse_args()
    if sys.platform == "darwin":
        mac(a)
    elif sys.platform.startswith("win"):
        win(a)
    elif sys.platform.startswith("linux"):
        linux(a)
    else:
        sys.exit("macOS, Windows, Linux 만 지원합니다")


if __name__ == "__main__":
    main()
