#!/usr/bin/env python3
"""out/ 폴더를 https 로 서빙한다 (Windows · macOS · Linux 공통, 파이썬 표준 라이브러리만 사용).

  python serve_https.py [--port 6060] [--dir out] [--host <IP 또는 이름>]

왜 https 인가
  브라우저는 https / localhost 에서만 파일 편집(File System Access)을 허용한다. 팀원이 내 PC 의 IP 로 접속해도 편집하려면
  https 이고, 그 인증서를 팀원 PC 가 신뢰해야 한다. 이 스크립트는 mkcert 로 'IP 용 인증서'를 만들어 서빙하고,
  팀원이 내려받아 설치할 루트 인증서(rootCA.crt)도 같은 주소로 제공한다.

처음 실행하면
  1. mkcert 가 없으면 OS 별 설치 방법을 안내하고 멈춘다 (Windows: winget / choco / scoop, macOS: brew).
  2. 있으면 `mkcert -install`(내 PC 에 루트 CA 등록) 후 이 PC 의 IP 로 certs/cert.pem, certs/key.pem 을 만든다.
     IP 가 바뀌면 자동으로 다시 만든다.
  3. https://<내 IP>:<포트>/ 로 서빙한다. 팀원은 https://<내 IP>:<포트>/rootCA.crt 을 내려받아 한 번만 설치한다.

주의
  - 서빙하는 것은 out/ 의 파일뿐이다. 개인 키(rootCA-key.pem, certs/key.pem)는 서빙하지 않으며 외부에 주면 안 된다.
  - 방화벽에서 이 포트의 수신을 허용해야 다른 PC 에서 접속된다 (Windows 는 처음 실행 시 허용 창이 뜬다).
  - IP 가 바뀌지 않도록 공유기에서 이 PC 의 IP 를 고정하길 권한다.
"""
import argparse
import http.server
import json
import os
import platform
import shutil
import socket
import ssl
import subprocess
import sys
from functools import partial

from gantt.config import config_path, google_client_id, load_config, public_config

ROOT = os.path.dirname(os.path.abspath(__file__))
CERT_DIR = os.path.join(ROOT, "certs")
CERT, KEY, STAMP = (os.path.join(CERT_DIR, n) for n in ("cert.pem", "key.pem", "hosts.txt"))

INSTALL = {
    "Windows": "  winget install FiloSottile.mkcert      (또는: choco install mkcert / scoop install mkcert)",
    "Darwin": "  brew install mkcert",
    "Linux": "  https://github.com/FiloSottile/mkcert#installation 참고 (예: sudo apt install mkcert, 또는 릴리스 바이너리)",
}


