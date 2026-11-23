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
"""
import datetime as dt
import re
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


def read_xlsx(path, sheet=None):
    """시트 하나를 문자열 2차원 목록으로 읽는다. 날짜 칸은 ISO 문자열."""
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
