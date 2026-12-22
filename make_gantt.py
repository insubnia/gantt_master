#!/usr/bin/env python3
"""표 형태의 일정 데이터 -> Gantt HTML 변환기 (명령줄 진입점)

입력은 '소스 스펙' 하나로 지정한다. 접두어로 소스를 고르고, 접두어가 없으면 파일로 본다.
  (생략)                               gantt_master_pro.html = 데이터 없음(내장 예시), (NOTION_TOKEN 이 있으면) gantt_master_pro_test.html = Notion DB "APCU Master Schedule"
  schedule.tsv                         CSV/TSV 파일
  notion:418086dcd073805eaf83e15dcaddbbbf   Notion 데이터베이스 또는 페이지(표 블록)
  notion:https://www.notion.so/...     Notion URL
  gsheet:<spreadsheet-id>              Google Spreadsheet (예정)

사용 예
  python make_gantt.py                               # 배포용 out/gantt_master_pro.html (데이터 없음, 내장 예시)
  NOTION_TOKEN=ntn_xxx python make_gantt.py          # 위 파일 + 시험용 out/gantt_master_pro_test.html (Notion DB "APCU Master Schedule", 토큰 포함)
  python make_gantt.py schedule.tsv
  NOTION_TOKEN=ntn_xxx python make_gantt.py notion:415086dcd073805792a4d63bfdf5ce49 -o out/master.html
  python make_gantt.py schedule.tsv --theme dark -o out/gantt-dark.html
  python make_gantt.py --list-sources

폴더 구성
  make_gantt.py                        진입점 (인자 처리만)
  gantt/sources/                       데이터 소스 (file, notion, gsheet, xlsx). 새 소스는 여기에 추가
  gantt/table.py                       소스 공통 표 모델 (Table, 열 이름 느슨 비교)
  gantt/checks.py                      열 검사, 날짜 보정 안내, 요약
  gantt/build.py                       템플릿에 데이터 내장 (TEMPLATE_VERSION)
  template/gantt_master.html  템플릿 (git 관리)
  out/                                 결과물 (git 제외, -o 기본값 out/gantt_master_pro.html)
결과물은 데이터가 내장된 단일 HTML 파일이라 브라우저로 열기만 하면 됩니다.

변경 이력
  0.48.1  템플릿 0.48.1 필요. 미착수(-) 막대 표시 개선: 완료 막대와 같던 연하게 처리를 없애 막대 색을 유지하고, 시작일~오늘 구간에만 빨간 45° 사선. 샘플에 종료일도 지난 미착수 예시(OTA Client) 추가
  0.48.0  템플릿 0.48.0 필요. Completed Date 의미 구분: ~ = 착수해서 정상 진행 중(기존 ▶ 배지), - = 시작일이 지났는데 미착수(연한 점선 막대 + 빨간 X 배지, 기간 라벨 'Not Started D+n', 카드 문구, 항상 Risk 지연). 시작일 전의 - 는 표시하지 않음. 샘플에 미착수 예시 추가. (기존에 - 를 진행 중으로 쓰던 데이터는 ~ 로 바꿀 것)
  0.47.1  템플릿 0.47.1 필요. 기본 접힘 규칙 변경: 접히는 것은 한 단계뿐(하위 L4 가 모두 이름 있으면 L3 만, 아니면 이름 있는 L4 만), 접힌 그룹을 펼치면 그 아래(L4·L5, L5)는 모두 펼쳐진 상태. 샘플 설명 보강
  0.47.0  템플릿 0.47.0 필요. Risk 확장: 진행 중(~) 기간도 기한 임박(주황)·지연(빨강) 판정(▶ 배지 색, 기간 라벨 D-n/D+n, 카드 문구, Risk 강조 시 막대 글로우, 접힌 요약 행 마커). Risk 버튼 우클릭으로 기준 설정(기한 임박 N일, 지연 조회 범위 N일/전체, 브라우저에 저장)
         줄 배치: 끝 괄호를 문맥으로 해석(여러 막대에 되풀이되면 KR/NA 같은 구분 태그, 한 번뿐이면 세부 작업 설명) + 앞 이름 유사도로 같은 계열을 한 줄에 이어 붙임. 내장 샘플에 새 기능 보강
  0.46.11 템플릿 0.46.11 필요. 기간(막대) 완료·진행 중 표시: Completed Date 가 있으면 끝에 ✓ 배지(기한 준수 초록/지연 빨강)와 연한 막대, 완료일이 종료일과 다르면 완료일 세로 표식, - 또는 ~ 이면 진행 중(사선 무늬 + 파란 ▶ 배지). 링크(Links)가 있는 항목 더블클릭 시 첫 링크를 새 탭으로 열기, L3~L5 음영 조정(40/27/15%), 내장 샘플에 새 기능 반영
         (템플릿: 기간 완료는 Risk 와 무관, 배지 층을 헤더 아래로. Viewer 에도 동작)
  0.46.10 템플릿 0.46.10 필요. DB 에 Owner·Links 열 추가(선택): 항목에 마우스를 올리면 카드에 담당·링크 표시. Links 는 쉼표로 여러 개, http(s) 만 링크
         (템플릿: 링크가 있는 카드는 제자리에 두고 막대를 벗어나도 0.3초 남아 카드 위로 옮겨 누를 수 있음. gantt/table.py KNOWN_COLUMNS 에 Owner·Links 추가)
  0.46.9 템플릿 0.46.9 필요. L1 Filter 오른쪽에 Text 필터 추가(이름·설명·L1~L5 에 글자가 없는 항목은 흐리게, 일치 항목은 형광 테두리, / 또는 Ctrl/⌘+F 로 포커스), 요일 줄이 한 단계 일찍(Zoom 9) 나오도록 변경
         (템플릿: DY_PPD 20 -> 14. Text 필터는 PRO 구간 밖이라 뷰어에도 있음)
  0.46.8 템플릿 0.46.8 필요. 뷰어(Confluence)에서 패널 더블클릭 접기/펼치기가 빠져 있던 버그 수정, 편집을 막은 파일(뷰어)의 도움말에서 편집 단축키 숨김, 도움말에 칸 더블클릭 추가
         (템플릿: 보기 모드 더블클릭 핸들러가 PRO 구간 안에 있어 뷰어 빌드에서 제거되던 것을 PRO 밖으로 이동)
  0.46.7 템플릿 0.46.7 필요. 편집 모드에서 고른 객체를 ←/→ 로 하루씩 이동(Alt/⌥: 초일·중간일·말일 자석)
         (confluence/: install_launchd.py 를 install_schedule.py 로 바꾸고 Windows 작업 스케줄러 지원 추가)
  0.46.6 템플릿 0.46.6 필요. 탭·즐겨찾기 아이콘(favicon) 추가
         (템플릿: 노란 마일스톤(다이아) 아이콘을 SVG 와 PNG(32px)·apple-touch-icon(180px)으로 head 에 데이터 주소로 넣음. 파일 크기 약 +3KB)
         (confluence: 오류에 단계 이름(페이지 조회·첨부 조회·첨부 업로드·본문 조회)을 붙이고, 업로드 요청에 Origin·Referer 를 넣어 앞단 방화벽을 통과시킴)
  0.46.5 템플릿 0.46.5 필요. 왼쪽 패널 열 너비 초기값 최적화, 패널 더블클릭으로 접기/펼치기
         (템플릿: 열 너비 초기값을 합쳐지는 셀(하위 레벨이 없어 오른쪽 칸과 합쳐진 셀)을 빼고 정함. 합쳐지는 셀이 모자랄 때만 걸친 마지막 열을 넓힘. 최소 56·최대 240px. 드래그 조절은 그대로)
         (템플릿: 보기 모드에서 패널 칸을 더블클릭하면 그 그룹 접기/펼치기. 편집 모드의 더블클릭은 이름 바꾸기 그대로)
  0.46.4 템플릿 0.46.4 필요. 편집 모드 마일스톤 표시 정리, JSON 파일 열기
         (템플릿: 보기↔편집 전환 때 다시 그림(보기는 Completed 위치로 이월해 그리고 편집은 Finish 위치라 어긋나 있었음). 편집 모드에서도 Completed Date 가 있으면 그 위치에 흐린 표시와 점선을 남김. 끌어서 옮기는 값은 항상 Finish)
         (템플릿: 파일 선택 창에서 .json 선택 가능(Apps Script JSON 파일). JSON 은 읽기 전용으로만 연다 - 저장하면 CSV 로 덮어써지므로)
  0.46.3 템플릿 0.46.3 필요. 편집 끌기 기본을 일 단위로, Alt/⌥ 는 초일·중간일·말일 자석으로 반전. 빌드가 gantt_master_confluence.txt 도 만듦
         (.txt: 회사에서 .html 첨부가 막힐 때 우회용, .html 과 같은 내용이며 git 관리)
  0.46.2 템플릿 0.46.2 필요. 이름 정리: template/master-schedule-gantt.html → template/gantt_master.html, automation/ → confluence/ (기능 변화 없음)
         (설정 confluence.config.json·.state 는 git 제외라 새 폴더로 직접 옮겨야 함. launchd 를 쓰고 있었다면 install_schedule.py 를 다시 실행)
  0.46.1 템플릿 0.46.1 필요. Focus 기간을 확대 단계와 상관없이 표시
         (템플릿: F / Shift+F 의 Focus 기간(오늘 -2주~+1주)이 요일 줄이 없는 확대 단계에서도 보임. 괄호는 요일 줄이 있으면 그 위, 없으면 헤더 맨 아래. 범위가 보이는 날짜 밖이면 안내만 표시)
  0.46.0 템플릿 0.46.0 필요. Confluence 읽기 전용 뷰어(편집 코드 제거), 동적 내보내기에서 편집 코드 제거, 출력 이름 gantt_master_pro.html
         (빌드: 배포용 출력이 out/gantt_master_pro.html(시험용 gantt_master_pro_test.html)로 바뀜. out/gantt_master_confluence.html(약 205KB)도 항상 만들어 git 으로 관리 - 페이지 ID·주소·토큰이 없는 환경 중립 파일)
         (뷰어: 편집·저장·파일 연결·Notion·구글 시트·xlsx 코드를 숨기는 것이 아니라 빼고 만듦. 템플릿의 PRO/READLIB/VIEWER/IMPORT 구간 표시로 자르고, 남으면 안 되는 코드가 있으면 빌드를 멈춤. 데이터 주소는 임베드 코드가 window.GANTT_CONF 로 넣어 줌)
         (동적 HTML 내보내기: 꺼 두는 것이 아니라 편집·저장 코드를 잘라내고 읽기 전용 DB 가져오기(URL·파일·구글 시트, CSV·Excel·JSON)만 남김)
         (automation/confluence_embed.html: 페이지 ID·컨텍스트 경로를 페이지에서 알아내 뷰어에 GANTT_CONF 를 넣고 갱신 주기를 정함. 설정의 page_id 는 sync.py 에서만 씀)
  0.45.1 템플릿 0.45.1 필요. MS Word 소스 코드 삭제, Confluence 자동화 보완
         (MS Word 소스(word.py·word: 접두어·.docx 자동 인식) 삭제. 구현된 적 없는 자리표시였음)
         (automation: 회사 보안 장비 대응 - 기본 User-Agent 를 브라우저와 같게, proxy 설정 추가, Apps Script 응답이 JSON 이 아닐 때 상태·최종 호스트·제목(한글 EUC-KR 포함) 진단 표시, --check 에 연결 방식 표시)
         (automation/confluence_embed.html: '새 창으로 크게 보기' 버튼 강조(파란색·굵게), 주석 삭제. 루트의 schedule.json 은 git 제외)
  0.45.0 템플릿 0.45.0 필요. JSON DB(Apps Script) 읽기, 호스팅 자동 연결, Confluence 자동화(automation/)
         (템플릿: DB URL 로 JSON({rows:[{열:값}]}·객체 배열·배열의 배열)을 읽음, {error} 응답은 오류로 표시, Apps Script 주소는 'Apps Script …xxxxxx' 로 표시)
         (템플릿: 호스팅 페이지가 window.GANTT_CONF={src,refresh} 를 넣어 주면 열 때 그 주소를 자동으로 불러오고 refresh 초마다 바뀐 경우에만 갱신(접기·스크롤·필터 유지). 값이 없으면 기존 동작 그대로)
         (빌드: automation/confluence.config.json 이 있으면 out/gantt_master_confluence.html(Pro·편집 없는 읽기 전용 뷰어, 데이터 경로 /download/attachments/<페이지ID>/schedule.json 만 박음, 토큰·호스트 없음) 도 만듦)
         (automation/: sync.py 가 Apps Script JSON 을 Confluence 페이지 첨부로 올림(바뀐 경우만, 오류·빈 데이터면 덮어쓰지 않음), install_schedule.py 주기 실행, confluence_embed.html HTML 매크로 코드. 설정·토큰은 git 제외)
  0.44.0 템플릿 0.44.0 필요. 대한민국 공휴일(Holiday 스위치·H 키), 툴바 재배치
         (빌드: 구글 캘린더 '대한민국의 휴일'(공개 ICS)에서 공휴일(대체공휴일 포함)을 받아 HTML 에 내장. 접속 실패·데이터 없음이면 공휴일 없이 빌드하고 Holiday 스위치도 만들지 않음. --no-holidays 로 건너뛸 수 있음)
         (템플릿: Holiday 스위치/H 키로 일 줄·본문에 공휴일을 일요일처럼 표시, 이름은 툴팁, draw.io 내보내기에도 반영. 툴바는 Dependencies·Holiday 위 / Risk·Zoom 아래, Zoom·Dependencies 글자 삭제, 슬라이더 축소)
  0.43.0 템플릿 0.43.0 필요. DB URL 이름 표시, 열 정리(Font Size·Actual Start·옛 의존성 열 삭제), 샘플 확장, 드래그 선택 스크롤 수정
         (템플릿: DB URL 칸은 포커스가 없으면 주소 대신 DB 이름(파일명·시트 이름·별명)을 보여 주고, 내장 예시는 sample.csv 로 표시)
         (템플릿: Font Size·Actual Start(실적 막대)·Start/End Dependency·Dependencies·Figure Size·완료일·선행 열 지원 삭제. 의존성은 Predecessors 하나만 사용)
         (템플릿: 내장 샘플 확장(Cluster HMI 등), 마일스톤 카드의 기한 상태 글자를 도형 색으로, 왼쪽 패널 드래그 선택 중 스크롤해도 선택 유지·가장자리 자동 스크롤)
  0.42.0 템플릿 0.42.0 필요. 간접 의존성 강조, 열 이름 정리(Actual Start·Completed Date), 도움말 정리, 의존성 선 위치 수정
         (템플릿: 막대·마일스톤에 올리면 선행/후행을 최대 4단계까지 깊이에 따라 연하게 강조(선행 초록·후행 파랑), 무관한 항목은 흐리게)
         (템플릿: 착수일→Actual Start, 완료일→Completed Date 로 통일(예전 열 이름도 인식), Completed Date 를 Finish Date 오른쪽으로, Sourced DB 표는 10행까지 보이고 내장 예시일 때만 펼침)
         (템플릿: 도움말은 [View]/[Edit] 굵게·⌥ 표기로 간결화, 도움말 밖 클릭 시 닫힘, Alt+Shift+끌기 의존성 연결 제거, 의존성 선이 막대 세로 가운데에서 시작·끝남)
  0.41.0 템플릿 0.41.0 필요. Focus 기간(F), 우클릭 메뉴 아이콘, 주말 음영·Today 정리
         (템플릿: F 누르는 동안 / Shift+F 유지 - 오늘 -2주~+1주 기간을 헤더 괄호(양 끝 둥글게)와 보라색 음영으로 표시, 일 줄이 보이는 확대 단계에서만)
         (템플릿: 왼쪽 패널 우클릭 메뉴에 Lucide 아이콘 추가)
  0.40.0 템플릿 0.40.0 필요. Today 표시 강조, 주말 음영 연하게
         (템플릿: Today 를 마젠타/핑크 계열로, 선 후광·위쪽 점·음영 최소 폭 6px, 본문 토·일 음영 8%→4%)
  0.39.0 템플릿 0.39.0 필요. 신호등 색 조정, 의존성 카드, 우클릭 접기/펼치기, W 주간 Zoom, 도형 윤곽선 개선
         (템플릿: 마일스톤 연두·빨강·주황·노랑 색 재조정, 사각형 16px, 삼각형·별 연결 시 윤곽선 링이 글자 위로 표시)
         (템플릿: 왼쪽 패널 우클릭 하위 모두 펼치기/접기, 의존성 선 파란색·마우스 올리면 관계·간격 카드, W 키로 주간 단위 Zoom, 월 교차 음영 Light 연하게)
  0.38.0 템플릿 0.38.0 필요. Risk 강조 버튼(맥동하는 원, R/Shift+R), 상태 메시지 자동 사라짐, 동적 내보내기 정리, 저작자 표시
         (템플릿: Risk 버튼 - 기한 임박(주황)·지연(빨강) 마일스톤 둘레에 맥동하는 원, 나머지는 흐리게. R 은 누르는 동안만, Shift+R/버튼은 유지. 한글 자판(ㄱ) 지원, 세로선은 신호등 대상 제외)
         (템플릿: 상태 메시지는 8초 뒤 사라짐, 동적 내보내기에서는 즐겨찾기 버튼·Space·최근 기록 없음, ? 도움말에 저작자 표시)
  0.37.0 템플릿 0.37.0 필요. Finish Date(예전 End Date 호환)·Completed Date 열, 마일스톤 기한 신호등, 이월 표시, 편집 창 필드명 정리
         (템플릿: 마일스톤을 Finish 와 Completed Date 로 비교해 초록(기한 준수)/빨강(지연), 미완료는 마감 7일 전부터 주황·지나면 빨강, 그 밖은 기본 노랑)
         (템플릿: 기한을 넘겨 완료한 마일스톤은 완료일 위치에 그리고 원래 기한 자리에 흐린 표시, 날짜 글자 "11/1 → 11/5 (+4d)" (보기 모드, draw.io/PPT 내보내기 포함))
         (템플릿: 편집 창 필드명을 DB 열 이름(Name/Start Date/Finish Date/Completed Date)으로, 마일스톤 Completed Date 편집, 레이아웃 정리)
  0.36.0 템플릿 0.36.0 필요. 보기 모드 선택·접기/펼치기, 막대 글씨 따라가기, 줌 확대(최대 40px/일), 즐겨찾기 단축키·순서 변경, 열 너비 조절 개선
         (템플릿: 왼쪽 패널 칸 선택(+/- 로 접기·펼치기, 끊김 없는 선택선), 확대 시 막대 글씨·라벨이 스크롤을 따라감, 접힌 행 높이 32px, 요일 줄은 20px/일부터)
         (템플릿: 즐겨찾기 Space 열기/닫기·1~9 단축키·끌어서 순서 변경(저장 유지), Recent 에는 별명 편집 없음, 열 너비 조절은 실제 칸 경계에서만 활성화)
  0.35.0 템플릿 0.35.0 필요. 즐겨찾기·최근 DB 목록, 편집 도구 아이콘화, 상태 메시지 하단 이동, 연도 행 음영
         (템플릿: 폴더 버튼 옆 별 버튼 - Favorites/Recent 목록(별명, 로컬 파일은 핸들 저장으로 바로 열기). 이 브라우저(localStorage·IndexedDB)에만 저장)
         (템플릿: Undo/Redo/Copy/Paste/Delete 를 강조색 아이콘 버튼으로, 버튼 간격 축소, 상태 메시지는 차트 아래 고정 위치·큰 글씨·새 메시지 강조)
         (템플릿: 연도 행에 청록(--plan) 음영 추가, draw.io 내보내기에도 반영)
  0.34.0 템플릿 0.34.0 필요. Google 시트 편집 안정화(ID 수식·읽기 불일치), Shape -/= 붙여넣기 수정, 달력·아이콘·다크 테마 개선
         (템플릿: 새 행에 의존성을 연결해도 ID 수식이 임시 ID(T001)로 덮이지 않음, 단일 참조도 =B6&"" 로 써 gviz 가 열을 숫자로 오인하지 않음, 편집 진입 시 gviz 가 비운 칸을 시트 값으로 복구)
         (템플릿: Shape "=" 를 수식 열로 오인해 붙여넣은 띠의 Shape 가 지워지던 문제, 접힌 그룹에 붙이면 lane 에 "…" 가 들어가던 문제 수정, 붙여넣기 미리보기에 -/= 띠 표시)
         (템플릿: 편집 창 날짜 달력 - 연/월 이동·오늘·1일/15일/말일·범위 표시·키보드, Shape/닫기 아이콘을 SVG 로 교체)
         (템플릿: 다크 테마 색을 저채도·낮은 대비로 재구성, L1 그룹 색도 다크에서 완화. 라이트는 그대로)
  0.33.0 템플릿 0.33.0 필요. Google 시트 편집 시 수식·의존성 유지, 반달 자석 이동, 월 단위 기간 표기, 표시 개선
         (템플릿: Google 시트 저장을 행 삽입/삭제 + 수식 복사로 처리해 Seq/ID 수식 유지, ID 가 수식이면 Predecessors 를 ID 칸 참조 수식으로 기록)
         (템플릿: 편집 모드 기간 끌기는 매달 1일·15일·말일에 자석, Alt/Option 으로 일 단위, 의존성 연결 단축키는 Alt+Shift+끌기)
         (템플릿: 기간을 달력 월 기준으로 표기(2/15~3/15 = 1M), 홀수 달 음영, 세로선 라벨 상단 고정·접힌 영역 전용 세로선 숨김·색 변경)
         (템플릿: 의존성 선은 후행이 선행보다 앞설 때만 곡선, 선 삭제는 선택 후 Delete, 마일스톤 도형·라벨이 선 위, 접힌 L3 의 하위 L4 는 펼침)
         (템플릿: draw.io 내보내기에 홀수 달 음영·테두리 추가, 띠 글자 가운데 정렬, 오른쪽 아래 버전 표기)
  0.32.0 템플릿 0.32.0 필요. CSV 저장, Notion 열 순서를 표 뷰와 일치, 동적 HTML 저장 시 데이터·화면 상태 유지
         (템플릿: Source Data 를 펼치면 파일 선택 왼쪽에 CSV 저장 아이콘 - 표 전체를 UTF-8 BOM 포함 CSV 로 저장)
         (템플릿: 동적 HTML 저장 시 지금 그려진 데이터(불러온 파일·편집한 표 포함)와 화면 상태(L1 필터, 접기, 줌, 열 너비, 의존성, 스크롤 위치)를 함께 저장하고 열 때 복원)
         (스크립트: Notion DB 열 순서를 뷰 API(Notion-Version 2025-09-03)로 읽은 첫 번째 표 뷰의 순서에 맞춤. 뷰에 없는 열은 뒤에, 읽을 수 없으면 기존 순서)
  0.31.0 템플릿 0.31.0 필요. 막대 배치 규칙, 막대 날짜 라벨 축소, HTML 저장(동적/정적)
         (템플릿: 기간 막대 배치 - 높이(트랙 수)는 그대로 최소로 두고, 들어갈 수 있는 트랙이 여럿이면 같은 계열(끝 괄호를 뗀 이름 > 번호만 다른 연속 항목 > (KR)/(NA) 같은 꼬리표 > 앞 항목과 가까운 순)을 같은 줄에 놓고 같은 계열 트랙을 이웃하게 모음)
         (템플릿: 막대 아래 라벨 "9.5M(1/15~10/31)" - 괄호 날짜만 11px→10px, 공백 제거. draw.io/PowerPoint 도 공백 없는 형식)
         (템플릿: export to 에 HTML 저장 2종 - 동적 HTML(JavaScript 포함, Source Data 영역 제외)과 정적 HTML(Confluence HTML 매크로용 조각, JavaScript 없음, 현재 화면 그대로, 마우스 올림은 title 툴팁). 아이콘은 남색)
  0.30.0 템플릿 0.30.0 필요. 의존성 선 마우스 올림 강조(형광 초록 후광 + 연결 항목 테두리)
         (템플릿: 의존성 선에 마우스를 올리면 형광 초록 후광(선 아래 반투명 굵은 띠) + 연결된 선행·후행 항목에 같은 색 테두리. 밝은 테마는 한 단계 진한 초록. 내보내기에는 영향 없음)
  0.29.0 템플릿 0.29.0 필요. 내보내기 그룹화·글자 넘침 수정, 별 크기·위치 조정
         (템플릿: 내보내기(draw.io/PowerPoint)에서 의미 단위로 그룹화 - 마일스톤(도형+이름+날짜), 기간 막대(막대+기간 문구), -/= 띠(띠+이름+기간 문구), 세로선(선+라벨), 접힌 요약 행(요약 막대+문구). 그룹 이름은 "A00 · 10/4" 형식, 실적 막대는 층이 달라 그룹에서 제외, 겹침 순서·의존성 화살표 연결은 그대로)
         (템플릿: 내보내기(draw.io/PowerPoint) 막대 글자가 막대 밖으로 삐져나오던 문제 수정 - 내보낸 글꼴(Arial 굵게, 한글 맑은 고딕/Apple SD Gothic Neo) 폭 기준 +5% 여유로 글자 크기를 줄이고 그래도 넘치면 … 로 자름, 여러 줄 막대는 화면처럼 줄 높이에 맞춤, 띠 이름도 같은 기준)
         (템플릿: 별 크기·위치 조정 - 기본 상자 24px(Figure Scale 배율 적용), 별의 중심이 다른 도형·막대와 같은 중심선에 놓이고 커진 만큼 위 이름을 올림. draw.io/PowerPoint 별 도형도 같은 기준)
  0.28.0 템플릿 0.28.0 필요. 오늘 표시 강조, 별 모양, + / - 확대·방향키 이동 단축키
         (템플릿: Shape 별 모양 인식 - * ★ ☆ ✦ ✪ ⭐ 등을 5각 별 마일스톤으로 표시(강조의 의미라 다른 도형보다 50% 크게, 커진 만큼 위 이름·아래 날짜를 벌림). 접힌 요약 점, draw.io(star), PowerPoint(star5) 내보내기도 지원)
         (템플릿: 오늘 표시 강조 - 청록 2px 실선(의존성 빨강·세로선 보라와 구분), 헤더 배지 "Today M/D", 오늘 하루 칸 옅은 음영. draw.io/PowerPoint 도 동일. 오늘 날짜를 UTC 가 아닌 이 컴퓨터의 로컬 날짜 기준으로 계산)
         (템플릿: 단축키 + / - 로 시간축 확대/축소(화면 가운데 날짜 기준, = 와 _ 도 같은 키로 인식))
         (템플릿: 방향키로 차트 이동(panning) - 좌우 120px, 상하 96px. 도움말에는 표시하지 않음. 슬라이더·입력란에서는 기존 방향키 동작 유지)
  0.27.0 템플릿 0.27.0 필요. 템플릿 개선 모음(아래 항목)
         (템플릿: 의존성 선 강조에서 다른 선을 흐리게 하는 효과 제거, 선 둘레 16px 의 보이지 않는 반응 영역을 둬 마우스가 근처만 가도 굵어짐)
         (템플릿: 기간 막대·띠·마일스톤(도형·이름·날짜)·세로선 라벨에 마우스를 올리면 데이터 카드 표시 - 이름, 경로, 기간·일수, 실적, 상태, 별칭, 선행/후행, 설명. 기본 툴팁(title)과 날짜 말풍선은 대체)
         (템플릿: 차트 아래 범례(완료·지연·실적·의존 관계) 삭제, Source Data 표 아래 열 이름·Shape 설명문 삭제)
         (템플릿: 차트에서 드래그하면 선택 기간을 음영으로 표시하고 헤더에 시작~종료·일수·개월 표시. 클릭 또는 Esc 로 해제, 확대/접기 후에도 유지)
         (템플릿: 의존성 선 - 선행 끝~후행 시작이 7일 이상 벌어지면 직선, 7일 미만(맞닿거나 겹침 포함)이면 S자 곡선. draw.io/PowerPoint 도 동일. 직선의 양 끝은 도형 한가운데가 아니라 도형+이름·날짜 글자 바깥에서 시작/끝남)
         (템플릿: 세로선(|) 라벨은 이름만 선 위에 가운데 정렬로 표시(날짜는 표시하지 않음, 마우스 올림 카드에는 있음). 라벨은 선이 걸친 첫 행 맨 위에 두고 그 행 위쪽 여백을 라벨 높이만큼 늘려 앞 행과 겹치지 않으며, 선은 자기 라벨 바로 아래에서 시작하므로 한 줄 라벨의 선은 두 줄 라벨보다 더 위에서 시작)
         (템플릿: Zoom 왼쪽에 의존성 화살표 on/off 스위치(Dependencies) 추가. 선택은 브라우저에 기억, 끄면 draw.io/PowerPoint 내보내기에서도 빠짐, 의존 관계가 없으면 스위치 숨김)
         (템플릿: 시간축 경계 보정 - 맨 앞/뒤 마일스톤의 이름·날짜 라벨이 잘리지 않도록 라벨 폭만큼 날짜 범위를 넓힌 뒤 월 단위로 맞춤)
         (템플릿: 단축키 D(의존성 켜기/끄기) 추가, 한글 자판에서도 동작(ㅅ=T, ㅇ=D; 영문 외 글자·IME 조합 중에는 물리 키로 해석). 단축키는 차트 포커스 없이도 동작하되 입력란·텍스트 영역에 글자를 입력 중일 때는 무시)
         (템플릿: Zoom 최대 단계를 6 -> 8 로 확장. 한 단계(0.6px/일)는 그대로, 최대 4 -> 5.2px/일. 기본 단계 3 은 동일)
         (템플릿: 차트 높이가 내용에 맞춰 유동적으로 변함 - 내용이 많으면 브라우저 창 맨 아래까지 채우고(가로 스크롤바가 창 맨 아래), 적으면(예: L1 필터로 행이 줄면) 내용 바로 아래에서 끝나 가로 스크롤바도 차트 최하단에 붙음. 최소 160px)
         (템플릿: -/= 띠의 이름과 기간 문구("8M (2/15 ~ 10/15)")를 같은 중심 x 에 가운데 정렬. 마일스톤 라벨을 피해 둘 다 들어갈 수 있는 가장 가운데 자리를 찾음)
         (템플릿: 우측 상단 테마 버튼 이름을 영어로 - 자동/밝게/어둡게 -> Auto/Light/Dark)
  0.26.0 템플릿 0.26.0 필요. Notion 소스가 각 행의 페이지 ID 를 'ID' 열로 채움(relation 속성 연결용)
         (의존성 선 가독성: 기본 1.75px·불투명도 80%(draw.io/PowerPoint 도 동일)로 가늘게, 막대·마일스톤·선에 마우스를 올리면 연결된 선만 3px·100%로 강조하고 나머지는 흐리게)
         (의존성 선: 점선, 화면·draw.io·PowerPoint 모두 맨 위(z-order 최상위), 양 끝에 곧은 구간을 두고 세로 거리에 따라 S 곡률을 키움)
         (선행/후행 열 이름: Predecessors(선행, 이 행이 시작하려면 먼저 끝나야 하는 행)·Successors(후행, 자동 반영). 예전 이름 Dependencies 도 계속 인식.
          의존성 선은 빨간색 2.5px S자 곡선, 범례·draw.io·PowerPoint 동일)
         (Notion 소스: 각 행의 페이지 ID 를 'ID' 열로 채움 - relation 속성(Dependencies)이 상대 행을 가리킬 수 있게 함)
         (템플릿: Dependencies 열(선행 행 ID 목록)을 선행 종료 -> 후행 시작 화살표로 표시, 꺾은선 경로·범례·draw.io/PowerPoint 반영,
          선행보다 먼저 시작하는 일정 불일치와 순환 의존성은 정합성 경고)
         (템플릿: 막대 색 3가지 -> 10가지. 청록·주황·하늘·빨강·보라·초록·파랑·올리브·자홍·황금, 밝은/어두운 테마 각각 검증
          (이웃한 색 CVD ΔE≥8, 일반 시야 ΔE≥15, 배경 대비 3:1 이상, 글자 대비 4.5:1 이상), 한 lane 안에서 순서대로 돌려 씀)
         (템플릿: 마일스톤 줄의 띠가 겹치면 Shape(-/=)로 명시한 기간이 자동 판정 띠보다 우선)
         (템플릿: 줄바꿈이 있는 마일스톤 이름을 도형 오른쪽이 아닌 위쪽 가운데에 여러 줄로 표시 - 추가된 줄 수만큼 lane 위쪽 높이를 늘림)
         (템플릿: Name 이 -/= 인 선과 마일스톤 줄의 띠를 L1 Color 로 칠함 - 배경과 대비가 낮으면 자동 보정, 띠 안 글자색은 칠한 색에 맞춰 흰/검 자동,
          Status 색이 있으면 그쪽 우선, 행의 Color 가 있으면 띠는 그 색 우선)
  0.25.0 템플릿 0.25.0 필요 (변환 로직 변경 없음)
         (템플릿: 계층 경계 구분선 - L1 그룹 사이는 굵고 진하게(2px), L2 사이는 일반 선보다 진하게, 왼쪽 패널·draw.io·PowerPoint 동일)
         (템플릿: Font Size 값 해석 변경 - 부호 없는 숫자는 절대값(px), +1/-1 처럼 부호가 있으면 기본 12 대비 증감(8~20).
          Figure Scale(예전 이름 Figure Size, 계속 인식): 대상마다 기본 크기가 달라 배율 0.5~2 방식 유지, 마일스톤·막대·-/= 선·띠에 적용)
         (템플릿: draw.io/PowerPoint 내보내기가 지금 보는 화면의 테마(밝게/어둡게/자동)를 따름 - 색을 CSS 토큰에서 읽고,
          draw.io 의 어두운 화면 자동 색 반전은 adaptiveColors=none 으로 끔)
         (템플릿: draw.io 아이콘을 공식 주황색으로, draw.io/PowerPoint 내보내기의 겹침 순서를 화면과 같게 -
          격자·세로선·Today·의존성 < 트랙별 선·띠 < 막대·기간문구 < 마일스톤 이름·도형·날짜 < 실적 막대 < 세로선 라벨)
         (템플릿: 세로선 라벨이 첫 행 바로 위에 놓여 헤더에 가려지던 문제 수정 - 필터로 첫 행이 되면 위쪽 여백을 둠)
         (템플릿: PowerPoint 내보내기 - draw.io 와 같은 좌표·색으로 편집 가능한 .pptx 생성, 외부 라이브러리 없이 ZIP 직접 작성,
          저장 위치 선택 창(Chrome/Edge: showSaveFilePicker, 그 외: 일반 다운로드))
  0.24.0 템플릿 0.24.0 필요. 'L1 Color' 열 인식 (CSS 색 이름 또는 #hex, 같은 L1 의 아무 행에 한 번)
         (템플릿: L1 Color 로 왼쪽 패널 그룹 색 지정 - L1 100%, L2 60%, L3 30%, L4 15%, L5 0% 로 배경과 섞어 연하게,
          글자색은 배경 밝기에 따라 흰/검 자동, 테마 전환 시 재계산, draw.io 내보내기에도 반영.
          겹침 배치: 마일스톤과 -/= 선은 항상 맨 위 트랙, 일반 막대는 그 아래로 겹치지 않게 쌓음.
          마일스톤 줄 '띠': Shape 가 =(14px 띠 안에 이름) / -(6px 선 위에 이름) 인 기간, 또는 안쪽 마일스톤이 모두
          시작·종료일 ±3일 안에 있는 기간은 마일스톤 줄에 함께 그림. 기간 문구(굵은 기간 + (시작 ~ 종료))는
          마일스톤 날짜 라벨 줄에서 라벨을 피한 빈 자리에 표시, 자리가 없으면 툴팁만)
  0.23.0 템플릿 0.23.0 필요 (변환 로직 변경 없음)
         (템플릿: 필터를 Confluence Table Filter 식 'L1 Filter' 다중 선택(칩 + 드롭다운 + 입력 검색)으로 변경,
          '일정 없는 행 표시'·행 수 표시 제거, Zoom 컨트롤을 차트 오른쪽 위에 고정)
  0.22.2 템플릿 0.22.2 필요 (변환 로직 변경 없음)
         (템플릿: 최하위 레벨을 포함한 모든 셀에 접기 버튼 - 접으면 요약 행으로 표시)
  0.22.1 템플릿 0.22.1 필요 (변환 로직 변경 없음)
         (템플릿: 같은 상위 경로(L1, L1/L2 …)의 행이 DB 에서 떨어져 있어도 처음 나온 자리로 모아 계층 병합 셀이 하나로 이어지게 함)
  0.22.0 템플릿 0.22.0 필요. 셀 안 줄바꿈(soft enter)을 공백으로 바꾸지 않고 따옴표로 감싸 보존
         (템플릿: Level/Name 의 줄바꿈을 왼쪽 셀·막대·마일스톤 이름·draw.io 에 그대로 여러 줄로 표시,
          글자 폭 계산은 가장 긴 줄 기준)
  0.21.1 템플릿 0.21.1 필요 (변환 로직 변경 없음)
         (템플릿: -/= 선과 모든 마일스톤은 lane 세로 중앙(센터 트랙)에 고정, 겹치는 막대만 센터 위/아래로 번갈아 배치)
  0.21.0 템플릿 0.21.0 필요 (변환 로직 변경 없음)
         (템플릿: 같은 lane 에서 기간(막대+기간 라벨, 마일스톤+이름)이 겹치면 위아래 트랙으로 나눠 배치,
          행 높이는 트랙 수만큼 늘어남. -/= 선은 트랙 0 에 깔림. draw.io 내보내기 동일)
  0.20.1 템플릿 0.20.1 필요 (변환 로직 변경 없음)
         (템플릿: 커서 날짜 툴팁에 요일 표시 - 26-12-31 (Thu))
  0.20.0 템플릿 0.20.0 필요. 기본 소스를 Notion DB "APCU Master Schedule"로 지정(인자 생략 시 사용)
         Notion DB 행을 '순서'(number) 속성으로 정렬(없으면 생성 시각순). '순서' 열은 알려진 열로 등록
         (템플릿: Shape 열에 문자 표기 외에 실제 도형 글리프(○●□■◇◆▲△▼▽│ 등)도 인식)
         Notion URL 의 ?v=<뷰 ID> 를 DB ID 로 잘못 잡던 문제 수정 (쿼리스트링 제외하고 경로에서 ID 추출)
  0.19.2 템플릿 0.19.2 필요 (변환 로직 변경 없음)
         (템플릿: 가로 스크롤 중에도 헤더의 연도 글자가 보이도록 연도 셀 안에서 sticky 로 고정,
          우측 상단 "convert into" -> "export to")
  0.19.1 템플릿 0.19.1 필요 (변환 로직 변경 없음)
         (템플릿: Zoom 기본값을 한 단계 올림 - 6단계 중 세 번째(2.2px/일))
  0.19.0 템플릿 0.19.0 필요 (변환 로직 변경 없음)
         (템플릿: 막대 이름이 막대보다 길면 글자 크기를 자동으로 줄여 표시(최소 9px), 그보다 작아져야 하면 9px로 두고 … 처리.
          draw.io 내보내기 동일)
  0.18.3 템플릿 0.18.3 필요 (변환 로직 변경 없음)
         (템플릿: Zoom 기본값 2단계(1.6px/일), 처음 열 때 오늘이 가로 중앙에 오도록 스크롤)
  0.18.2 템플릿 0.18.2 필요 (변환 로직 변경 없음)
         (템플릿: 확대 후 가로 스크롤 시 왼쪽 패널이 풀리던 문제 수정(#inner 폭을 콘텐츠 전체로),
          Zoom 범위를 1~4 px/일로 줄이고 6등분(1, 1.6, 2.2, 2.8, 3.4, 4), 기본 2.8)
  0.18.1 템플릿 0.18.1 필요 (변환 로직 변경 없음)
         (템플릿: 세로선을 테마별 하이라이트 색(--hl, 밝음 #7e22ce / 어두움 #d8b4fe)으로, 라벨은 선 꼭대기 위로 올리고 Name 볼드)
  0.18.0 템플릿 0.18.0 필요 (요약에 세로선 개수 표시)
         (템플릿: Shape "|" 마일스톤은 같은 그룹(L1~Ln 경로가 같은 모든 행)에 걸친 세로선으로 표시하고
          상단에 "Name 월/일" 라벨, 별도 행은 만들지 않음. draw.io 내보내기 지원)
  0.17.2 템플릿 0.17.2 필요 (변환 로직 변경 없음)
         (템플릿: Zoom 슬라이더의 눈금·커스텀 스타일 제거(기본 슬라이더로 복귀), 단계를 12 -> 6단계(1~6)로 축소)
  0.17.1 템플릿 0.17.1 필요 (변환 로직 변경 없음)
         (템플릿: "확대" -> "Zoom", 슬라이더에 눈금 표시, 슬라이더 오른쪽에 -/+ 버튼(보이는 영역 중앙 기준, 끝에서는 비활성))
  0.17.0 템플릿 0.17.0 필요 (변환 로직 변경 없음)
         (템플릿: 처음 열 때 Level 3 이상 그룹(하위 레벨이 있는 것)을 자동으로 접힌 상태로 시작.
          AUTO_COLLAPSE_FROM 상수로 시작 레벨 조정)
  0.16.1 템플릿 0.16.1 필요 (변환 로직 변경 없음)
         (템플릿: 원·네모·삼각형 마일스톤 기본 크기 18px -> 17px(세로 기준), Figure Size 열에 값이 있을 때만 배율 적용,
          마름모는 대각선 17px 기준. draw.io 내보내기 동일)
  0.16.0 템플릿 0.16.0 필요 (변환 로직 변경 없음)
         (템플릿: Shape 에 ^ 가 있으면 위쪽, v/V 가 있으면 아래쪽 삼각형 마일스톤(세로 18px) 표시. draw.io 내보내기도 지원)
  0.15.2 템플릿 0.15.2 필요 (변환 로직 변경 없음)
         (템플릿: Source Data / 정합성 경고의 펼치기 영역을 글자 폭으로 제한해 멀리서 눌리는 문제 수정)
  0.15.1 템플릿 0.15.1 필요 (변환 로직 변경 없음)
         (템플릿: 원·네모 마일스톤을 12px -> 18px로 키움(마름모 대각선 ≈17px에 맞춤, 중심선 동일). draw.io 내보내기도 동일 크기)
  0.15.0 템플릿 0.15.0 필요 (변환 로직 변경 없음)
         (템플릿: 우측 상단 "convert into [draw.io] [PowerPoint]" 버튼 그룹.
          draw.io - 화면에 그려진 상태를 draw.io 도형(mxGraphModel XML)으로 클립보드에 복사하고
          app.diagrams.net 을 그 도형이 로드된 채로 염 (공식 로고 사용). PowerPoint 는 자리만(비활성))
  0.14.0 템플릿 0.14.0 필요 (변환 로직 변경 없음)
         (템플릿: 차트 위 커서 위치의 날짜를 YY-MM-DD 툴팁과 세로 점선으로 표시,
          하위 레벨 값이 있으면 행이 하나인 그룹도 접기 가능,
          열 너비 초기값을 각 레벨의 가장 긴 텍스트에 맞춰 자동 계산(드래그 조절·더블클릭 초기화는 유지))
  0.13.2 템플릿 0.13.2 필요 (변환 로직 변경 없음)
         (템플릿: 기간 막대 아래 날짜를 "**5.5M** (5/15 ~ 10/31)" 형태로 표시(30일 이하는 "18D" 일수, 그 이상은 0.5개월 단위 반올림, 기간은 볼드),
          계획 막대·범례 경계선은 1px 유지, 마일스톤·요약 막대만 1.5px)
  0.13.1 템플릿 0.13.1 필요 (변환 로직 변경 없음)
         (템플릿: 막대·마일스톤·범례 경계선 색을 테마별로 지정(--bd: 밝음 #2a3340, 어두움 #d5dbe4), 두께 1px -> 1.5px)
  0.13.0 템플릿 0.13.0 필요. --theme system|light|dark 로 결과물 기본 테마 지정
         (템플릿: 우측 상단 자동/밝게/어둡게 테마 전환 버튼, 선택은 브라우저(localStorage)에 기억.
          ? 버튼을 페이지 최상단 우측으로 이동, 1.5배 확대)
  0.12.1 템플릿 0.12.0 필요 (변환 로직 변경 없음)
         (템플릿: 차트 우측 상단 ? 버튼으로 단축키 도움말, 차트 포커스 시
          Alt/Option+휠 = 시간축 확대/축소(마우스 위치 기준), T = 오늘로 이동, ? = 도움말)
  0.12.0 템플릿 0.11.0 필요. L4, L5 열 인식, 요약에 사용 깊이 표시
         (템플릿: 레벨 L1~L5 입력 지원, 실제 값이 있는 최대 깊이까지만 열 표시(데이터 추가 시 자동 확장),
          접힌 그룹의 하위 레벨 셀을 병합하지 않고 "…"로 표시해 접기/펼치기 버튼 위치 고정)
  0.11.2 템플릿 0.10.2 필요 (변환 로직 변경 없음)
         (템플릿: 왼쪽 헤더의 L1/L2/L3 글자 삭제, 필터 라벨 "L1" -> "필터",
          열 너비 드래그 핸들을 헤더뿐 아니라 본문 셀 경계 전체 높이로 확장)
  0.11.1 템플릿 0.10.1 필요 (변환 로직 변경 없음)
         (템플릿: L1 선택·확대·일정 없는 행 표시 컨트롤을 정합성 경고 아래(차트 바로 위)로 이동,
          열 너비 드래그 안내 문구 삭제)
  0.11.0 소스 플러그인 구조로 재편 (gantt/ 패키지). 입력을 소스 스펙 하나로 통일
         Notion 데이터베이스 읽기 지원 (속성 -> 문자열), 페이지에 표가 없으면 child_database 사용
         Google Spreadsheet / MS Word 소스 자리 마련 (미구현 안내)
         필수 열(L1, Start Date, Finish Date; 예전 이름 End Date 도 인식) 누락 시 오류, 모르는 열은 안내
         notion_to_gantt.py -> make_gantt.py 로 이름 변경 (--page-id 는 호환용으로 유지)
  0.10.0 템플릿 0.10.0 필요 (변환 로직 변경 없음)
         템플릿을 template/ 폴더로 이동, 결과물 기본 경로를 out/gantt.html로 변경(폴더 자동 생성)
         (템플릿: L1/L2/L3 열 너비를 헤더 경계 드래그로 조절(더블클릭 초기화),
          "데이터 입력" -> "Source Data", 차트 외곽선과 월 행 하단을 굵은 경계선으로 표시)
  0.9.0  템플릿 0.9.0 필요 (변환 로직 변경 없음)
         (템플릿: 기간이 겹치는 행은 의도된 입력으로 보고 겹침 경고 제거, 샘플 데이터를 최신 Notion 표로 갱신)
  0.8.0  템플릿 0.8.0 필요 (변환 로직 변경 없음)
         (템플릿: L1/L2 병합 셀 우측 상단의 작은 +/- 버튼으로 그룹 접기/펼치기,
          접힌 그룹은 요약 행(전체 기간 막대 + 마일스톤 + 행 개수)으로 표시,
          왼쪽 헤더 우측 상단 ⇕ 버튼으로 L1 전체 접기/펼치기)
  0.7.0  템플릿 0.7.0 필요 (변환 로직 변경 없음, 입력 열 Color 선택 지원)
         (템플릿: 마일스톤 도형과 기간 막대에 검은 얇은 경계선(-/= 선 제외),
          기간 막대는 기본 3색 순환으로 이어진 구간 구분, Color 열(#hex 또는 색 이름)로 개별 지정 가능)
  0.6.0  존재하지 않는 날짜(예: 2026-11-31)는 가장 가까운 전날(월말)로 보정된다는 안내 출력, 템플릿 0.6.0 필요
         (템플릿: 존재하지 않는 날짜를 월말로 보정해서 그리고, 경고 목록에 보정 내용 표시)
  0.5.0  템플릿 0.5.0 필요
         (템플릿: 시간축 헤더를 2행으로 분리 - 위 행은 연도(병합), 아래 행은 월만 표시,
          연도 경계는 헤더와 본문 전체에 걸친 굵은 선으로 표시)
  0.4.0  요약 출력을 "행 N개 -> lane M개 (마일스톤 K개)"로 변경, 템플릿 0.4.0 필요
         (템플릿: L1~L3 경로가 같은 항목(막대+마일스톤)은 모두 한 행에 표시,
          L3 등 하위 레벨이 비면 상위 레벨 셀과 가로 병합)
  0.3.0  템플릿 버전 확인(구버전 템플릿이면 경고)
         (템플릿: Name이 - 인 행은 얇은 막대, = 인 행은 두꺼운 막대만 표시. 이름/날짜 글자 없음)
  0.2.0  변환 시 마일스톤 개수와 lane(같은 L1~L3 경로) 개수 요약 출력, --version 추가
         (템플릿: 마일스톤을 최대 깊이 레벨 기준 한 lane에 표시)
  0.1.0  최초 버전 (CSV/TSV, Notion API 입력, 존재하지 않는 날짜 경고)
"""
import argparse
import os
import sys
from pathlib import Path

