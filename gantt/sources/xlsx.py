"""Excel(.xlsx) 소스. 표준 라이브러리(zipfile + xml)만 사용하며 읽기 전용이다.

spec 형식
  schedule.xlsx            첫 번째 시트
  schedule.xlsx#시트이름   이름(또는 1부터 세는 번호)으로 시트 선택
  xlsx:<경로>[#시트]       접두어를 붙인 같은 형식

일반 엑셀 파일을 위한 처리
  - 날짜 칸: 엑셀은 날짜를 숫자(일련번호)로 저장하고 표시 형식만 날짜로 보여 준다. 셀 서식을 보고 날짜인 칸만 YYYY-MM-DD 로 바꾼다.
  - 병합 셀: 병합된 범위의 모든 칸에 왼쪽 위 값을 채운다 (L1~L5 를 병합해서 쓴 표).
  - 헤더 위치: 맨 위에 제목·빈 줄이 있어도, 알려진 열 이름(L1, Name, Start Date …)이 2개 이상 있는 첫 줄을 헤더로 쓴다.
  - 열 이름이 비어 있고 값도 없는 열, 완전히 빈 행은 버린다.
  - 수식 칸은 엑셀이 저장해 둔 계산 결과를 읽는다 (다시 계산하지 않음).

보안 문서 (Microsoft AIP / Purview 민감도 레이블, IRM, 암호)
  - '레이블만 붙은(암호화 없음)' 문서는 평문 xlsx 와 같아 그대로 읽힌다.
  - '암호화' 가 걸린 문서는 zip 이 아니라 암호화된 OLE 컨테이너다. 복호화 키는 Microsoft 계정 인증으로만 받으므로
    파이썬이 직접 풀 수 없다. 대신 Windows 에 설치된 Excel 을 (COM, 읽기 전용, 화면 없이) 열어 사용자 권한으로 읽는다.
    Excel 이 없거나 macOS/Linux 면 안내 오류를 낸다. 쓰기(편집 저장)는 지원하지 않는다.
"""
import datetime as dt
import json
import os
import platform
import re
import subprocess
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from ..table import KNOWN_COLUMNS, Table, norm
from .base import Source, SourceError

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
RNS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PKG = "{http://schemas.openxmlformats.org/package/2006/relationships}"
EPOCH = dt.datetime(1899, 12, 30)
# 엑셀 내장 서식 번호 중 날짜·시간
BUILTIN_DATE = set(range(14, 23)) | set(range(27, 37)) | set(range(45, 48)) | set(range(50, 59))


def col_index(ref):
    """'AB12' -> 27 (0부터)"""
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def is_date_format(code):
    code = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.|_.|\*.', "", code)  # 따옴표 글자·색·조건·이스케이프 제거
    return bool(re.search(r"[ymdhs]", code, re.I))


CFB_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"  # 암호화된 Office 문서(OLE 컨테이너) 시그니처

