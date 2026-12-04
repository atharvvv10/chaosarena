"""Keep interactive gate evaluations from overlapping across local processes."""
from __future__ import annotations

import errno
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

if os.name == "nt":
    import msvcrt
else:
    import fcntl


LOCK_FILE = Path(__file__).resolve().parents[1] / "ml" / ".evaluation.lock"


class EvaluationBusy(RuntimeError):
    """Another evaluation owns the local lab slot."""


@contextmanager
def evaluation_slot() -> Iterator[None]:
    # Keep this file in place so all contenders refer to the same inode.
    with LOCK_FILE.open("a+b") as handle:
        handle.seek(0)
        try:
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            if exc.errno not in (errno.EACCES, errno.EAGAIN):
                raise
            raise EvaluationBusy("Another gate evaluation is running. Try again when it finishes.") from exc
        # Closing the handle releases the OS lock, including after process exit.
        yield
