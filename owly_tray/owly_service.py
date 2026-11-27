"""Backend controller wrapping the `owly` CLI (radio, receive, browse, send, doctor)."""

from __future__ import annotations

import collections
import os
import re
import shlex
import signal
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable, Deque, List, Optional, Tuple

from .config import parse_browse_line
from .i18n import t
from .logging_utils import LogStore

WANTS_TO_SEND_RE = re.compile(r'^"([^"]+)"(?:\s+\("([^"]+)"\))?\s+wants to send:$')
INCOMING_ITEM_RE = re.compile(r'^"([^"]+)"\s+\S+\s+\d+\s+bytes$')

CANCEL_ERROR_KEYWORDS = (
    "connection reset by peer",
    "os error 104",
    "broken pipe",
    "unexpected end of file",
    "unexpected eof",
    "close_notify",
    "was cancelled",
    "was canceled",
    "withdrawn",
)


def parse_wants_to_send(line: str) -> Optional[str]:
    """Parse `\"Jane\" (\"iPhone\") wants to send:` -> `'Jane (iPhone)'`."""
    m = WANTS_TO_SEND_RE.match(line.strip())
    if not m:
        return None
    name = m.group(1).strip()
    model = (m.group(2) or "").strip()
    if model and model.lower() != name.lower():
        return f"{name} ({model})"
    return name


def parse_incoming_item(line: str) -> Optional[str]:
    """Parse `\"IMG_0951.jpg\" public.jpeg 3574428 bytes` -> `'IMG_0951.jpg'`."""
    m = INCOMING_ITEM_RE.match(line.strip())
    return m.group(1).strip() if m else None


def parse_transfer_failure(line: str) -> Optional[Tuple[bool, str]]:
    """Return `(is_cancel, reason)` if `line` reports a cancelled or failed receive transfer."""
    text = line.strip()
    low = text.lower()
    if "the request was withdrawn" in low or "was cancelled" in low or "was canceled" in low:
        return True, text
    if low.startswith("transfer failed:"):
        reason = text[len("transfer failed:") :].strip()
        rlow = reason.lower()
        is_cancel = any(kw in rlow for kw in CANCEL_ERROR_KEYWORDS)
        return is_cancel, reason
    return None


def parse_saved_file(line: str, receive_dir: Path) -> Optional[Path]:
    """Return Path if `line` is an output path written by `owly receive` inside `receive_dir`."""
    text = line.strip()
    if not text.startswith("/"):
        return None
    prefixes = {str(receive_dir).rstrip("/") + "/", str(receive_dir.resolve()).rstrip("/") + "/"}
    if any(text.startswith(prefix) for prefix in prefixes):
        return Path(text)
    return None


