"""데이터 소스 공통 인터페이스.

새 소스를 추가하려면:
  1. 이 모듈의 Source를 상속한 클래스를 gantt/sources/<name>.py 에 만든다.
  2. name / prefix / help 를 채우고, accepts()와 fetch()를 구현한다.
     - accepts(spec): 이 소스가 처리할 입력인지 (접두어, URL 패턴, 확장자 등)
     - fetch(): Table 반환. 열 이름은 가능하면 table.KNOWN_COLUMNS 를 그대로 쓴다.
  3. gantt/sources/__init__.py 의 SOURCES 목록에 등록한다 (앞에 있을수록 우선).

spec 은 명령줄의 첫 인자 하나다. 예: "schedule.tsv", "notion:415086dc...", "gsheet:1AbC..."
접두어 형식은 "<prefix>:<rest>" 이며 strip_prefix()로 rest를 얻는다.
인증 정보(토큰 등)는 생성자의 opts(dict)로 받는다. 명령줄 옵션과 환경변수가 여기에 모인다.
"""


class SourceError(Exception):
    """사용자에게 그대로 보여줄 수 있는 소스 오류."""


class Source:
    name = ""     # 소스 식별자 (--list-sources 에 표시)
    prefix = ""   # spec 접두어. 비어 있으면 accepts()가 전적으로 판단
    help = ""     # 한 줄 설명

    def __init__(self, spec, opts):
        self.spec = spec
        self.opts = opts or {}

    @classmethod
    def accepts(cls, spec):
        return bool(cls.prefix) and spec.lower().startswith(cls.prefix + ":")

    @classmethod
    def strip_prefix(cls, spec):
        return spec[len(cls.prefix) + 1:] if cls.prefix and spec.lower().startswith(cls.prefix + ":") else spec

    def fetch(self):
        raise NotImplementedError