def local_ip():
    """다른 PC 가 접속할 이 PC 의 IP (외부로 나가는 경로의 주소)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def find_mkcert():
    exe = shutil.which("mkcert")
    if exe:
        return exe
    if platform.system() == "Windows":  # winget/scoop 설치 직후엔 PATH 가 갱신되기 전일 수 있다
        for p in (os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WinGet\Links\mkcert.exe"),
                  os.path.expandvars(r"%USERPROFILE%\scoop\shims\mkcert.exe"),
                  os.path.expandvars(r"%ProgramData%\chocolatey\bin\mkcert.exe")):
            if os.path.exists(p):
                return p
    return None


def run(*cmd):
    # mkcert 는 Java(keytool)·Firefox(NSS) 저장소도 건드리려 하는데, JDK 가 깨져 있으면 keytool 오류로 실패한다.
    # 브라우저(Chrome/Edge/Safari)에는 시스템 저장소만 필요하므로 system 만 쓴다 (Firefox 는 rootCA.pem 을 직접 가져온다).
    env = dict(os.environ, TRUST_STORES=os.environ.get("TRUST_STORES", "system"))
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)


def ensure_cert(hosts):
    mk = find_mkcert()
    if not mk:
        sys.exit("mkcert 가 설치되어 있지 않습니다. 먼저 설치하세요 (%s):\n%s\n설치 후 이 스크립트를 다시 실행하세요."
                 % (platform.system(), INSTALL.get(platform.system(), INSTALL["Linux"])))
    want = " ".join(sorted(hosts))
    if os.path.exists(CERT) and os.path.exists(KEY) and os.path.exists(STAMP) and open(STAMP).read() == want:
        return mk
    print("인증서를 만듭니다 (대상: %s)" % ", ".join(sorted(hosts)))
    r = run(mk, "-install")  # 내 PC 신뢰 저장소에 루트 CA 등록 (Windows 는 확인 창이 뜰 수 있음)
    print((r.stdout + r.stderr).strip())
    os.makedirs(CERT_DIR, exist_ok=True)
    r = run(mk, "-cert-file", CERT, "-key-file", KEY, *sorted(hosts))
    if r.returncode != 0:
        sys.exit("인증서 생성 실패:\n" + r.stderr)
    open(STAMP, "w").write(want)
    return mk


def root_ca(mk):
    r = run(mk, "-CAROOT")
    p = os.path.join(r.stdout.strip(), "rootCA.pem")
    return p if r.returncode == 0 and os.path.exists(p) else None


def installer_bat(pem):
    """Windows 용 설치 스크립트: 공개 루트 인증서를 파일에 풀어 현재 사용자의 '신뢰할 수 있는 루트 인증 기관'에 등록한다.
    관리자 권한은 필요 없고, Windows 가 '이 인증서를 설치할까요?' 확인 창을 한 번 띄운다 (예 를 누른다)."""
    L = ["@echo off", "chcp 65001 >nul", 'set "F=%TEMP%\\gantt_master_rootCA.crt"', 'if exist "%F%" del "%F%"']
    L += ['>>"%%F%%" echo %s' % ln for ln in pem.strip().splitlines()]  # 리다이렉트를 앞에 둔다 (줄 끝 숫자가 핸들 번호로 해석되는 것 방지)
    L += ["echo.", "echo Gantt Master 서버 인증서를 설치합니다. 곧 나오는 보안 경고 창에서 [예] 를 누르세요.",
          'certutil -user -addstore -f Root "%F%"', "if errorlevel 1 (", "  echo.", "  echo [실패] 설치하지 못했습니다. 위 메시지를 관리자에게 알려 주세요.", ") else (",
          "  echo.", "  echo [완료] 설치했습니다. 열려 있는 브라우저를 모두 닫았다가 다시 여세요.", ")",
          'del "%F%" >nul 2>&1', "echo.", "pause"]
    return "\r\n".join(L) + "\r\n"


class Handler(http.server.SimpleHTTPRequestHandler):
    ca_path = None

    def do_GET(self):
        name = self.path.split("?")[0]
        if name == "/gantt.config.public.json":  # 화면이 구글 로그인에 쓸 client_id 만 알려 준다 (설정 파일의 client_secret 등 나머지는 절대 내보내지 않는다)
            data = json.dumps(public_config(), ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if name in ("/rootCA.crt", "/rootCA.pem") and self.ca_path:  # 공개 인증서만 제공 (개인 키 아님)
            # .crt 로 받으면 Windows 에서 더블클릭만으로 '인증서 설치' 창이 열린다 (내용은 .pem 과 같은 PEM 텍스트)
            data = open(self.ca_path, "rb").read()
            self.send_response(200)
            self.send_header("Content-Type", "application/x-x509-ca-cert")
            self.send_header("Content-Disposition", 'attachment; filename="%s"' % name[1:])
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if name == "/install-rootCA.bat" and self.ca_path:  # Windows: 더블클릭 한 번으로 설치 (certutil 자동 실행)
            data = installer_bat(open(self.ca_path, encoding="ascii").read()).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Disposition", 'attachment; filename="install-rootCA.bat"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        super().do_GET()

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")  # 새로 빌드한 파일이 바로 보이도록
        super().end_headers()


class QuietServer(http.server.ThreadingHTTPServer):
    """브라우저가 연결을 먼저 끊는 경우(ConnectionResetError, 인증서 미신뢰로 인한 TLS 거부 등)는 흔한 정상 상황이라
    트레이스백 대신 한 줄만 남긴다. 그 밖의 예외는 기본 동작대로 전부 출력한다."""
    daemon_threads = True
    _warned = set()

    def handle_error(self, request, client_address):
        e = sys.exc_info()[1]
        if isinstance(e, (ConnectionError, ssl.SSLError, TimeoutError)):
            ip = client_address[0]
            if isinstance(e, ssl.SSLError) and ip not in self._warned:  # 같은 PC 는 한 번만 안내
                self._warned.add(ip)
                print("[안내] %s 와 TLS 연결을 맺지 못했습니다(%s). 그 PC 가 rootCA.pem 을 아직 설치하지 않았을 수 있습니다." % (ip, e.reason or type(e).__name__))
            return
        super().handle_error(request, client_address)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--port", type=int, default=6060)
    ap.add_argument("--dir", default=os.path.join(ROOT, "out"), help="서빙할 폴더 (기본 out/)")
    ap.add_argument("--host", action="append", default=[], help="인증서에 추가할 IP/이름 (여러 번 지정 가능)")
    a = ap.parse_args()
    if not os.path.isdir(a.dir):
        sys.exit("폴더가 없습니다: %s (먼저 python make_gantt.py 로 빌드하세요)" % a.dir)

    if 6665 <= a.port <= 6669 or a.port == 6697:  # Chrome/Edge 가 IRC 용으로 막아 둔 포트 (ERR_UNSAFE_PORT)
        print("경고: %d 번 포트는 Chrome/Edge 가 보안상 차단합니다(ERR_UNSAFE_PORT). 접속이 안 되면 --port 로 다른 번호를 쓰세요.\n" % a.port)
    ip = local_ip()
    mk = ensure_cert({ip, "localhost", "127.0.0.1", *a.host})
    Handler.ca_path = root_ca(mk)

    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(CERT, KEY)
    srv = QuietServer(("0.0.0.0", a.port), partial(Handler, directory=a.dir))
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)

    base = "https://%s:%d" % (ip, a.port)
    print("\n서빙 중: %s  (폴더: %s)" % (a.dir, os.path.relpath(a.dir)))
    print("  열기       : %s/gantt_master_pro.html" % base)
    if Handler.ca_path:
        print("  팀원 설치용: %s/rootCA.crt  (내려받아 '신뢰할 수 있는 루트 인증 기관'에 한 번 설치)" % base)
        print("    Windows 간편 설치: %s/install-rootCA.bat 을 내려받아 더블클릭 → [예]  (관리자 권한 불필요)" % base)
        print("    Windows 수동   : rootCA.crt 더블클릭 → 인증서 설치 → 로컬 컴퓨터 → '신뢰할 수 있는 루트 인증 기관' (관리자 권한)")
        print("    macOS  : 키체인 접근에 추가 → 인증서 열기 → 신뢰 → '항상 신뢰'")
        print("    설치 후 브라우저를 완전히 다시 시작하세요. Firefox 는 설정에서 별도로 가져와야 합니다.")
    cid = google_client_id()
    if cid:
        print("  구글 시트 편집: %s 의 client_id 를 화면에 알려 줍니다." % config_path().name)
        print("    Cloud 콘솔 → 해당 클라이언트(웹 애플리케이션) → '승인된 JavaScript 원본'에 https://localhost:%d 을 등록하고," % a.port)
        print("    https://localhost:%d/gantt_master_pro.html 로 여세요 (구글은 IP 주소를 원본으로 받지 않습니다)." % a.port)
    else:
        print("  구글 시트 편집: 설정 파일(gantt.config.json)에 google.client_id 가 없습니다 (gantt.config.example.json 참고).")
    print("종료: Ctrl+C\n")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("종료합니다")


if __name__ == "__main__":
    main()