from gantt import __version__
from gantt.build import TEMPLATE_VERSION, THEMES, build
from gantt.holidays import fetch as fetch_holidays
from gantt.checks import check_columns, summarize, warn_bad_dates
from gantt.sources import SourceError, describe, resolve

HERE = Path(__file__).resolve().parent
# 시험용 파일(gantt_master_pro_test.html)이 읽는 Notion 데이터베이스 "APCU Master Schedule"
DEFAULT_SOURCE = "notion:418086dcd073805eaf83e15dcaddbbbf"
TEST_DB_URL = "https://app.notion.com/p/418086dcd073805eaf83e15dcaddbbbf"  # 시험용 파일(gantt_master_pro_test.html)의 DB URL 칸에 미리 채우는 값


def emit_confluence(template, pro_html, theme, hol):
    """Confluence 용 읽기 전용 뷰어 out/gantt_master_confluence.html 도 만든다. 편집·저장·DB 선택 코드는 숨기는 것이 아니라 빼서 만든다
    (confluence/viewer.py). 페이지 ID·주소·토큰은 들어가지 않는다: 데이터 주소(GANTT_CONF)는 임베드 코드(confluence/confluence_embed.html)가 넣어 준다."""
    from confluence import viewer
    out = Path(pro_html).with_name("gantt_master_confluence.html")
    try:
        build(None, template, out, theme=theme, holidays=hol, transform=viewer.make_viewer)
    except ValueError as e:
        print(f"[경고] Confluence 용 뷰어를 만들지 못했습니다: {e}", file=sys.stderr)
        return
    print(f"완료: {out} (Confluence 뷰어: 편집·저장·DB 선택 코드 없음, 설정·주소 없음, {out.stat().st_size // 1024}KB)")
    txt = out.with_suffix(".txt")  # 회사에서 .html 첨부가 막힐 때 우회용: 내용은 같고 확장자만 다르다
    txt.write_bytes(out.read_bytes())
    print(f"완료: {txt} (위와 같은 내용, 확장자만 .txt)")


