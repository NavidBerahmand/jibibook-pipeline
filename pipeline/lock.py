"""One lock for the files several runs of a job share: index.json and report.tsv."""
import fcntl
import os
from contextlib import contextmanager
from pathlib import Path

from job import LIB

PATH = LIB / ".lock"


@contextmanager
def shared_files():
    PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(PATH, "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def write_atomic(path: Path, text: str) -> None:
    """Readers that take no lock see the old file or the new one, never half of it."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)
