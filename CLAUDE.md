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
- Holiday 는 연도 자동 채우기를 하지 않는다.
- Text 필터는 흐리게(투명) 표시만 한다 — 숨기기 모드는 없다. 단축키 `/`, Ctrl/⌘+F.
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
- 새 CSS 클래스·키 도움말(`KEYS`)·`KNOWN_COLUMNS` 를 함께 갱신한다. 샘플(`SAMPLE`)에는 새 기능 예시를 넣어 첫 화면에서 보이게 한다.
- 열 이름 추가는 `gantt/table.py` 의 `KNOWN_COLUMNS` 와 템플릿 모델(`g(r,"...")`) 양쪽.
- Viewer 데이터가 Apps Script 응답이면 새 열(Owner/Links 등)이 응답에 포함돼야 카드에 보인다.