def main():
    ap = argparse.ArgumentParser(
        description="표 형태의 일정 데이터를 Gantt HTML로 변환",
        epilog="입력 형식:\n" + describe(), formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("source", nargs="?", help="소스 스펙 (파일 경로 .csv/.tsv/.xlsx[#시트], notion:<id>, gsheet:<id>). 생략하면 gantt_master_pro.html 은 데이터 없음(내장 예시), NOTION_TOKEN 이 있으면 gantt_master_pro_test.html 은 Notion DB")
    ap.add_argument("--page-id", help="(호환용) notion:<id> 와 같음")
    ap.add_argument("--token", default=os.environ.get("NOTION_TOKEN"), help="Notion 통합 토큰 (기본: $NOTION_TOKEN)")
    ap.add_argument("--template", default=str(HERE / "template" / "gantt_master.html"))
    ap.add_argument("-o", "--output", default=str(HERE / "out" / "gantt_master_pro.html"))
    ap.add_argument("--theme", choices=THEMES, default="system",
                    help="결과물 기본 테마 (system: OS 설정 따름). 화면의 자동/밝게/어둡게 버튼으로 바꿀 수 있음")
    ap.add_argument("--list-sources", action="store_true", help="사용 가능한 소스 목록")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__} (템플릿 {TEMPLATE_VERSION})")
    ap.add_argument("--no-holidays", action="store_true", help="구글 캘린더 '대한민국의 휴일' 공휴일을 받아 내장하지 않음 (기본: 빌드 때 받아 넣음)")
    args = ap.parse_args()

    if args.list_sources:
        print(describe())
        return
    hol = {} if args.no_holidays or args.list_sources else fetch_holidays()  # 구글 캘린더 '대한민국의 휴일' (빌드 시점)
    if hol:
        print(f"[안내] 공휴일 {len(hol)}일 내장 ({min(hol)} ~ {max(hol)}, 구글 캘린더 '대한민국의 휴일')")

    def emit(table, output, **kw):
        check_columns(table)
        warn_bad_dates(table)
        summarize(table)
        out = build(table, args.template, output, theme=args.theme, holidays=hol, **kw)
        print(f"완료: {out} (출처: {table.origin}, 데이터 {len(table.rows)}행)")

    spec = args.source or (f"notion:{args.page_id}" if args.page_id else "")
    if spec:  # 소스를 직접 지정: 그 데이터로 한 파일만 만든다 (URL·토큰 없음)
        try:
            emit(resolve(spec, {"token": args.token}).fetch(), args.output)
        except (SourceError, ValueError) as e:
            sys.exit(f"오류: {e}")
        return
    # 소스 생략: 배포용 gantt_master_pro.html 은 Notion 을 읽지 않고 데이터 없이 만든다 (열면 템플릿 내장 예시가 오늘 날짜 기준으로 표시됨. URL·토큰·일정 내용 없음).
    # 토큰이 있으면(환경변수 NOTION_TOKEN 또는 --token) Notion DB 데이터를 담고 DB URL 이 채워진 시험용 <이름>_test.html 도 만든다.
    out = build(None, args.template, args.output, theme=args.theme, holidays=hol)
    print(f"완료: {out} (데이터 없음: 열면 내장 예시가 오늘 날짜 기준으로 표시됨)")
    emit_confluence(args.template, out, args.theme, hol)
    if args.token:
        o = Path(args.output)
        try:
            table = resolve(DEFAULT_SOURCE, {"token": args.token}).fetch()
        except (SourceError, ValueError) as e:
            sys.exit(f"오류: {e}")
        emit(table, o.with_name(f"{o.stem}_test{o.suffix}"), notion_token=args.token, db_url=TEST_DB_URL)
    else:
        print("[안내] NOTION_TOKEN 이 없어 시험용 파일(gantt_master_pro_test.html)은 만들지 않았습니다.", file=sys.stderr)


if __name__ == "__main__":
    main()
