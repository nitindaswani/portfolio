"""Use real loopback HTTP and PostgreSQL with a deterministic simulated Gemini stream."""

import asyncio
import importlib
import json
import logging
import os
import socket
import sys
from contextlib import ExitStack
from pathlib import Path
from time import monotonic
from unittest.mock import patch

import httpx
import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


async def run():
    logging.getLogger("django.request").setLevel(logging.ERROR)
    settings_overrides = {
        "DJANGO_DEBUG": "1",
        "REDIS_URL": "",
        "ASK_NITIN_TOKEN": "loopback-load-test-only",
        "GEMINI_API_KEY": "simulated-gemini",
        "ASK_PROVIDER_CONCURRENCY": "8",
        "ASK_QUEUE_SIZE": "100",
        "ASK_QUEUE_SECONDS": "8",
        "GEMINI_REQUESTS_PER_MINUTE": "500",
        "GEMINI_REQUESTS_PER_DAY": "500",
        "DJANGO_TRUSTED_PROXY_IPS": "127.0.0.1",
    }
    os.environ.update(settings_overrides)
    service = importlib.import_module("assistant_service.app")
    active = peak = 0
    cancelled = asyncio.Event()

    async def fake_provider(payload, client):
        nonlocal active, peak
        is_cancel = "disconnect test" in payload.messages[-1].parts[0]
        active += 1
        peak = max(peak, active)
        try:
            await asyncio.sleep(0.05)
            yield "VisionVote uses "
            await asyncio.sleep(10 if is_cancel else 0.12)
            yield "Django."
        finally:
            active -= 1
            if is_cancel:
                cancelled.set()

    def start(target, sock):
        server = uvicorn.Server(uvicorn.Config(
            target, access_log=False, proxy_headers=False, log_level="warning",
            timeout_graceful_shutdown=2,
        ))
        return server, asyncio.create_task(server.serve(sockets=[sock]))

    async def ready(*servers):
        async with asyncio.timeout(12):
            while not all(server.started for server in servers):
                await asyncio.sleep(0.025)

    with ExitStack() as cleanup:
        sockets = []
        for _ in range(2):
            sock = cleanup.enter_context(socket.socket())
            sock.bind(("127.0.0.1", 0))
            sockets.append(sock)
        port, assistant_port = [sock.getsockname()[1] for sock in sockets]
        os.environ["ASK_NITIN_URL"] = f"http://127.0.0.1:{assistant_port}/internal/ask/"
        cleanup.enter_context(patch.object(service, "generate", new=fake_provider))
        assistant_server, assistant_task = start(service.app, sockets[1])
        django_server, django_task = start("portfolio_project.asgi:application", sockets[0])
        try:
            await ready(assistant_server, django_server)
            async with httpx.AsyncClient(
                base_url=f"http://127.0.0.1:{port}", limits=httpx.Limits(max_connections=110),
                timeout=14, trust_env=False,
            ) as client:
                page = await client.get("/ask/")
                page.raise_for_status()
                csrf = client.cookies["csrftoken"]
                excessive = await client.post("/api/ask/", content=b"x" * 32001)
                assert excessive.status_code == 413

                async def ask(ip, question="How does VisionVote validate a voter?", verify_spacing=False):
                    started = monotonic()
                    received = []
                    async with client.stream(
                        "POST", "/api/ask/",
                        headers={"X-CSRFToken": csrf, "X-Real-IP": ip},
                        json={"query": question},
                    ) as response:
                        if response.status_code == 429:
                            assert response.headers["Retry-After"]
                            return "visitor_limited", 0, 0
                        response.raise_for_status()
                        async for line in response.aiter_lines():
                            if line.startswith("data: "):
                                item = json.loads(line[6:])
                                if "text" in item:
                                    received.append(monotonic() - started)
                                if item.get("done"):
                                    assert len(received) == 2
                                    if verify_spacing:
                                        assert received[1] - received[0] >= 0.06
                                    return "complete", received[0], received[1]
                                if item.get("status") == 429:
                                    return "busy", 0, 0
                        raise AssertionError("Stream ended without a completion or an overload event.")

                async def burst(ips):
                    started = monotonic()
                    results = await asyncio.gather(*(ask(ip) for ip in ips))
                    finished = sorted(row[2] for row in results if row[0] == "complete")
                    counts = {name: sum(row[0] == name for row in results)
                              for name in ("complete", "visitor_limited", "busy")}
                    print(f"{counts}; peak provider calls {peak}; wall {monotonic() - started:.2f}s; "
                          f"p95 completed {finished[max(0, (len(finished) * 95 + 99) // 100 - 1)]:.2f}s"
                          if finished else str(counts), flush=True)
                    return counts

                assert (await ask("198.51.100.20", verify_spacing=True))[0] == "complete"
                print("100 independent visitors", flush=True)
                counts = await burst(f"192.0.2.{number}" for number in range(1, 101))
                assert counts["complete"] == 100 and peak <= 8

                print("100 requests from one visitor", flush=True)
                counts = await burst(["198.51.100.1"] * 100)
                assert counts["complete"] == 20 and counts["visitor_limited"] == 80

                print("100 visitors with an intentionally small queue", flush=True)
                peak = 0
                service.app.state.admission = service.Admission(4, 4, 1)
                counts = await burst(f"203.0.113.{number}" for number in range(1, 101))
                assert counts["busy"] > 0 and counts["complete"] > 0 and peak <= 4

                async with client.stream(
                    "POST", "/api/ask/",
                    headers={"X-CSRFToken": csrf, "X-Real-IP": "198.51.100.2"},
                    json={"query": "VisionVote disconnect test"},
                ) as response:
                    async for line in response.aiter_lines():
                        if line.startswith('data: {"text":'):
                            break
                await asyncio.wait_for(cancelled.wait(), timeout=3)
                assert active == 0
                assert (await ask("198.51.100.3"))[0] == "complete"
                print("Client disconnect released the provider slot; the next request streamed successfully.")
        finally:
            django_server.should_exit = assistant_server.should_exit = True
            await asyncio.gather(django_task, assistant_task)


if __name__ == "__main__":
    asyncio.run(run())
