"""Google Spreadsheet 소스. 공유 설정이 '링크가 있는 모든 사용자(뷰어)' 이상인 시트의 한 탭을 CSV 로 읽는다.

spec 형식
  gsheet:<spreadsheet-id>[#<gid>]
  gsheet:<docs.google.com/spreadsheets URL>
  https://docs.google.com/spreadsheets/d/<id>/edit?usp=sharing#gid=<gid>
탭을 지정하지 않으면 첫 번째 탭. 다른 탭은 주소의 gid(…#gid=123 의 숫자)로 고른다.

동작
  - 인증 없이 export?format=csv 를 읽는다 (토큰·라이브러리 불필요). 값은 시트에 보이는 그대로(표시 형식) 내려온다.
  - 시트가 비공개면 Google 이 로그인 페이지/401 을 돌려주므로 공유 설정을 안내하는 오류를 낸다.
  - 열 이름·의미는 CSV/Notion 소스와 같다 (L1~L5, Name, Start Date, Finish Date(예전 이름 End Date 도 인식), Shape, ...). 첫 줄이 열 이름이다.
참고
  - 결과 HTML 의 DB URL 칸은 CSV 내보내기가 CORS 로 막혀 있어 다른 경로(시각화 API gviz 를 <script> 로 불러오기)로 읽는다. 이 소스는 빌드할 때 쓴다.
  - 읽기 전용이다. 시트 수정(양방향)은 Sheets API 인증이 필요해 지원하지 않는다.
"""
import csv
import io
import re
import urllib.error
import urllib.request

from ..table import Table
from .base import Source, SourceError

URL_RE = re.compile(r"docs\.google\.com/spreadsheets/d/([A-Za-z0-9_-]+)")


class GoogleSheetSource(Source):
    name = "gsheet"
    prefix = "gsheet"
    help = "gsheet:<spreadsheet-id|URL>[#gid]  (링크 공개 시트, 인증 불필요, 읽기 전용)"

    @classmethod
    def accepts(cls, spec):
        return super().accepts(spec) or bool(URL_RE.search(spec))

    @staticmethod
    def parse(spec):
        """spec -> (spreadsheet id, gid 또는 None)"""
        rest = spec.split(":", 1)[1] if spec.lower().startswith("gsheet:") else spec
        m = URL_RE.search(rest)
        sid = m.group(1) if m else re.split(r"[#?/]", rest.strip(), maxsplit=1)[0]
        g = re.search(r"[#?&]gid=(\d+)", rest) or re.search(r"#(\d+)$", rest)
        if not re.fullmatch(r"[A-Za-z0-9_-]{20,}", sid or ""):
            raise SourceError(f"스프레드시트 ID 를 찾지 못했습니다: {spec}")
        return sid, (g.group(1) if g else None)

    def fetch(self):
        sid, gid = self.parse(self.spec)
        url = f"https://docs.google.com/spreadsheets/d/{sid}/export?format=csv" + (f"&gid={gid}" if gid else "")
        req = urllib.request.Request(url, headers={"User-Agent": "gantt-master"})
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                ctype = res.headers.get("Content-Type", "")
                body = res.read()
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise SourceError("시트를 읽을 수 없습니다(권한 없음). 공유 → 일반 액세스를 '링크가 있는 모든 사용자(뷰어)'로 바꾸세요.") from None
            if e.code == 400:
                raise SourceError("요청이 거부되었습니다(400). 탭 번호(gid)가 시트에 없을 수 있습니다: 주소의 #gid= 숫자를 확인하거나 생략하세요(첫 탭).") from None
            if e.code == 404:
                raise SourceError("시트를 찾을 수 없습니다. 스프레드시트 ID(또는 gid)를 확인하세요.") from None
            raise SourceError(f"Google Sheets 응답 오류 {e.code}") from None
        except urllib.error.URLError as e:
            raise SourceError(f"Google Sheets 에 연결하지 못했습니다: {e.reason}") from None
        if "csv" not in ctype.lower():  # 로그인 페이지(HTML)가 돌아오면 비공개 시트
            raise SourceError("CSV 가 아닌 응답이 왔습니다. 시트가 비공개일 수 있습니다: "
                              "공유 → 일반 액세스를 '링크가 있는 모든 사용자(뷰어)'로 바꾸세요.")
        text = body.decode("utf-8-sig")
        rows = list(csv.reader(io.StringIO(text)))
        return Table.from_rows(rows, origin=f"google sheet {sid}" + (f" (gid={gid})" if gid else ""))
