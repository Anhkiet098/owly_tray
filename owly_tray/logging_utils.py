"""Rolling in-memory and file logger for Owly Tray."""

from __future__ import annotations

import collections
import threading
import time
from typing import Callable, Deque, List, Optional

from .paths import CACHE_DIR, LOG_FILE

MAX_LOG_BYTES = 1_000_000


class LogStore:
    def __init__(self, max_lines: int = 600) -> None:
        self._lock = threading.Lock()
        self._entries: Deque[str] = collections.deque(maxlen=max_lines)
        self._listeners: List[Callable[[str], None]] = []
        self._init_file()

    def _init_file(self) -> None:
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            if LOG_FILE.exists() and LOG_FILE.stat().st_size > MAX_LOG_BYTES:
                LOG_FILE.write_text("", encoding="utf-8")
        except Exception:
            pass

    def add_listener(self, cb: Callable[[str], None]) -> None:
        with self._lock:
            self._listeners.append(cb)

    def remove_listener(self, cb: Callable[[str], None]) -> None:
        with self._lock:
            try:
                self._listeners.remove(cb)
            except ValueError:
                pass

    def append(self, message: str) -> str:
        ts = time.strftime("%H:%M:%S")
        entry = f"[{ts}] {message.rstrip()}"
        with self._lock:
            self._entries.append(entry)
            listeners = list(self._listeners)
        try:
            with open(LOG_FILE, "a", encoding="utf-8") as fh:
                fh.write(f"{time.strftime('%Y-%m-%d')} {entry}\n")
        except Exception:
            pass
        for cb in listeners:
            try:
                cb(entry)
            except Exception:
                pass
        return entry

    def snapshot(self) -> List[str]:
        with self._lock:
            return list(self._entries)

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()
        try:
            LOG_FILE.write_text("", encoding="utf-8")
        except Exception:
            pass
