"""可选的本地状态：多方更新同一条通知时，跳过较早发起的更新。"""

import ctypes
import json
import msvcrt
import os
import shutil
import time
from collections.abc import Iterator
from contextlib import contextmanager
from ctypes import wintypes
from pathlib import Path

from .errors import NotifyError
from .identity import data_dir

MAX_AGE_SECONDS = 7 * 24 * 3600
LOCK_TIMEOUT_SECONDS = 10


def process_started() -> int:
    """当前进程的启动时间（FILETIME，单位 100 纳秒）。"""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    kernel32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    times = [wintypes.FILETIME() for _ in range(4)]
    if not kernel32.GetProcessTimes(kernel32.GetCurrentProcess(), *map(ctypes.byref, times)):
        raise ctypes.WinError(ctypes.get_last_error())
    return times[0].dwHighDateTime << 32 | times[0].dwLowDateTime


def exists(source: str, id: str) -> bool:
    return _path(source, id).is_file()


def load(source: str, id: str) -> int | None:
    """返回最近一次更新的发起时间；没有状态时返回 None。"""
    try:
        return int(json.loads(_path(source, id).read_text(encoding="utf-8"))["started"])
    except FileNotFoundError:
        return None
    except (ValueError, TypeError, KeyError) as error:
        raise NotifyError("state_corrupted", f"通知 {id} 的本地状态已损坏；可用 send 重新发布") from error


def save(source: str, id: str, started: int) -> None:
    path = _path(source, id)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps({"started": started}), encoding="utf-8")
    os.replace(temporary, path)


def delete(source: str, id: str) -> None:
    _path(source, id).unlink(missing_ok=True)


def delete_expired(source: str) -> None:
    for path in _directory(source).glob("*.json"):
        if time.time() - path.stat().st_mtime > MAX_AGE_SECONDS:
            path.unlink(missing_ok=True)


def delete_all(source: str) -> None:
    shutil.rmtree(_directory(source), ignore_errors=True)


@contextmanager
def lock(source: str) -> Iterator[None]:
    directory = _directory(source)
    directory.mkdir(parents=True, exist_ok=True)
    with open(directory / ".lock", "a+b") as file:
        deadline = time.monotonic() + LOCK_TIMEOUT_SECONDS
        while True:
            try:
                file.seek(0)
                msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                if time.monotonic() > deadline:
                    raise NotifyError("locked", "等待其他更新完成超时，请重试") from None
                time.sleep(0.02)
        try:
            yield
        finally:
            file.seek(0)
            msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)


def _directory(source: str) -> Path:
    return data_dir() / "state" / source


def _path(source: str, id: str) -> Path:
    return _directory(source) / f"{id}.json"
