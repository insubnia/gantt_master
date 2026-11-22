"""배포용 gantt.html 에 넣는 예시 데이터.

Notion 같은 외부 소스를 읽지 않고도, 차트의 모든 요소(계층 L1~L4, 기간 막대, 상태 색, 실적 막대, 마일스톤 도형 7종,
-/= 띠와 선, 세로선, 의존성 화살표, 여러 줄 이름, 글자·도형 크기, 행 색, L1 색)를 한 번에 보여 준다.
날짜는 빌드한 날을 기준으로 상대 배치해, 언제 열어도 '오늘' 선 주변에 일정이 오도록 한다.
"""
from datetime import date, timedelta

from .table import Table

HEADER = ["ID", "L1", "L2", "L3", "L4", "Name", "Description", "Start Date", "End Date", "Shape",
          "착수일", "완료일", "Status", "Color", "L1 Color", "Font Size", "Figure Scale", "Alias", "Predecessors"]


def sample_table(today=None):
    t0 = today or date.today()
    d = lambda n: (t0 + timedelta(days=n)).isoformat()  # 오늘 기준 n일 뒤

    rows = []

    def row(l1, l2="", l3="", l4="", name="", s=None, e=None, shape="", *, id="", desc="", act=None, done=None,
            status="", color="", l1c="", fz="", fig="", alias="", pre=""):
        rows.append([id, l1, l2, l3, l4, name, desc, d(s) if s is not None else "", d(e) if e is not None else "",
                     shape, d(act) if act is not None else "", d(done) if done is not None else "",
                     status, color, l1c, fz, fig, alias, pre])

    A = "Program Alpha"
    # --- 기간 막대: 완료(초록) / 진행 / 지연(빨강), 실적 막대(착수일~완료일), 별칭·설명 ---
    row(A, "Design", "", "", "Concept", -150, -85, id="A01", status="완료", act=-148, done=-80, l1c="#002c5f",
        desc="요구사항 정리와 기본 구조 확정")
    row(A, "Design", "", "", "Detailed Design", -84, 20, id="A02", pre="A01", act=-80, alias="상세 설계",
        desc="마우스를 올리면 설명·선행/후행·기간이 카드로 보입니다")
    # --- L3 하위 그룹 + 서로 겹치는 막대(트랙으로 자동 분리) + 의존성 ---
    row(A, "Development", "Platform", "", "Core Module A", 36, 110, id="B01", pre="A03", status="지연", act=38)
    row(A, "Development", "Platform", "", "Core Module B", 40, 140, id="B02", pre="A03", color="#e07b00",
        desc="Color 열에 색을 적으면 이 막대만 그 색으로 칠합니다")
    row(A, "Development", "Platform", "", "Integration", 141, 200, id="B03", pre="B01, B02")
    row(A, "Development", "Application", "", "UI v1", 36, 85, id="C01", pre="A03")
    row(A, "Development", "Application", "", "UI v2", 86, 150, id="C02", pre="C01")
    row(A, "Development", "Application", "", "Beta Test", 201, 250, id="C03", pre="C02, B03")
    # --- 마일스톤 줄: 도형 7종, 별(강조), 여러 줄 이름, 도형 크기, -/= 띠와 선 ---
    row(A, "Phases", "", "", "Prototype", -10, 140, "=", desc="Shape 가 = 이면 굵은 띠 안에 이름이 들어갑니다")
    row(A, "Phases", "", "", "Tooling", 150, 250, "-", desc="Shape 가 - 이면 가는 선 위에 이름이 들어갑니다")
    row(A, "Milestones", "", "", "Kick-off", None, -150, "()")
    row(A, "Milestones", "", "", "Design\nReview", None, 35, "<>", id="A03", pre="A02", alias="설계 검토", desc="막대와 같은 줄에 마일스톤을 두면 막대가 띠로 바뀌므로, 마일스톤은 따로 모아 두는 편이 읽기 좋습니다")
    row(A, "Milestones", "", "", "Beta", None, 130, "[]")
    row(A, "Milestones", "", "", "Gate 1", None, 70, "^")
    row(A, "Milestones", "", "", "Gate 2", None, 110, "v")
    row(A, "Milestones", "", "", "Safety\nReview", None, 170, "()", fig="1.3", desc="이름 안 줄바꿈은 여러 줄로 보입니다")
    row(A, "Milestones", "", "", "Release", None, 260, "*", fz="+1", desc="별은 강조용이라 더 크게 그려집니다")
    row(A, "Milestones", "", "", "Code Freeze", None, 230, "|", desc="Shape 가 | 이면 그룹 전체에 걸친 세로선입니다")

    B = "Platform SW"
    row(B, "Kernel", "", "", "Boot", -60, -10, id="D01", status="완료", act=-60, done=-8, l1c="#00796b")
    row(B, "Kernel", "", "", "Scheduler", -9, 70, id="D02", pre="D01")
    row(B, "Kernel", "", "", "Memory", 20, 110, id="D03", pre="D01")
    row(B, "Kernel", "", "", "Power", 71, 150, id="D04", pre="D02")
    row(B, "Drivers", "", "", "Display", 0, 60)
    row(B, "Drivers", "", "", "Camera", 40, 130)
    row(B, "Drivers", "", "", "Sensor Fusion", 90, 180, desc="같은 기간이 겹치면 막대가 위아래 줄로 갈라집니다")
    row(B, "Release", "", "", "Driver Freeze", None, 120, "[]")
    row(B, "Release", "", "", "RC1", None, 160, "^")
    row(B, "Release", "", "", "RC2", None, 190, "v")
    row(B, "Release", "", "", "GA", None, 220, "*")

    C = "Validation"
    row(C, "Bench", "Unit", "", "Unit Test", -20, 60, id="E01", l1c="#6a1b9a")
    row(C, "Bench", "Integration", "", "Integration Test", 61, 140, id="E02", pre="E01")
    row(C, "Field", "Winter", "", "Cold Start", 141, 190, id="E03", pre="E02")
    row(C, "Field", "Summer", "", "Heat Soak", 191, 240, id="E04", pre="E03")
    row(C, "Field", "Sign-off", "", "Sign-off", None, 245, "<>", pre="E04")
    row(C, "Field", "Winter", "Highway", "Endurance Run", 110, 170, desc="L4 까지 계층을 쓸 수 있습니다 (L5 도 가능)")

    return Table.from_rows([HEADER] + rows, origin="내장 예시 데이터")
