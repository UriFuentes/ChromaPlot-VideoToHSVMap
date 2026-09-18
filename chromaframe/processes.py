"""Bounded output, cancellable process groups, and drained pipes."""
from collections import deque
import os
import re
import signal
import subprocess
import threading
import time


class Cancelled(Exception):
    pass


def safe_diagnostic(text):
    return re.sub(r"https?://\S+", "[remote URL]", text)[-65536:]


def terminate(process):
    if process.poll() is not None:
        return
    if os.name == "nt":
        # /T terminates descendants including a downloader's FFmpeg child.
        subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
    else:
        try:
            os.killpg(process.pid, signal.SIGTERM)
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def run(args, cancel, *, timeout=120, on_line=None, on_stderr=None, max_output=16 * 1024 * 1024):
    """Return bounded binary stdout and stderr; callbacks receive stdout lines."""
    if cancel.is_set():
        raise Cancelled()
    process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, shell=False,
                               start_new_session=os.name != "nt",
                               creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0)
    chunks, errors, failures = [], deque(maxlen=1000), []
    overflow = threading.Event()

    def stdout_reader():
        size = 0
        try:
            while True:
                block = process.stdout.readline(65536) if on_line else process.stdout.read(65536)
                if not block:
                    break
                if on_line:
                    on_line(block.decode("utf-8", "replace").strip())
                else:
                    size += len(block)
                    if size > max_output:
                        overflow.set()
                    else:
                        chunks.append(block)
        except Exception as exc:
            failures.append(exc)

    def stderr_reader():
        for line in iter(lambda: process.stderr.readline(4096), b""):
            text = line.decode("utf-8", "replace")
            errors.append(text)
            if on_stderr:
                try:
                    on_stderr(text)
                except Exception as exc:
                    failures.append(exc)

    readers = [threading.Thread(target=stdout_reader, daemon=True),
               threading.Thread(target=stderr_reader, daemon=True)]
    for reader in readers:
        reader.start()
    started = time.monotonic()
    try:
        while process.poll() is None:
            if cancel.wait(.05):
                raise Cancelled()
            if overflow.is_set():
                raise ValueError("External tool exceeded the output safety limit.")
            if failures:
                raise failures[0]
            if time.monotonic() - started > timeout:
                raise ValueError("External tool timed out. Check the media or network and retry.")
        for reader in readers:
            reader.join(timeout=5)
        if cancel.is_set():
            raise Cancelled()
        if failures:
            raise failures[0]
        if overflow.is_set():
            raise ValueError("External tool exceeded the output safety limit.")
        diagnostic = safe_diagnostic("".join(errors))
        if process.returncode:
            raise ValueError(f"{os.path.basename(args[0])} failed ({process.returncode}).\n{diagnostic}")
        return b"".join(chunks), diagnostic
    finally:
        terminate(process)
        for reader in readers:
            reader.join(timeout=5)
        process.stdout.close()
        process.stderr.close()