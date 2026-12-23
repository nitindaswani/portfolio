import asyncio
import json
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "portfolio_project.settings")
django_application = get_asgi_application()
ASK_BODY_LIMIT = 32000


async def reject_body(send, status, message):
    response = json.dumps({"status": "error", "message": message}).encode()
    await send({
        "type": "http.response.start", "status": status,
        "headers": [(b"content-type", b"application/json"), (b"cache-control", b"no-store")],
    })
    await send({"type": "http.response.body", "body": response})


async def application(scope, receive, send):
    if scope["type"] != "http" or scope["path"] != "/api/ask/" or scope["method"] != "POST":
        await django_application(scope, receive, send)
        return

    length = dict(scope["headers"]).get(b"content-length", b"")
    if length and (len(length) > 6 or not length.isdigit() or int(length) > ASK_BODY_LIMIT):
        await reject_body(send, 413, "This conversation is too long.")
        return

    body = bytearray()
    try:
        async with asyncio.timeout(5):
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                chunk = message.get("body", b"")
                if len(body) + len(chunk) > ASK_BODY_LIMIT:
                    await reject_body(send, 413, "This conversation is too long.")
                    return
                body.extend(chunk)
                if not message.get("more_body"):
                    break
    except TimeoutError:
        await reject_body(send, 408, "The request took too long to arrive.")
        return

    received = False

    async def replay():
        nonlocal received
        if not received:
            received = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}
        return await receive()

    await django_application(scope, replay, send)
