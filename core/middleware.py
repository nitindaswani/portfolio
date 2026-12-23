from django.utils.decorators import sync_and_async_middleware


@sync_and_async_middleware
def ContentSecurityPolicyMiddleware(get_response):
    from asgiref.sync import iscoroutinefunction

    def apply_policy(request, response):
        if not request.path.startswith("/admin/"):
            response.headers.setdefault("Content-Security-Policy", (
                "default-src 'self'; object-src 'none'; base-uri 'self'; "
                "frame-ancestors 'none'; form-action 'self'; img-src 'self' data: https:"
            ))
        return response

    if iscoroutinefunction(get_response):
        async def middleware(request):
            return apply_policy(request, await get_response(request))
    else:
        def middleware(request):
            return apply_policy(request, get_response(request))
    return middleware
