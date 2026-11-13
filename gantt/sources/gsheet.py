"""Google Spreadsheet 소스 (예정).

spec 형식(예정)
  gsheet:<spreadsheet-id>[#<시트 이름>]
  docs.google.com/spreadsheets/d/<id>/... URL

구현 계획
  - 인증: 서비스 계정 JSON(--gsheet-credentials 또는 $GOOGLE_APPLICATION_CREDENTIALS)
  - 읽기: Sheets API values.get("<시트>!A:Z") → 첫 행을 헤더로 Table 생성
  - 의존성 없이 하려면 OAuth2 JWT를 직접 만들어 urllib로 호출(gsheet 전용 토큰 발급 함수 추가)
  - 공개 시트라면 export?format=csv URL을 FileSource 로직으로 읽는 경로도 가능
"""
from .base import Source, SourceError


class GoogleSheetSource(Source):
    name = "gsheet"
    prefix = "gsheet"
    help = "gsheet:<spreadsheet-id>[#시트]  (예정)"

    @classmethod
    def accepts(cls, spec):
        return super().accepts(spec) or "docs.google.com/spreadsheets" in spec

    def fetch(self):
        raise SourceError("Google Spreadsheet 소스는 아직 구현되지 않았습니다. "
                          "임시로 시트를 CSV로 내려받아 파일로 지정하세요.")
