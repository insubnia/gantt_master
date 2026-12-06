# Confluence 자동화

구글 시트(Apps Script) → 내 PC(`sync.py`, 주기 실행) → Confluence 페이지 첨부 → 뷰어(HTML 매크로)

## 설정 (한 번)
1. `confluence.config.example.json` 을 복사해 `.example` 을 지운다 → `confluence.config.json`, 값을 채운다 (`chmod 600` 권장).
   - `apps_script_url`, `apps_script_token`: Apps Script 웹 앱 주소와 스크립트 속성 `TOKEN` 값
   - `confluence_page_url`, `confluence_token`: 뷰어를 올릴 페이지 주소와 개인 액세스 토큰
2. `python3 make_gantt.py` → `out/gantt_master_pro.html`(Pro)과 `out/gantt_master_confluence.html`(뷰어, 설정·주소 없음, git 제외) 생성. 뷰어는 편집·저장·DB 선택·파일 접근·Notion·구글 시트 코드를 숨긴 것이 아니라 **빼고** 만든다(약 200KB)
3. `python3 automation/sync.py --check` 로 접속 확인
4. `python3 automation/sync.py` → `schedule.json` 과 뷰어를 페이지 첨부로 올림
5. Confluence 페이지에 HTML 매크로를 넣고 `confluence_embed.html` 내용을 붙여 넣는다
6. 주기 실행: `python3 automation/install_launchd.py --minutes 5` (해제: `--uninstall`)

## 안전
- 토큰·주소는 `confluence.config.json` 에만 있다 (git 제외). HTML·로그·출력에는 찍지 않는다.
- 뷰어 HTML 에는 페이지 ID·주소·토큰이 없다. 데이터 경로는 임베드 코드가 페이지에서 알아내 뷰어에 넣어 준다(같은 뷰어를 어느 페이지에나 쓸 수 있음).
- Apps Script 가 오류·빈 데이터를 주면 기존 첨부를 덮어쓰지 않는다. 행 내용이 같으면 올리지 않는다.
- Confluence 페이지를 볼 수 있는 사람은 `schedule.json` 을 받을 수 있다. 공개 범위에 맞는 페이지에 올릴 것.
