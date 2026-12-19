"""표 형태의 일정 데이터를 여러 소스에서 읽어 Gantt HTML로 만드는 패키지.

흐름:  sources.resolve(spec) -> Source.fetch() -> Table -> checks -> build.build(Table, template, out)
"""
__version__ = "0.46.10"
