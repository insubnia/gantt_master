"""CSV/TSV 파일 소스. Notion 표를 복사해 .tsv로 저장했거나 CSV로 export한 파일."""
import csv
import io
from pathlib import Path

from ..table import Table
from .base import Source, SourceError


class FileSource(Source):
    name = "file"
    prefix = "file"
    help = "CSV/TSV 파일 경로 (.csv .tsv .txt). 구분자는 첫 줄로 자동 판별"
    EXTS = (".csv", ".tsv", ".txt")

    @classmethod
    def accepts(cls, spec):
        return super().accepts(spec) or spec.lower().endswith(cls.EXTS)

    def fetch(self):
        path = Path(self.strip_prefix(self.spec))
        if not path.is_file():
            raise SourceError(f"파일이 없습니다: {path}")
        text = path.read_text(encoding="utf-8-sig")
        first = text.splitlines()[0] if text else ""
        delim = "\t" if "\t" in first else ","
        rows = list(csv.reader(io.StringIO(text), delimiter=delim))
        return Table.from_rows(rows, origin=str(path))
