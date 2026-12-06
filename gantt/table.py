"""소스와 무관한 표 데이터 모델.

모든 데이터 소스는 fetch() 결과로 Table 하나를 돌려준다.
Table은 '첫 줄이 열 이름인 문자열 2차원 표'이며, 열 이름은 norm()으로 느슨하게 비교한다
(대소문자·공백·밑줄 무시: "Start Date" == "start_date" == "startdate").
"""
import re
from dataclasses import dataclass, field

# 템플릿이 인식하는 열 이름(정규화 전). 소스가 이 이름을 그대로 쓰면 변환 없이 그려진다.
KNOWN_COLUMNS = (
    "ID", "L1", "L2", "L3", "L4", "L5", "Name", "Start Date", "Finish Date", "Completed Date", "Shape", "Description",
    "Status", "Actual Start", "Font Size", "Figure Scale", "Figure Size", "Color", "L1 Color", "Start Dependency", "End Dependency", "Predecessors", "Dependencies",
    "순서", "Seq",  # Notion DB 행 정렬용 (소스에서 소비, 템플릿은 사용 안 함)
)
REQUIRED_COLUMNS = ("L1", "Start Date", "Finish Date")


_ALIAS = {"finishdate": "enddate", "actualstartdate": "actualstart", "착수일": "actualstart", "완료일": "completeddate"}


def norm(s):
    n = re.sub(r"[\s_]", "", (s or "").lower())
    return _ALIAS.get(n, n)  # 예전 열 이름도 같은 열로 본다 (하위 호환): End Date→Finish Date, 착수일→Actual Start, 완료일→Completed Date


@dataclass
class Table:
    header: list
    rows: list
    origin: str = ""  # 사람이 읽을 출처 (경고 메시지용)
    notes: list = field(default_factory=list)  # 소스가 남긴 안내 (예: 열 매핑)

    @classmethod
    def from_rows(cls, rows, origin=""):
        rows = [[(c or "") for c in r] for r in rows if any((c or "").strip() for c in r)]
        if len(rows) < 2:
            raise ValueError(f"{origin or '입력'}: 헤더 아래에 데이터 행이 없습니다.")
        return cls(header=[c.strip() for c in rows[0]], rows=rows[1:], origin=origin)

    def col(self, name):
        """열 이름(느슨한 비교)으로 인덱스, 없으면 -1."""
        keys = [norm(h) for h in self.header]
        n = norm(name)
        return keys.index(n) if n in keys else -1

    def get(self, row, name):
        i = self.col(name)
        return row[i].strip() if 0 <= i < len(row) else ""

    def missing_required(self):
        return [c for c in REQUIRED_COLUMNS if self.col(c) < 0]

    def unknown_columns(self):
        known = {norm(c) for c in KNOWN_COLUMNS}
        return [h for h in self.header if h and norm(h) not in known]

    def as_rows(self):
        return [self.header] + self.rows