# PowerShell: Excel 을 숨김·읽기 전용으로 열어 사용 범위를 JSON 으로 내보낸다. 인자: 파일, 시트(빈 값=첫 시트), 출력 JSON
PS_READ = r"""
param($Path,$Sheet,$Out)
$ErrorActionPreference='Stop'
$xl=$null;$wb=$null
try{
  $xl=New-Object -ComObject Excel.Application
  $xl.Visible=$false;$xl.DisplayAlerts=$false;$xl.AskToUpdateLinks=$false;$xl.EnableEvents=$false
  # 비밀번호 칸에 임의 값을 줘서, 암호 문서일 때 대화상자가 떠 멈추는 대신 오류로 끝나게 한다 (AIP/IRM 문서는 무시됨)
  $wb=$xl.Workbooks.Open($Path,0,$true,[Type]::Missing,'gantt-master-no-password')
  $names=@();foreach($w in $wb.Worksheets){$names+=$w.Name}
  $ws=$null
  if($Sheet){foreach($w in $wb.Worksheets){if($w.Name -ieq $Sheet){$ws=$w;break}}
    if(-not $ws -and $Sheet -match '^\d+$' -and [int]$Sheet -ge 1 -and [int]$Sheet -le $names.Count){$ws=$wb.Worksheets.Item([int]$Sheet)}
    if(-not $ws){throw ('SHEET:'+($names -join ', '))}}
  else{$ws=$wb.Worksheets.Item(1)}
  $ur=$ws.UsedRange
  $r0=$ur.Row;$c0=$ur.Column;$nr=$ur.Rows.Count;$nc=$ur.Columns.Count
  $v=$ur.Value2;$cells=New-Object System.Collections.ArrayList
  $anyMerge=$ur.MergeCells -ne $false
  # 열 단위 서식 (섞여 있으면 null -> 칸마다 조회)
  $fmt=@{};for($j=1;$j -le $nc;$j++){$fmt[$j]=$ur.Columns.Item($j).NumberFormat}
  for($i=1;$i -le $nr;$i++){for($j=1;$j -le $nc;$j++){
    if($nr -eq 1 -and $nc -eq 1){$x=$v}else{$x=$v[$i,$j]}
    if($null -eq $x){
      if($anyMerge){$c=$ws.Cells.Item($r0+$i-1,$c0+$j-1)
        if($c.MergeCells){$x=$c.MergeArea.Cells.Item(1,1).Value2;if($null -eq $x){continue}}else{continue}}
      else{continue}}
    $t='s'
    if($x -is [double]){$t='n'}elseif($x -is [bool]){$t='b'}elseif($x -is [int]){$t='n';$x=[double]$x}
    $f=''
    if($t -eq 'n'){$f=$fmt[$j];if($null -eq $f){$f=$ws.Cells.Item($r0+$i-1,$c0+$j-1).NumberFormat}}
    [void]$cells.Add(@{r=$i-1;c=$j-1;t=$t;v=$x;f=$f})}}
  $obj=@{name=$ws.Name;nr=$nr;nc=$nc;cells=@($cells)}
  [IO.File]::WriteAllText($Out,(ConvertTo-Json -InputObject $obj -Depth 4 -Compress),(New-Object Text.UTF8Encoding($false)))
}finally{
  if($wb){try{$wb.Close($false)}catch{}}
  if($xl){try{if($xl.Workbooks.Count -eq 0){$xl.Quit()}}catch{};[void][Runtime.InteropServices.Marshal]::ReleaseComObject($xl)}
}
"""


def read_via_excel(path, sheet=None):
    """암호화(AIP/IRM/암호) 문서를 Windows 의 Excel 로 읽는다 (사용자 권한으로 복호화). read_xlsx 와 같은 반환 형식."""
    if platform.system() != "Windows":
        raise SourceError(
            f"보안(암호화)이 걸린 Excel 파일입니다: {path}\n"
            "파이썬은 Microsoft 인증 없이 복호화할 수 없고, 이 방식(Excel 연동)은 Windows 에서만 됩니다.\n"
            "대안: Excel 에서 열어 [다른 이름으로 저장] → CSV(UTF-8) 로 저장한 파일을 입력하세요.")
    out = tempfile.NamedTemporaryFile(suffix=".json", delete=False)
    out.close()
    script = tempfile.NamedTemporaryFile("w", suffix=".ps1", delete=False, encoding="utf-8-sig")
    script.write(PS_READ)
    script.close()
    try:
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script.name,
                                str(Path(path).resolve()), sheet or "", out.name],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
        except subprocess.TimeoutExpired:
            raise SourceError("Excel 이 180초 안에 응답하지 않았습니다. 로그인(Microsoft 계정) 창이나 비밀번호 창이 떠 있는지 확인하세요.") from None
        except FileNotFoundError:
            raise SourceError("PowerShell 을 찾지 못했습니다.") from None
        err = (r.stderr or "").strip()
        if r.returncode != 0 or not os.path.getsize(out.name):
            if "SHEET:" in err:
                raise SourceError("시트를 찾지 못했습니다 (있는 시트: %s)" % err.split("SHEET:", 1)[1].splitlines()[0].strip())
            if "Excel.Application" in err or "80040154" in err:
                raise SourceError("이 PC 에 Excel 이 설치되어 있지 않아 보안 문서를 읽을 수 없습니다.")
            raise SourceError("Excel 로 파일을 열지 못했습니다. 이 계정에 열람 권한이 있는지, Office 에 로그인되어 있는지 확인하세요.\n" + err[:600])
        with open(out.name, encoding="utf-8") as f:
            data = json.load(f)
    finally:
        for n in (out.name, script.name):
            try:
                os.unlink(n)
            except OSError:
                pass
    grid = {}
    for c in data["cells"]:
        v = c["v"]
        if c["t"] == "n":
            v = number(repr(float(v)), is_date_format(c.get("f") or ""))
        elif c["t"] == "b":
            v = "TRUE" if v else "FALSE"
        else:
            v = str(v)
        grid[(c["r"], c["c"])] = v
    if not grid:
        raise SourceError(f"시트 '{data['name']}' 가 비어 있습니다.")
    nr, nc = max(r for r, _ in grid) + 1, max(c for _, c in grid) + 1
    # UsedRange 가 A1 이 아닌 곳에서 시작해도 위치만 맞추면 되므로 상대 좌표 그대로 쓴다
    return [[grid.get((r, c), "") for c in range(nc)] for r in range(nr)], data["name"]


