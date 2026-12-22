"""Cancellation and a progress note for the one edit that runs at a time."""
import subprocess
import threading


class Cancelled(Exception):
    pass


stopping = threading.Event()
note = None


def reset():
    global note
    note = None
    stopping.clear()


def check():
    if stopping.is_set():
        raise Cancelled


def wait(process):
    """Wait for a worker run by /usr/bin/time. On cancel, stop the worker so that time can finish."""
    while True:
        try:
            return process.wait(.3)
        except subprocess.TimeoutExpired:
            if stopping.is_set():
                subprocess.run(["pkill", "-TERM", "-P", str(process.pid)])
