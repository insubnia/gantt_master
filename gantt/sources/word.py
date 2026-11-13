"""MS365 Word 문서 소스 (예정).

spec 형식(예정)
  word:<경로.docx>              로컬 .docx 의 첫 번째 표
  word:<SharePoint/OneDrive URL> Microsoft Graph 로 내려받은 뒤 동일 처리

구현 계획
  - .docx 는 zip 안의 word/document.xml 이므로 zipfile + xml.etree 로 의존성 없이 <w:tbl> 파싱 가능
    (행 <w:tr>, 셀 <w:tc>, 텍스트 <w:t>; 병합 셀 <w:gridSpan>/<w:vMerge> 는 빈 칸으로 채움)
  - 표가 여러 개면 #<n> 으로 선택: word:report.docx#2
  - MS365(SharePoint) 는 Graph API /drives/{id}/items/{id}/content 로 내려받기 (--ms-token)
"""
from .base import Source, SourceError


class WordSource(Source):
    name = "word"
    prefix = "word"
    help = "word:<경로.docx|SharePoint URL>[#표번호]  (예정)"

    @classmethod
    def accepts(cls, spec):
        return super().accepts(spec) or spec.lower().endswith(".docx")

    def fetch(self):
        raise SourceError("MS Word 소스는 아직 구현되지 않았습니다. "
                          "임시로 표를 복사해 .tsv로 저장한 뒤 파일로 지정하세요.")
