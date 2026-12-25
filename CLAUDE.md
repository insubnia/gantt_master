# Gantt Master — 작업 지침

일정 표(CSV/TSV/xlsx/Google Sheet/Notion)를 외부 의존 없는 단일 HTML 간트로 바꾼다. 응답은 **한국어**로 한다.

이 파일 관리: 설계 결정이 바뀌거나 새 규칙·관례가 생기면 **같은 작업에서 이 파일도 함께 고친다.** 커밋 전에 "이번 변경으로 반영할 규칙이 있는가"를 확인한다. 기능 상세·변경 이력은 `make_gantt.py` 변경 이력과 git 로그에 있으므로 여기에 중복해서 적지 않는다.

## 구성
- `template/gantt_master.html` — 모든 기능이 들어 있는 템플릿 (단일 파일, 빌드 마커 `/*@PRO*/`, `/*@READLIB*/`, `/*@IMPORT…@*/`)
- `make_gantt.py` — 진입점. 상단 docstring 의 "변경 이력"이 릴리스 노트
- `gantt/` — `build.py`(템플릿에 데이터 내장, `TEMPLATE_VERSION`), `table.py`(`KNOWN_COLUMNS`), `sources/`, `checks.py`, `holidays.py`
- `confluence/` — 읽기 전용 Viewer 를 Confluence 로 올리는 자동화 (`sync.py`, `install_schedule.py`, 대상별 Apps Script 주소·토큰)
- `out/` — 추적하는 산출물 2개: `gantt_master_pro.html`, `gantt_master_confluence.html`. (`gantt_master_confluence.txt` 는 쓰지 않기로 해 만들지 않는다. Notion 시험용 `gantt_master_pro_test.html` 생성 기능도 제거했다)

Viewer 는 빌드 때 `PRO` 영역을 제거하므로, **보기(View) 모드 기능은 PRO 영역 밖에** 있어야 Viewer 에도 들어간다 (`CAN_EDIT=false`).

## 빌드·테스트
- 빌드: `/opt/homebrew/bin/python3.13 make_gantt.py` (산출물 생성). 네트워크가 필요한 빌드(Google Sheet 등)는 반드시 homebrew python 3.13 을 쓴다 — pyenv 기본 파이썬은 `ssl` 모듈이 깨져 있을 수 있다.
- **`template/`·`gantt/`·`make_gantt.py` 를 고치는 모든 요청은 끝날 때 반드시 `out/` 산출물(2개)을 다시 빌드한다** (커밋 여부와 무관). 빌드 후 변경 코드가 `out/` 에 들어갔는지(grep)와 수정 시각을 확인하고 보고에 적는다.
- 데이터 지정 예: `python3.13 make_gantt.py "<시트 URL 또는 파일>" -o <임시경로>/db.html`
- 검증: 헤드리스 Chrome(`/Applications/Google Chrome.app/...`, `--headless --screenshot --virtual-time-budget`)으로 스크린샷·DOM 확인. 임시 파일은 세션 scratchpad 에 둔다 (저장소에 만들지 않는다).
- 사용자가 "ㄱㄱ"라고 하면 확인 없이 "업데이트된 DB 로 빌드·테스트 후 한국어로 보고"하라는 뜻. 코드 수정·커밋은 요청이 있을 때만. 테스트 DB 주소는 사용자에게 받거나 대화 맥락을 따른다 (저장소에 적지 않는다).
- 배포 반영(회사 PC): `git pull` → `python3 confluence/sync.py` → 브라우저 강력 새로고침 → 오른쪽 아래 버전 확인.

## 커밋·버전 규칙
- **commit/push 는 사용자가 요청할 때만** 한다. 요청 없이 하지 않는다. (`master` 브랜치, 원격 `origin`)
- 버전은 `major.minor.patch`. 잔 개선·버그 = patch, 사용성 개선이 크거나 심각한 버그 = minor, **major 는 사용자가 정한다**. patch/minor 는 커밋할 때 변경 규모를 보고 묻지 않고 올린다. 변경이 없거나 무의미하면 올리지 않는다. `confluence/` 만 건드린 커밋은 올리지 않는다.
- 올릴 때 함께 갱신: `gantt/build.py` `TEMPLATE_VERSION`, `gantt/__init__.py` `__version__`, 템플릿 `<meta name="template-version">`(7행 부근), `make_gantt.py` 변경 이력 맨 위 항목, 그리고 산출물 재빌드. (macOS 라 `sed -i ''`)
- 커밋 메시지는 `vX.Y.Z: 요약` + 항목 나열 (한국어).

