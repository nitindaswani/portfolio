"""Start the two local processes that serve the single Render web service."""

import os
import signal
import subprocess
import sys
from contextlib import ExitStack
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import urlopen


def manage(*args):
    subprocess.run([sys.executable, "manage.py", *args], check=True)


def wait_for_assistant(process):
    deadline = monotonic() + 12
    while monotonic() < deadline and process.poll() is None:
        try:
            with urlopen("http://127.0.0.1:8001/health/", timeout=1) as response:
                if response.status == 200:
                    return
        except (OSError, URLError):
            sleep(0.25)
    raise RuntimeError("The internal assistant did not start cleanly.")


def stop(process):
    if process.poll() is None:
        process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def main():
    port = str(int(os.environ.get("PORT", "10000")))
    manage("migrate", "--noinput")
    manage("seed_portfolio")
    manage("collectstatic", "--noinput")

    stopping = False

    def shut_down(signum, frame):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, shut_down)
    signal.signal(signal.SIGINT, shut_down)

    with ExitStack() as children:
        assistant = subprocess.Popen([
            sys.executable, "-m", "uvicorn", "assistant_service.app:app",
            "--host", "127.0.0.1", "--port", "8001", "--no-proxy-headers", "--no-access-log",
        ])
        children.callback(stop, assistant)
        wait_for_assistant(assistant)
        django = subprocess.Popen([
            sys.executable, "-m", "uvicorn", "portfolio_project.asgi:application",
            "--host", "0.0.0.0", "--port", port, "--no-proxy-headers",
        ])
        children.callback(stop, django)
        while not stopping:
            for process in (django, assistant):
                if process.poll() is not None:
                    return process.returncode or 1
            sleep(0.2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
