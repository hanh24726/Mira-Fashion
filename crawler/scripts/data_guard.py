"""Serialize cooperating data writers; OS releases the lock if a process stops."""
from contextlib import contextmanager
import os
from pathlib import Path
from shutil import copy2
from uuid import uuid4


def backup(path):
    if path.is_file():
        target = path.with_name(f"{path.name}.{uuid4().hex}.bak")
        copy2(path, target)
        print("Bản sao:", target)


@contextmanager
def writer(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    guard = path.with_name(path.name + ".lock")
    with guard.open("a+b") as stream:
        if os.name == "nt":
            import msvcrt
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
