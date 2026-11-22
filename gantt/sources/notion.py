"""Notion 소스. 페이지 안의 표(table 블록) 또는 데이터베이스를 읽는다.

spec 형식
  notion:<id>            페이지 ID 또는 데이터베이스 ID (32자리 hex, 하이픈 유무 무관)
  notion:<notion.so URL> URL 끝의 ID를 사용
ID가 데이터베이스면 query로 모든 행을 읽고, 페이지면 첫 번째 table 블록을 읽는다.
페이지에 table 블록이 없고 child_database 블록이 있으면 그 데이터베이스를 읽는다.

데이터베이스 행 순서: number 타입의 '순서'(또는 Order/Seq/No) 속성이 있으면 그 값으로 정렬, 없으면 생성 시각순.
  (DB query 응답은 순서를 보장하지 않는다)
데이터베이스 열 순서: 첫 번째 표(table) 뷰의 열 순서를 따른다 (뷰 API, 읽을 수 없으면 조회 응답 순서).
데이터베이스 속성 -> 문자열 변환 (열 이름은 속성 이름 그대로)
  title/rich_text 텍스트, date 시작일(종료일이 있으면 "시작 ~ 종료"), select/status 이름,
  multi_select 쉼표 연결, number 숫자, checkbox "x"/"", people 이름, relation ID, formula/rollup 값
  relation 은 상대 행의 페이지 ID(쉼표 구분). 각 행의 페이지 ID 는 'ID' 열로 함께 내려준다(ID 속성이 없을 때).
"""
import json
import re
import urllib.error
import urllib.request

from ..table import Table
from .base import Source, SourceError

ORDER_COLUMNS = ("순서", "order", "seq", "sequence", "no", "no.", "#")  # DB 행 정렬에 쓰는 number 속성 이름
API = "https://api.notion.com/v1"
VERSION = "2022-06-28"
VIEWS_VERSION = "2025-09-03"  # 뷰(Views) API 는 이 버전 이후에만 있다. 열 순서를 읽을 때만 사용