## 보안 (반드시)
- 토큰·시크릿·ID·사내 호스트·Apps Script 주소를 **커밋하지 않는다.** 커밋 전에 스테이징 diff 를 검사한다:
  `git diff --cached | grep -iE "AKfy|Bearer|thddl|hmckmc|hmg-corp|menlosecurity|OTA3|macros/s/[A-Za-z0-9_-]{20,}"`
- `confluence/confluence.config.json`, `gantt.config.json`, `certs/`, `JX2_WBS.json`(테스트 데이터)는 gitignore 대상. 설정 파일의 값을 출력하거나 외부 서비스로 보내지 않는다.
- 백그라운드 서버를 임의로 띄우지 않는다. 자체 서명(self-signed) SSL 인증서 방식은 가급적 피한다.
- 회사 업로드 차단(html 을 txt 로 바꿔도 막힘)을 피하려고 파일 내용을 바꾸는 우회는 하지 않는다. 정식 경로(IT 허용 목록 등)를 안내한다.
- GitHub Pages 는 사내에서 접근 불가 — 권하지 않는다.
- Atlassian(Confluence/Jira/Bitbucket) 관련 작업은 playwright 가 아니라 atlassian MCP 만 쓴다.

## 이미 정한 설계 결정 (되돌리지 않는다)
- Successors 열은 유지한다. `End Date` 는 `Finish Date` 의 별칭으로 인식한다.
- 즐겨찾기 가져오기/내보내기는 만들지 않는다. 왼쪽 패널 행을 끌어서 옮기는 기능은 만들지 않는다.
- Dark 모드를 다듬을 때 Light 모드 모양을 바꾸지 않는다. 바꾼 뒤 Light 화면을 픽셀 비교로 확인한다.
- Dark 테마 방향: 중립 그래파이트 배경(`#24272d`), 낮은 대비, 채도 높은 색은 Today·Risk 에만. 의존성 선·세로선은 반투명(마우스를 올리면 진하게). 왼쪽 패널은 L1 Color 를 일정 밝기로 맞춘 뒤 L2~L5 를 단계별로 섞는다(`l1Cell`, 어두운 색끼리 섞어 탁해지는 방식은 쓰지 않는다).
- 과거 음영: 오늘 이전 구간에 Light 슬레이트 14%, Dark 검정 30% (분홍은 Today 전용). Shift+T 로 토글, `t` 는 오늘로 이동.
- 이후 작업 칩(Remaining tasks): 요일 줄이 보이는 확대 단계(`DY_PPD`)에서만, lane 오른쪽 위 모서리에 남은 개수만(날짜 없음). 기준은 오늘이 아니라 **화면 오른쪽 끝**(스크롤하면 줄어듦), 화면에 일부라도 보이는 막대는 제외. **기간(막대)만** 센다 — 마일스톤·세로선·이름 없는 선·완료(Completed Date 날짜) 제외, 접힌 그룹은 숨은 기간 포함. 색은 `--rmn`: Light 는 차분한 파랑(의존성 선의 쨍한 파랑과 구분), Dark 는 차분한 주황. 마우스: 목록 툴팁(영문, body 에 fixed), 클릭: 다음 작업으로 이동. View 기능이라 PRO 밖, 내보내기(draw.io·정적 HTML)에는 넣지 않는다.
- lane 경계선: 일반 lane 은 `--fg` 22%, L2 경계는 `--fg` 50%, L1 경계는 `--yr` 2px (색을 섞어 어떤 배경에서도 대비 일정). zebra(한 줄 건너 음영)는 쓰지 않는다 — 홀수 달·과거·주말 음영과 겹쳐 탁해진다. 대신 마우스를 올린 lane 을 강조: 오른쪽 차트에 옅은 앰버 띠(`.lhv`, `--lhv`), 왼쪽 패널은 그 lane 을 대표하는 칸(행을 덮는 가장 깊은 레벨 칸 + 오른쪽 이어짐 칸)을 차트 띠와 같은 세기로 덧칠(`--lhvp`)하고 합친 모양(L 자 포함)의 바깥 윤곽선(`.lhs`, 1px·45%, 차트 띠 테두리와 같은 방식이라 픽셀이 맞음)만 그린다 — 패널 오른쪽 끝 변은 그리지 않아 차트 띠와 끊김 없이 이어진다 — L1 색(인라인 background)은 바꾸지 않는다.
- Holiday 는 연도 자동 채우기를 하지 않는다.
- Text 필터는 흐리게(투명) 표시만 한다 — 숨기기 모드는 없다. 단축키 `/`, Ctrl/⌘+F. 결과 이동은 찾기 막대 방식: 입력 칸 옆 `현재/전체` + ↑↓, Enter/Shift+Enter(입력 칸 ↓/↑, F3·Ctrl/⌘+G). 순서는 lane(위→아래)·날짜, 끝에서 처음으로 순환, L1 Filter 밖은 제외. 입력 중에는 화면을 움직이지 않고 누를 때만 이동. 이동한 항목의 접힌 그룹은 펼치고, 화면 밖(가장자리 여백 포함)이면 가운데로 스크롤. 현재 결과는 주황 고리(`--tcur`), 다른 일치는 초록.
- Risk 대상: 마일스톤 + **진행 중(`~`) 기간** + **미착수(`-`, 시작일 경과) 기간**. 완료된 기간은 ✓ 배지가 있으므로 제외. 기준(임박 N일, 지연 조회 범위)은 Risk 버튼 우클릭으로 설정(localStorage).
- Completed Date: 기간에서 `~` = 정상 진행 중(사선 무늬 + ▶ 배지), `-` = 시작일이 지났는데 미착수(막대 색 유지 + 시작일~오늘 구간 빨간 45° 사선 + 빨간 점선 테두리 + 빨간 X 배지 + `Not Started D+n`, 항상 Risk 지연; 시작일 전의 `-` 는 표시 없음), 날짜 = 완료(✓, 종료일과 다르면 완료일 세로 표식). Completed Date 가 없는 기간은 기존 표시 유지.
- Status 필드는 더 이상 쓰지 않기로 했다. 코드에 남은 잔재(막대 색, 카드 "상태", 샘플)는 제거 대상이지만 요청이 있을 때 정리한다.
- 기본 접힘: 접히는 것은 한 단계뿐이고, 접힌 그룹을 펼치면 그 아래는 전부 펼쳐진 상태다. 하위 L4 가 모두 이름 있으면 L3 만 접고(L4·L5 펼침), 그렇지 않으면 이름 있는 L4 만 접는다(L5 펼침). 하위에 L4 이름이 빈 행이 있으면 L3 는 접지 않는다.
- 줄(트랙) 배치: 끝 괄호는 문맥으로 해석한다. 같은 lane 에서 되풀이되면 구분 태그(KR/NA), 한 번뿐이면 같은 계열의 세부 작업 설명. 같은 계열은 한 줄에 이어 붙이는 것이 원칙.
- 편집 자석(Option/Alt + 끌기·←/→, 객체 메뉴 Shift·Extend): 일수보다 개월 단위(0.5M). 지점은 1일·15일·말일. 가까운 지점에 붙인 뒤 **출발 계열**을 따라 반달씩: 1일 계열 1→15→다음 달 1, 말일 계열 말일→다음 달 15→말일. 15일은 자석으로 옮겨 온 날짜면 기억한 출발 계열(`FAM`, 화면 열려 있는 동안), 아니면 1일 계열. 같은 날짜는 같은 규칙이라 종료=다음 시작 이음새 유지. 16일 기준은 두지 않는다. 끌기·화살표·메뉴, 단일·복수 같은 규칙(`mStep/ptMv`), 미리보기 = 결과. 끝 조절은 1일·15일·말일 자석.
- 편집 객체 우클릭 메뉴(이 순서): Magnet(가까운 1일·15일·말일) → Shift ±N M(정렬 후 출발 계열 따라 이동, 0.5 단위) → Extend ±N M(막대만, 종료일 정렬 후 연장; 시작일 이하가 되면 건너뜀).
- Confluence 자동화 프록시: 공통 `proxy` 하나. 요청마다 주소로 내부망/외부망 판별(사설 IP·`internal_domains` = 내부망)해 외부망만 프록시, 실패하면 반대 경로로 한 번 더(`proxy_fallback`). 대상별 proxy 는 쓰지 않는다.
- 구글 시트 gviz(브라우저 DB URL)는 날짜 열의 비날짜 텍스트(`~`,`-`)를 null 로 준다 → 해당 열을 "일반 텍스트" 서식으로 두라고 안내. CSV/빌드 경로와 Apps Script 경로는 영향 없음.