def read_xlsx(path, sheet=None):
    """시트 하나를 문자열 2차원 목록으로 읽는다. 날짜 칸은 ISO 문자열."""
    try:
        with open(path, "rb") as f:
            if f.read(8) == CFB_MAGIC:
                return read_via_excel(path, sheet)
    except OSError:
        pass
    try:
        z = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError) as e:
        raise SourceError(f"xlsx 파일을 열 수 없습니다: {path} ({e})") from None
    with z:
        names = set(z.namelist())
        if "xl/workbook.xml" not in names:
            raise SourceError(f"xlsx 형식이 아닙니다: {path}")

        def xml(n):
            return ET.fromstring(z.read(n))

        # 시트 목록 -> 파일 경로
        rels = {r.get("Id"): r.get("Target") for r in xml("xl/_rels/workbook.xml.rels").iter(PKG + "Relationship")}
        sheets = []
        for s in xml("xl/workbook.xml").iter(NS + "sheet"):
            t = rels.get(s.get(RNS + "id"), "")
            t = t.lstrip("/") if t.startswith("/") else "xl/" + t
            sheets.append((s.get("name"), t))
        if not sheets:
            raise SourceError("시트가 없습니다.")
        if sheet is None:
            name, target = sheets[0]
        else:
            hit = [s for s in sheets if s[0] == sheet] or [s for s in sheets if s[0].lower() == sheet.lower()]
            if not hit and sheet.isdigit() and 1 <= int(sheet) <= len(sheets):
                hit = [sheets[int(sheet) - 1]]
            if not hit:
                raise SourceError(f"시트를 찾지 못했습니다: {sheet} (있는 시트: {', '.join(s[0] for s in sheets)})")
            name, target = hit[0]

        # 문자열 표 (서식 있는 글자는 조각을 이어 붙이고, 발음 표기(rPh)는 제외)
        strings = []
        if "xl/sharedStrings.xml" in names:
            for si in xml("xl/sharedStrings.xml").iter(NS + "si"):
                strings.append("".join(t.text or "" for t in si.iter(NS + "t") if not _in_phonetic(si, t)))

        # 셀 서식 -> 날짜 여부
        date_xf = set()
        if "xl/styles.xml" in names:
            st = xml("xl/styles.xml")
            custom = {int(n.get("numFmtId")): n.get("formatCode", "") for n in st.iter(NS + "numFmt")}
            xfs = st.find(NS + "cellXfs")
            for i, xf in enumerate(xfs if xfs is not None else []):
                fid = int(xf.get("numFmtId", "0"))
                if fid in BUILTIN_DATE or (fid in custom and is_date_format(custom[fid])):
                    date_xf.add(i)

        root = xml(target)
        grid = {}
        for c in root.iter(NS + "c"):
            ref = c.get("r")
            if not ref:
                continue
            t = c.get("t")
            v = c.find(NS + "v")
            if t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter(NS + "t"))
            elif v is None or v.text is None:
                continue
            elif t == "s":
                val = strings[int(v.text)]
            elif t == "b":
                val = "TRUE" if v.text == "1" else "FALSE"
            elif t in ("str", "e"):
                val = v.text
            else:  # 숫자
                val = number(v.text, int(c.get("s", "0")) in date_xf)
            row = int(re.search(r"\d+", ref).group(0)) - 1
            grid[(row, col_index(ref))] = val

        # 병합 셀: 왼쪽 위 값을 범위 전체에 채운다
        for m in root.iter(NS + "mergeCell"):
            a, _, b = m.get("ref").partition(":")
            if not b:
                continue
            r1, c1 = int(re.search(r"\d+", a).group(0)) - 1, col_index(a)
            r2, c2 = int(re.search(r"\d+", b).group(0)) - 1, col_index(b)
            if (r1, c1) in grid:
                for r in range(r1, r2 + 1):
                    for cc in range(c1, c2 + 1):
                        grid.setdefault((r, cc), grid[(r1, c1)])

    if not grid:
        raise SourceError(f"시트 '{name}' 가 비어 있습니다.")
    nr = max(r for r, _ in grid) + 1
    nc = max(c for _, c in grid) + 1
    return [[grid.get((r, c), "") for c in range(nc)] for r in range(nr)], name