def is_awdl0_ready() -> bool:
    if not Path("/sys/class/net/awdl0").exists():
        return False
    try:
        out = subprocess.check_output(
            ["ip", "-6", "addr", "show", "dev", "awdl0", "scope", "link"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=2,
        )
        return "fe80::" in out
    except Exception:
        return False


def stop_process_gracefully(proc: Optional[subprocess.Popen], timeout: float = 3.0) -> None:
    if proc is None or proc.poll() is not None:
        return
    try:
        proc.send_signal(signal.SIGINT)
        proc.wait(timeout=timeout)
        return
    except subprocess.TimeoutExpired:
        pass
    except ProcessLookupError:
        return
    except Exception:
        pass

    try:
        proc.terminate()
        proc.wait(timeout=1.5)
        return
    except subprocess.TimeoutExpired:
        pass
    except Exception:
        pass

    try:
        proc.kill()
        proc.wait(timeout=1.0)
    except Exception:
        pass


class OwlyService:
    """Manages owly radio lease and AirDrop receive/browse/send operations."""

    def __init__(
        self,
        log_store: LogStore,
        on_radio_dropped: Callable[[str], None],
        on_receive_dropped: Callable[[], None],
        on_accept_prompt: Callable[[subprocess.Popen, str, Optional[str], List[str]], None],
        on_transfer_started: Callable[[str, List[str]], None],
        on_files_received: Callable[[Optional[str], List[Path]], None],
        on_transfer_cancelled: Callable[[Optional[str], bool, str], None],
    ) -> None:
        self.logs = log_store
        self._on_radio_dropped = on_radio_dropped
        self._on_receive_dropped = on_receive_dropped
        self._on_accept_prompt = on_accept_prompt
        self._on_transfer_started = on_transfer_started
        self._on_files_received = on_files_received
        self._on_transfer_cancelled = on_transfer_cancelled

        self.lock = threading.RLock()
        self.radio_proc: Optional[subprocess.Popen] = None
        self.receive_proc: Optional[subprocess.Popen] = None
        self.receive_enabled: bool = False
        self.exclusive_mode: bool = True
        self.shutting_down: bool = False

    def run_doctor(self) -> bool:
        """Run `owly doctor`, log its output, and update `exclusive_mode`."""
        try:
            out = subprocess.check_output(
                ["owly", "doctor"],
                text=True,
                stderr=subprocess.STDOUT,
                timeout=10,
            )
            mode_line = next((ln for ln in out.splitlines() if ln.startswith("mode")), "")
            self.exclusive_mode = "shared" not in mode_line
            for ln in out.splitlines():
                if ln.strip():
                    self.logs.append(f"[doctor] {ln}")
            return True
        except Exception as exc:
            self.logs.append(f"[doctor] {exc}")
            return False

    def ensure_radio_up(self) -> Tuple[bool, str]:
        with self.lock:
            if self.radio_proc is not None and self.radio_proc.poll() is None and is_awdl0_ready():
                return True, ""

            if self.radio_proc is not None and self.radio_proc.poll() is not None:
                self.radio_proc = None

            if self.radio_proc is None:
                self.logs.append("Starting: owly radio up")
                try:
                    proc = subprocess.Popen(
                        ["owly", "radio", "up"],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True,
                        start_new_session=True,
                    )
                except FileNotFoundError:
                    return False, t("err_owly_not_found")
                except Exception as exc:
                    return False, str(exc)

                self.radio_proc = proc
                radio_lines: List[str] = []

                def monitor_radio(p: subprocess.Popen) -> None:
                    try:
                        if p.stdout:
                            for line in p.stdout:
                                line = line.strip()
                                if line:
                                    radio_lines.append(line)
                                    self.logs.append(f"[radio] {line}")
                    except Exception:
                        pass
                    rc = p.wait()
                    self.logs.append(f"[radio] Exited (code={rc})")
                    with self.lock:
                        was_mine = self.radio_proc is p
                        if was_mine:
                            self.radio_proc = None
                        unexpected = was_mine and self.receive_enabled and not self.shutting_down
                        if unexpected:
                            self.receive_enabled = False
                            stop_process_gracefully(self.receive_proc)
                            self.receive_proc = None
                    if unexpected:
                        self._on_radio_dropped(radio_lines[-1] if radio_lines else "")

                threading.Thread(target=monitor_radio, args=(proc,), daemon=True).start()

        deadline = time.monotonic() + 12.0
        while time.monotonic() < deadline:
            with self.lock:
                proc = self.radio_proc
            if proc is None or proc.poll() is not None:
                return False, t("err_radio_exited")
            if is_awdl0_ready():
                time.sleep(0.25)
                self.logs.append("awdl0 interface is ready.")
                return True, ""
            time.sleep(0.2)

        self.stop_radio_if_unused()
        return False, t("err_radio_timeout")

    def stop_radio_if_unused(self) -> None:
        with self.lock:
            if self.receive_enabled:
                return
            proc = self.radio_proc
            self.radio_proc = None
        if proc is not None:
            self.logs.append("Stopping owly radio (restoring Wi-Fi)...")
            stop_process_gracefully(proc)

    def start_receive(
        self,
        receive_dir: Path,
        auto_accept: bool,
        device_name: str,
    ) -> Tuple[bool, str]:
        ok, err = self.ensure_radio_up()
        if not ok:
            return False, err

        cmd = ["owly", "receive", "--dir", str(receive_dir)]
        if auto_accept:
            cmd.append("--accept")
        if device_name:
            cmd.extend(["--name", device_name])

        self.logs.append(f"Starting: {' '.join(shlex.quote(c) for c in cmd)}")
        try:
            rproc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        except Exception as exc:
            self.stop_radio_if_unused()
            return False, str(exc)

        with self.lock:
            self.receive_proc = rproc
            self.receive_enabled = True

        threading.Thread(
            target=self._monitor_receive_proc,
            args=(rproc, receive_dir, auto_accept),
            daemon=True,
        ).start()
        return True, ""

    def _monitor_receive_proc(
        self,
        proc: subprocess.Popen,
        receive_dir: Path,
        auto_accept: bool,
    ) -> None:
        buf = ""
        recent_lines: Deque[str] = collections.deque(maxlen=6)
        fd = proc.stdout.fileno() if proc.stdout else None

        ev_lock = threading.Lock()
        current_sender: Optional[str] = None
        incoming_items: List[str] = []
        saved_batch: List[Path] = []
        start_timer: Optional[threading.Timer] = None
        saved_timer: Optional[threading.Timer] = None

        def flush_transfer_started() -> None:
            nonlocal start_timer
            with ev_lock:
                start_timer = None
                sender = current_sender
                items = list(incoming_items)
            if sender:
                self._on_transfer_started(sender, items)

        def flush_saved_files() -> None:
            nonlocal saved_timer, current_sender
            with ev_lock:
                saved_timer = None
                if not saved_batch:
                    return
                paths = list(saved_batch)
                saved_batch.clear()
                sender = current_sender
                current_sender = None
                incoming_items.clear()
            self._on_files_received(sender, paths)

        def cancel_timers() -> None:
            nonlocal start_timer, saved_timer
            with ev_lock:
                if start_timer is not None:
                    start_timer.cancel()
                    start_timer = None
                if saved_timer is not None:
                    saved_timer.cancel()
                    saved_timer = None

        def handle_line(clean: str) -> None:
            nonlocal current_sender, start_timer, saved_timer
            recent_lines.append(clean)
            self.logs.append(f"[receive] {clean}")

            sender = parse_wants_to_send(clean)
            if sender is not None:
                with ev_lock:
                    if start_timer is not None:
                        start_timer.cancel()
                        start_timer = None
                    current_sender = sender
                    incoming_items.clear()
                    if auto_accept:
                        start_timer = threading.Timer(0.18, flush_transfer_started)
                        start_timer.daemon = True
                        start_timer.start()
                return

            item_name = parse_incoming_item(clean)
            if item_name is not None:
                with ev_lock:
                    incoming_items.append(item_name)
                    if auto_accept and start_timer is not None:
                        start_timer.cancel()
                        start_timer = threading.Timer(0.18, flush_transfer_started)
                        start_timer.daemon = True
                        start_timer.start()
                return

            failure = parse_transfer_failure(clean)
            if failure is not None:
                is_cancel, reason = failure
                with ev_lock:
                    if start_timer is not None:
                        start_timer.cancel()
                        start_timer = None
                    failed_sender = current_sender
                    current_sender = None
                    incoming_items.clear()
                self._on_transfer_cancelled(failed_sender, is_cancel, reason)
                return

            saved_path = parse_saved_file(clean, receive_dir)
            if saved_path is not None:
                with ev_lock:
                    if start_timer is not None:
                        start_timer.cancel()
                        start_timer = None
                    saved_batch.append(saved_path)
                    if saved_timer is not None:
                        saved_timer.cancel()
                    saved_timer = threading.Timer(0.35, flush_saved_files)
                    saved_timer.daemon = True
                    saved_timer.start()

        if fd is not None:
            while True:
                try:
                    chunk = os.read(fd, 1024)
                except OSError:
                    break
                if not chunk:
                    break
                text = chunk.decode("utf-8", errors="replace")
                buf += text

                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    clean = line.strip()
                    if clean:
                        handle_line(clean)

                if "accept? [y/N]" in buf:
                    prompt_tail = buf.strip()
                    buf = ""
                    context = "\n".join(list(recent_lines) + ([prompt_tail] if prompt_tail else []))
                    self.logs.append(f"[receive] {prompt_tail}")
                    with ev_lock:
                        sender_snap = current_sender
                        items_snap = list(incoming_items)
                    self._on_accept_prompt(proc, context, sender_snap, items_snap)

        if buf.strip():
            handle_line(buf.strip())

        flush_saved_files()
        cancel_timers()

        rc = proc.wait()
        self.logs.append(f"[receive] Exited (code={rc})")

        with self.lock:
            was_mine = self.receive_proc is proc
            if was_mine:
                self.receive_proc = None
            unexpected = was_mine and self.receive_enabled and not self.shutting_down
            if unexpected:
                self.receive_enabled = False

        if unexpected:
            self.stop_radio_if_unused()
            self._on_receive_dropped()

    def stop_receive(self) -> None:
        with self.lock:
            self.receive_enabled = False
            rproc = self.receive_proc
            self.receive_proc = None
            radproc = self.radio_proc
            self.radio_proc = None

        if rproc is not None:
            self.logs.append("Stopping owly receive...")
            stop_process_gracefully(rproc)
        if radproc is not None:
            self.logs.append("Stopping owly radio...")
            stop_process_gracefully(radproc)

    def browse(self, seconds: int = 8) -> Tuple[bool, List[Tuple[str, str]], str]:
        ok, err = self.ensure_radio_up()
        if not ok:
            return False, [], err

        try:
            proc = subprocess.run(
                ["owly", "browse", "--seconds", str(seconds)],
                capture_output=True,
                text=True,
                timeout=seconds + 10,
            )
        except Exception as exc:
            return False, [], str(exc)

        combined = (proc.stdout + "\n" + proc.stderr).strip()
        for ln in combined.splitlines():
            self.logs.append(f"[browse] {ln}")

        found: List[Tuple[str, str]] = []
        seen = set()
        for ln in combined.splitlines():
            parsed = parse_browse_line(ln)
            if parsed and parsed[0] not in seen:
                seen.add(parsed[0])
                found.append(parsed)

        return True, found, ""

    def send_files(
        self,
        files: List[str],
        target: str,
        device_name: str,
    ) -> Tuple[bool, str]:
        try:
            ok, err = self.ensure_radio_up()
            if not ok:
                return False, err

            cmd = ["owly", "send"]
            if target:
                cmd.extend(["--to", target])
            if device_name:
                cmd.extend(["--name", device_name])
            cmd.extend(files)

            self.logs.append(f"Sending: {' '.join(shlex.quote(c) for c in cmd)}")
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                start_new_session=True,
            )
            out_lines: List[str] = []
            if proc.stdout:
                for line in proc.stdout:
                    clean = line.strip()
                    if clean:
                        out_lines.append(clean)
                        self.logs.append(f"[send] {clean}")
            rc = proc.wait()
            if rc == 0:
                return True, out_lines[-1] if out_lines else ""
            detail = out_lines[-1] if out_lines else t("notif_send_exit_code", code=rc)
            return False, detail
        except Exception as exc:
            self.logs.append(f"[send] Error: {exc}")
            return False, str(exc)
        finally:
            self.stop_radio_if_unused()

    def shutdown(self) -> None:
        with self.lock:
            self.shutting_down = True
            self.receive_enabled = False
            rproc = self.receive_proc
            self.receive_proc = None
            radproc = self.radio_proc
            self.radio_proc = None
        stop_process_gracefully(rproc)
        stop_process_gracefully(radproc)
