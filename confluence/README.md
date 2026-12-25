# Confluence 자동화

구글 시트(Apps Script) → 내 PC(`sync.py`, 주기 실행) → Confluence 페이지 첨부 → 뷰어(HTML 매크로)

## 설정 (한 번)
1. `confluence.config.example.json` 을 복사해 `.example` 을 지운다 → `confluence.config.json`, 값을 채운다 (`chmod 600` 권장).
   - `apps_script_url`, `apps_script_token`: Apps Script 웹 앱 주소와 스크립트 속성의 토큰 값(공통 값. 대상마다 다르게 하려면 아래 대상 항목 안에 같은 이름으로 쓴다)
   - `confluence_targets`: 올릴 Confluence 페이지 목록(개수 제한 없음). 항목마다 `page_url`(페이지 주소)과 `token`(개인 액세스 토큰)이 **한 쌍**이라 도메인이 달라 토큰이 달라도 된다. 선택 항목: `apps_script_url`·`apps_script_token`(그 대상에게 올릴 데이터의 출처, 없으면 위 공통 값. 토큰만 다르게 해도 되며 **같은 주소·토큰이면 데이터는 한 번만 받는다**), `name`(로그에 표시할 이름), `viewer_name`·`data_name`(그 대상만 다른 파일 이름), `page_id`·`context_path`·`ca_bundle`. 한 곳만 쓰면 항목 하나만 둔다
   - 예전 형식(`confluence_page_url`, `confluence_token` 한 쌍)도 그대로 읽힌다(대상 1개)
   - `proxy`(공통 하나): 요청마다 접속 주소로 내부망/외부망을 판별해 **외부망일 때만 프록시**, 내부망은 직접 접속한다. 판별은 주소의 IP 가 사설·루프백 대역이면 내부망, `internal_domains`(도메인 접미사 목록)에 맞아도 내부망, 이름을 못 풀면 외부망. 그 경로가 실패하면(연결 실패·시간 초과·407/502/503/504, Apps Script 가 JSON 대신 차단 페이지를 줄 때) **반대 경로로 한 번 더** 시도하고, 성공한 경로는 그 실행 동안 기억한다(`proxy_fallback: false` 로 끔). 올리기(POST)가 시간 초과면 중복 업로드를 피하려고 다시 보내지 않는다. `proxy` 가 비면 환경변수 `HTTPS_PROXY`, 그것도 없으면 모두 직접 접속. 예전처럼 대상 안에 `proxy` 를 쓰면 경고를 내고(공통이 비어 있으면) 공통 값으로 옮겨 쓴다
2. `python3 make_gantt.py` → `out/gantt_master_pro.html`(Pro)과 `out/gantt_master_confluence.html`(뷰어, 설정·주소 없음, git 제외) 생성. 뷰어는 편집·저장·DB 선택·파일 접근·Notion·구글 시트 코드를 숨긴 것이 아니라 **빼고** 만든다(약 200KB)
3. `python3 confluence/sync.py --check` 로 접속 확인 (대상마다 결과와 경로 — 내부망/외부망 판별, 직접/프록시, fallback 여부 — 가 나온다)
4. `python3 confluence/sync.py` → `schedule.json` 과 뷰어를 **모든 대상** 페이지의 첨부로 올림. 한 대상이 실패해도 나머지는 계속하고 종료 코드는 1. 특정 대상만: `--only 2`
5. Confluence 페이지에 HTML 매크로를 넣고 `confluence_embed.html` 내용을 붙여 넣는다
6. 주기 실행(macOS launchd · Windows 작업 스케줄러 · Linux crontab 자동 선택): `python3 confluence/install_schedule.py --minutes 5` (해제: `--uninstall`)

## 안전
- 토큰·주소는 `confluence.config.json` 에만 있다 (git 제외). HTML·로그·출력에는 찍지 않는다.
- 뷰어 HTML 에는 페이지 ID·주소·토큰이 없다. 데이터 경로는 임베드 코드가 페이지에서 알아내 뷰어에 넣어 준다(같은 뷰어를 어느 페이지에나 쓸 수 있음).
- Apps Script 가 오류·빈 데이터를 주면 기존 첨부를 덮어쓰지 않는다. 행 내용이 같으면 올리지 않는다.
- Confluence 페이지를 볼 수 있는 사람은 `schedule.json` 을 받을 수 있다. 공개 범위에 맞는 페이지에 올릴 것.
- 대상마다 올린 내용을 따로 기억한다(`.state/`, 주소는 해시로만 저장). 한 대상이 실패하면 다음 실행에서 그 대상만 다시 올린다.
- 뷰어 파일 이름이 대상마다 다른 경우: 올리기 전에 각 페이지의 HTML 매크로(임베드 코드)에서 `VIEWER = '…'` 이름을 읽어, 설정의 `viewer_name` 과 다르면 그 대상은 뷰어를 올리지 않고 `schedule.json` 만 올린다. 임베드 코드를 못 찾으면(또는 페이지 본문을 읽지 못하면) 뷰어도 올린다.