class NotionSource(Source):
    name = "notion"
    prefix = "notion"
    help = "notion:<페이지 또는 DB ID|URL>  (토큰: --token 또는 $NOTION_TOKEN)"

    @classmethod
    def accepts(cls, spec):
        return super().accepts(spec) or any(h in spec for h in ("notion.so/", "notion.site/", "notion.com/"))

    # --- HTTP ---------------------------------------------------------------
    def _req(self, method, path, body=None, version=VERSION):
        token = self.opts.get("token")
        if not token:
            raise SourceError("Notion 토큰이 없습니다. --token 또는 환경변수 NOTION_TOKEN을 지정하세요.")
        req = urllib.request.Request(
            API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
            headers={"Authorization": f"Bearer {token}", "Notion-Version": version,
                     "Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req) as res:
                return json.load(res)
        except urllib.error.HTTPError as e:
            try:
                msg = json.load(e)["message"]
            except Exception:
                msg = e.reason
            if e.code == 404:
                msg += " (페이지/DB가 통합에 연결되어 있는지 확인: 페이지 ··· → 연결)"
            raise SourceError(f"Notion API {e.code}: {msg}") from None

    def _paged(self, method, path, body=None):
        cursor, out = None, []
        while True:
            if method == "GET":
                data = self._req("GET", path + ("&" if "?" in path else "?") + "page_size=100"
                                 + (f"&start_cursor={cursor}" if cursor else ""))
            else:
                data = self._req("POST", path, {**(body or {}), "page_size": 100,
                                                **({"start_cursor": cursor} if cursor else {})})
            out += data["results"]
            if not data.get("has_more"):
                return out
            cursor = data["next_cursor"]

    # --- 진입 ---------------------------------------------------------------
    @staticmethod
    def parse_id(spec):
        """URL 또는 ID 에서 페이지/DB ID. URL 의 ?v=<뷰 ID> 같은 쿼리는 무시하고 경로의 마지막 ID 를 쓴다."""
        path = spec.split("?", 1)[0].split("#", 1)[0].lower()
        m = re.findall(r"[0-9a-f]{32}|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", path)
        if not m:
            raise SourceError(f"Notion ID를 찾지 못했습니다: {spec}")
        return m[-1].replace("-", "")

    def fetch(self):
        nid = self.parse_id(self.strip_prefix(self.spec))
        # 1) 데이터베이스인지 먼저 확인 (페이지 ID면 400 "is a page", 미공유/없음이면 404)
        try:
            db = self._req("GET", f"/databases/{nid}")
            return self._fetch_database(db)
        except SourceError as e:
            if not str(e).startswith(("Notion API 400", "Notion API 404")):
                raise
        # 2) 페이지: table 블록 → 없으면 child_database
        blocks = self._paged("GET", f"/blocks/{nid}/children")
        for b in blocks:
            if b["type"] == "table":
                return self._fetch_table_block(b["id"], nid)
        for b in blocks:
            if b["type"] == "child_database":
                return self._fetch_database(self._req("GET", f"/databases/{b['id']}"))
        raise SourceError("페이지에서 표(table) 블록이나 데이터베이스를 찾지 못했습니다. "
                          "페이지 ID와 통합 연결 권한을 확인하세요.")

    # --- 표 블록 --------------------------------------------------------------
    def _fetch_table_block(self, block_id, page_id):
        rows = [["".join(t.get("plain_text", "") for t in cell) for cell in r["table_row"]["cells"]]
                for r in self._paged("GET", f"/blocks/{block_id}/children")]
        return Table.from_rows(rows, origin=f"notion page {page_id} (table)")

    # --- 데이터베이스 ----------------------------------------------------------
    def _fetch_database(self, db):
        title = "".join(t["plain_text"] for t in db.get("title", []))
        header = self._view_order(db["id"], list(db["properties"].keys()))
        pages = self._paged("POST", f"/databases/{db['id']}/query")
        # DB query 는 순서를 보장하지 않으므로 정렬 열(순서/Order/Seq/No, number)로 정렬하고, 없으면 생성 시각순
        okey = next((h for h in header if db["properties"][h]["type"] == "number"
                     and h.strip().lower() in ORDER_COLUMNS), None)
        if okey:
            pages.sort(key=lambda p: (p["properties"][okey].get("number") is None, p["properties"][okey].get("number") or 0))
            how = f"'{okey}' 열 기준 정렬"
        else:
            pages.sort(key=lambda p: p.get("created_time", ""))
            how = "정렬 열(순서/Order/Seq/No)이 없어 생성 시각순"
        rows = [[self._prop_text(p["properties"].get(h)) for h in header] for p in pages]
        # relation 속성(Dependencies 등)은 상대 행의 페이지 ID 를 돌려주므로, 각 행의 페이지 ID 를 'ID' 열로 채워 서로 이을 수 있게 한다.
        # (DB 에 이미 ID 라는 속성이 있으면 그 값을 그대로 쓴다)
        add_id = not any(h.strip().lower() == "id" for h in header)
        if add_id:
            header = header + ["ID"]
            rows = [r + [p["id"].replace("-", "")] for r, p in zip(rows, pages)]
        t = Table.from_rows([header] + rows, origin=f"notion database '{title}'")
        t.notes.append(f"Notion DB '{title}' 속성 {len(header) - add_id}개를 열로 사용, 행은 {how}"
                       + (", 'ID' 열은 Notion 페이지 ID로 채움(relation 연결용)" if add_id else ""))
        return t

    def _view_order(self, db_id, header):
        """속성(열) 순서. DB 조회 응답의 properties 는 화면의 열 순서가 아니므로, 뷰 API 로 첫 번째 표(table) 뷰의 열 순서를 읽어 따른다.
        뷰에 없는 속성은 뒤에 원래 순서대로 붙이고, 뷰를 읽을 수 없으면(권한·API 버전 등) 조회 응답 순서 그대로 쓴다."""
        try:
            for v in self._req("GET", f"/views?database_id={db_id}", version=VIEWS_VERSION).get("results", []):
                cfg = self._req("GET", f"/views/{v['id']}", version=VIEWS_VERSION)
                if cfg.get("type") != "table":
                    continue
                names = [c["property_name"] for c in cfg.get("configuration", {}).get("properties", [])]
                order = [n for n in names if n in header]
                if order:
                    return order + [h for h in header if h not in order]
        except SourceError:
            pass
        return header

    @classmethod
    def _prop_text(cls, p):
        if not p:
            return ""
        t = p["type"]
        v = p.get(t)
        if v is None:
            return ""
        if t in ("title", "rich_text"):
            return "".join(x.get("plain_text", "") for x in v)
        if t == "date":
            return v["start"] + (f" ~ {v['end']}" if v.get("end") else "")
        if t in ("select", "status"):
            return v.get("name", "")
        if t == "multi_select":
            return ", ".join(x["name"] for x in v)
        if t == "number":
            return str(v)
        if t == "checkbox":
            return "x" if v else ""
        if t in ("url", "email", "phone_number"):
            return v
        if t == "people":
            return ", ".join(x.get("name", "") for x in v)
        if t == "relation":
            return ", ".join(x["id"].replace("-", "") for x in v)
        if t == "unique_id":
            return f"{v.get('prefix') or ''}{v.get('number', '')}"
        if t == "formula":
            return cls._prop_text({"type": v["type"], v["type"]: v.get(v["type"])})
        if t == "rollup":
            inner = v.get(v["type"])
            if isinstance(inner, list):
                return ", ".join(cls._prop_text(x) for x in inner)
            return cls._prop_text({"type": v["type"], v["type"]: inner})
        if t in ("created_time", "last_edited_time"):
            return v[:10]
        if t in ("created_by", "last_edited_by"):
            return v.get("name", "")
        return str(v)
