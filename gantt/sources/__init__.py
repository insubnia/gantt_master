"""데이터 소스 레지스트리. 새 소스는 SOURCES에 추가하면 명령줄에서 바로 쓸 수 있다."""
from .base import Source, SourceError
from .file import FileSource
from .gsheet import GoogleSheetSource
from .notion import NotionSource
from .word import WordSource
from .xlsx import XlsxSource

# 앞에 있을수록 우선. 접두어가 명시된 spec은 어차피 하나만 맞는다.
SOURCES = [NotionSource, GoogleSheetSource, XlsxSource, WordSource, FileSource]


def resolve(spec, opts):
    """spec에 맞는 소스 인스턴스. 못 찾으면 SourceError."""
    for cls in SOURCES:
        if cls.accepts(spec):
            return cls(spec, opts)
    raise SourceError(
        f"입력을 해석하지 못했습니다: {spec}\n사용 가능한 형식:\n" + describe()
    )


def describe():
    return "\n".join(f"  {s.name:7s} {s.help}" for s in SOURCES)


__all__ = ["Source", "SourceError", "SOURCES", "resolve", "describe"]