def _in_phonetic(si, t):
    """t 가 <rPh>(후리가나) 안에 있으면 True"""
    for ph in si.iter(NS + "rPh"):
        if any(x is t for x in ph.iter(NS + "t")):
            return True
    return False


def number(text, is_date):
    f = float(text)
    if is_date:
        d = EPOCH + dt.timedelta(days=f)
        return d.strftime("%Y-%m-%d") if abs(f - round(f)) < 1e-9 else d.strftime("%Y-%m-%d %H:%M")
    if f == int(f) and abs(f) < 1e15:
        return str(int(f))
    return repr(f) if len(text) > 15 else text


def find_header(rows):
    """알려진 열 이름이 2개 이상 들어 있는 첫 줄의 번호. 없으면 0."""
    known = {norm(c) for c in KNOWN_COLUMNS}
    for i, r in enumerate(rows[:30]):
        if sum(1 for c in r if norm(c) in known) >= 2:
            return i
    return 0


class XlsxSource(Source):
    name = "xlsx"
    prefix = "xlsx"
    help = "엑셀 파일 경로 (.xlsx, 선택: #시트이름). 첫 줄(또는 L1·Name·Start Date 등이 있는 줄)이 열 이름"
    EXTS = (".xlsx", ".xlsm")

    @classmethod
    def accepts(cls, spec):
        return super().accepts(spec) or spec.split("#", 1)[0].lower().endswith(cls.EXTS)

    def fetch(self):
        spec = self.strip_prefix(self.spec)
        path, _, sheet = spec.partition("#")
        p = Path(path).expanduser()
        if not p.is_file():
            raise SourceError(f"파일이 없습니다: {p}")
        rows, name = read_xlsx(p, sheet or None)
        h = find_header(rows)
        rows = rows[h:]
        # 열 이름도 값도 없는 열 제거
        keep = [j for j in range(len(rows[0])) if (rows[0][j] or "").strip() or any((r[j] or "").strip() for r in rows[1:])]
        rows = [[r[j] for j in keep] for r in rows]
        t = Table.from_rows(rows, origin=f"{p.name} [{name}]")
        if h:
            t.notes.append(f"{h + 1}번째 줄을 열 이름으로 사용했습니다 (위 {h}줄 무시)")
        return t
