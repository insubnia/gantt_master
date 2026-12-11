#!/usr/bin/env python3
"""sync.py 주기 실행을 OS 스케줄러에 등록/해제한다. (macOS: launchd LaunchAgent, Windows: 작업 스케줄러, Linux: crontab)
macOS·Windows 는 사용자 로그인 중에만, Linux(cron)는 로그인 없이도 켜져 있는 동안 실행된다. 토큰은 등록 내용에 넣지 않고 confluence.config.json 에서 읽는다.

  python3 confluence/install_schedule.py              # 5분마다 실행 등록
  python3 confluence/install_schedule.py --minutes 10
  python3 confluence/install_schedule.py --uninstall
  python3 confluence/install_schedule.py --print      # 등록하지 않고 내용만 출력

로그: confluence/.state/sync.log (주소·토큰은 기록되지 않음).
Windows 는 python 이 PATH 에 없어도 지금 쓰는 python 의 전체 경로로, 콘솔 창 없이(포커스를 뺏지 않게) wscript 로 실행한다.
"""
import argparse
import plistlib
import shlex
import subprocess
import sys
import time
from pathlib import Path
from xml.sax.saxutils import escape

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
        (LOG.parent / "run_sync.vbs").unlink(missing_ok=True)
        print("해제했습니다" if r.returncode == 0 else "등록된 작업이 없거나 해제하지 못했습니다")
        return
    # 콘솔 창이 뜨면 포커스를 뺏으므로, 창 없이(스타일 0) 실행하는 VBScript 를 wscript 로 돌린다. 출력은 로그 파일로 보낸다
    vbs = LOG.parent / "run_sync.vbs"
    inner = f'cmd /c ""{sys.executable}" "{SYNC}" >> "{LOG}" 2>&1"'
    vbs_text = ('Set sh = CreateObject("WScript.Shell")\r\n'
                f'sh.CurrentDirectory = "{str(ROOT).replace(chr(34), chr(34) * 2)}"\r\n'
                f'sh.Run "{inner.replace(chr(34), chr(34) * 2)}", 0, False\r\n')
    cmd_, args = "wscript.exe", f'//B //Nologo "{vbs}"'
    m = max(1, a.minutes)
    iv = "PT" + (f"{m // 60}H" if m >= 60 else "") + (f"{m % 60}M" if m % 60 else "")
    # schtasks 옵션만으로는 '배터리일 때 시작 안 함' 같은 기본값을 끌 수 없어 작업 XML 로 등록한다
    xml = f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <Triggers><TimeTrigger><StartBoundary>{time.strftime("%Y-%m-%dT%H:%M:%S")}</StartBoundary><Enabled>true</Enabled>
    <Repetition><Interval>{iv}</Interval><StopAtDurationEnd>false</StopAtDurationEnd></Repetition></TimeTrigger></Triggers>
  <Principals><Principal id="Author"><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries><StartWhenAvailable>true</StartWhenAvailable><AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled><ExecutionTimeLimit>PT10M</ExecutionTimeLimit></Settings>
  <Actions Context="Author"><Exec><Command>{escape(cmd_)}</Command><Arguments>{escape(args)}</Arguments><WorkingDirectory>{escape(str(ROOT))}</WorkingDirectory></Exec></Actions>
</Task>
"""
    if a.show:
        print(f"[{vbs}]\n{vbs_text}\n{xml}")
        return
    LOG.parent.mkdir(exist_ok=True)
    vbs.write_text(vbs_text, encoding="utf-16")
    f = LOG.parent / "task.xml"
    f.write_text(xml, encoding="utf-16")
    try:
        subprocess.run(["schtasks", "/Create", "/TN", WIN_TASK, "/XML", str(f), "/F"], check=True)
    finally:
        f.unlink(missing_ok=True)
    subprocess.run(["schtasks", "/Run", "/TN", WIN_TASK], check=False, stdout=subprocess.DEVNULL)
    print(f"등록했습니다: {a.minutes}분마다 실행 (로그: {LOG})")
    print("창 없이 실행됩니다. 확인/해제: 작업 스케줄러 또는 --uninstall")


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