## 구현 시 자주 쓰는 패턴
- `render()` 가 `#left`(패널 `.c l0..l4`)와 `#right`(트랙 `.tk`, 막대 `.pl`, 마일스톤 `.ms`, 라벨 `.dr`, 의존성 svg)를 만든다. 편집/호버 핸들러와 충돌하지 않도록 새 장식 요소는 `data-i` 대신 `data-t="${o.i}"` 를 쓴다.
- **헤더는 절대 가려지지 않는다 (z-order).** 차트 안에 새로 넣는 요소(칩·라벨·배지·오버레이 등)는 스크롤해도 시간축 헤더(`.hd`, sticky z-index 4)와 왼쪽 패널(`#left`, z-index 6) **아래로** 지나가야 한다. `#right` 안 요소는 z-index 3 이하로 두고(같은 층이면 DOM 순서가 뒤인 것이 위), 4 이상이 필요하면 헤더를 가리지 않는지 반드시 확인한다. 화면 위에 떠야 하는 툴팁·메뉴는 차트 밖(body, `position:fixed`)에 붙인다. 검증 때 **세로로 스크롤한 상태**의 스크린샷으로 헤더가 덮이지 않는지 확인한다.
- **새 기능에 무조건 회색을 쓰지 않는다.** 월별 교차 음영·과거 음영·접힌 기간 등 이미 회색 요소가 많아 화면이 칙칙해진다. 강조·오버레이·배지는 역할이 드러나는 색조(차분한 파랑·주황 등, 채도 낮게)를 고르고, 기존 의미 색(Today 분홍, Risk 빨강·주황, 완료 초록, Focus 보라, 의존성 파랑)과 겹치지 않는지 확인한다. 회색은 정말 중립이어야 하는 구분선·보조 글자에만.
- **왼쪽 패널은 차트용 오버레이·강조의 영향을 받지 않는다.** 왼쪽 패널 색은 L1 Color 규칙(`lvSt`/`l1Cell`)만 따른다. 차트 쪽 기능(hover 띠, 음영, 필터 흐림 등)은 `#right` 안에서만 그리고 `#left` 에 요소를 넣거나 색을 바꾸지 않는다. 왼쪽 패널을 바꿔야 하는 기능은 사용자 요청이 있을 때만 (예외: 사용자가 요청한 lane hover 칸 윤곽 `.lhc`/`.lhs` — 이 경우도 L1 색 자체는 덮어쓰지 않고 위에 덧칠·윤곽만).
- 새 CSS 클래스·키 도움말(`KEYS`)·`KNOWN_COLUMNS` 를 함께 갱신한다. 샘플(`SAMPLE`)에는 새 기능 예시를 넣어 첫 화면에서 보이게 한다.
- 열 이름 추가는 `gantt/table.py` 의 `KNOWN_COLUMNS` 와 템플릿 모델(`g(r,"...")`) 양쪽.
- Viewer 데이터가 Apps Script 응답이면 새 열(Owner/Links 등)이 응답에 포함돼야 카드에 보인다.
