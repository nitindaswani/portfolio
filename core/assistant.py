import json
import logging
from ipaddress import ip_address
from time import time

import httpx
from asgiref.sync import sync_to_async
from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import RequestDataTooBig
from django.http import JsonResponse, StreamingHttpResponse
from django.views.decorators.http import require_POST
from redis.exceptions import RedisError

from assistant_service.protocol import BUSY, OUT_OF_SCOPE, QUOTA, Conversation, UNAVAILABLE, event
from .retrieval import retrieve_context

TIMEOUT = httpx.Timeout(23.0, connect=2.0)
LIMIT_MESSAGE = "You’ve reached the chat limit. Please try again later."
logger = logging.getLogger(__name__)


def visitor_ip(request):
    peer = request.META.get("REMOTE_ADDR", "")
    claimed = ""
    if peer in settings.TRUSTED_PROXY_IPS:
        claimed = request.META.get("HTTP_X_REAL_IP", "")
    elif settings.TRUST_RENDER_EDGE:
        # Render's public edge supplies this single address and rejects client copies.
        claimed = request.META.get("HTTP_CF_CONNECTING_IP", "")
    for candidate in (claimed, peer):
        try:
            return ip_address(candidate).compressed
        except ValueError:
            continue
    return "unknown"


def retry_after(request, action, limit, seconds):
    now = int(time())
    bucket, elapsed = divmod(now, seconds)
    ttl = seconds - elapsed
    key = f"portfolio:limits:{action}:{bucket}:{visitor_ip(request)}"
    if cache.add(key, 1, timeout=ttl):
        return 0
    try:
        return ttl if cache.incr(key) > limit else 0
    except ValueError:
        # The current bucket expired while this request was reading it.
        return 0 if int(time()) // seconds != bucket else ttl


def allowed(request, action, limit, seconds):
    try:
        return retry_after(request, action, limit, seconds) == 0
    except (OSError, RedisError):
        return False


def service_headers():
    return {"X-Assistant-Token": settings.ASK_NITIN_TOKEN}


def service_error(response):
    if response.status_code == 429:
        retry = response.headers.get("Retry-After", "")
        retry = min(int(retry), 86400) if retry.isascii() and retry.isdecimal() and len(retry) <= 5 else 4
        return {"error": BUSY if retry <= 4 else QUOTA, "status": 429, "retry_after": max(retry, 1)}
    return {"error": UNAVAILABLE, "status": 503}


def payload_for(conversation):
    questions = [message.parts[0] for message in conversation.messages if message.role == "user"]
    payload = conversation.model_dump()
    payload["context"] = retrieve_context(questions[-1], questions[:-1])
    return payload


def ask_once(request, question):
    try:
        if retry_after(request, "ask", settings.ASK_VISITOR_LIMIT, 3600):
            return "", LIMIT_MESSAGE
        conversation = Conversation.model_validate({"messages": [{"role": "user", "parts": [question]}]})
        payload = payload_for(conversation)
        if not payload["context"]:
            return OUT_OF_SCOPE, ""
        if not settings.ASK_NITIN_URL or not settings.ASK_NITIN_TOKEN:
            return "", UNAVAILABLE
        with httpx.Client(timeout=TIMEOUT, trust_env=False) as client:
            response = client.post(
                settings.ASK_NITIN_URL, params={"stream": "false"},
                headers=service_headers(), json=payload,
            )
            if response.is_error:
                return "", service_error(response)["error"]
            reply = response.json().get("reply", "")
            if isinstance(reply, str) and reply.strip():
                return reply[:1800], ""
    except (httpx.HTTPError, RedisError, OSError, ValueError, AttributeError):
        pass
    return "", UNAVAILABLE


def problem(message, status, retry=None):
    response = JsonResponse({"status": "error", "message": message}, status=status)
    response["Cache-Control"] = "no-store"
    if retry:
        response["Retry-After"] = str(retry)
    return response


def sse_response(events):
    response = StreamingHttpResponse(events, content_type="text/event-stream")
    response["Cache-Control"] = "no-store, no-transform"
    response["X-Accel-Buffering"] = "no"
    return response


@require_POST
async def ask_nitin(request):
    if request.content_type != "application/json":
        return problem("Send the question as JSON.", 415)
    try:
        if len(request.body) > 32000:
            return problem("This conversation is too long.", 413)
        raw = json.loads(request.body)
        if not isinstance(raw, dict):
            return problem("Enter a valid question.", 400)
        messages = raw.get("messages") or [{"role": "user", "parts": [raw.get("query", "")]}]
        conversation = Conversation.model_validate({"messages": messages})
    except RequestDataTooBig:
        return problem("This conversation is too long.", 413)
    except (ValueError, RecursionError):
        return problem("Enter a valid question of up to 600 characters.", 400)

    try:
        wait = await sync_to_async(retry_after)(request, "ask", settings.ASK_VISITOR_LIMIT, 3600)
        if wait:
            return problem(LIMIT_MESSAGE, 429, retry=wait)
        payload = await sync_to_async(payload_for)(conversation)
    except (RedisError, OSError):
        logger.warning("Ask Nitin cache or rate limiter unavailable.")
        return problem(UNAVAILABLE, 503)

    if not payload["context"]:
        async def refusal():
            yield event({"text": OUT_OF_SCOPE})
            yield event({"done": True})
        return sse_response(refusal())
    if not settings.ASK_NITIN_URL or not settings.ASK_NITIN_TOKEN:
        return problem(UNAVAILABLE, 503)

    async def stream():
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT, trust_env=False) as client:
                async with client.stream(
                    "POST", settings.ASK_NITIN_URL, headers=service_headers(), json=payload,
                ) as upstream:
                    if upstream.is_error:
                        yield event(service_error(upstream))
                        return
                    if upstream.headers.get("content-type", "").split(";", 1)[0] != "text/event-stream":
                        yield event({"error": UNAVAILABLE, "status": 503})
                        return
                    async for chunk in upstream.aiter_bytes():
                        yield chunk
        except httpx.HTTPError:
            yield event({"error": UNAVAILABLE, "status": 503})

    return sse_response(stream())
