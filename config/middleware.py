from django.conf import settings
from django.http import HttpResponse


class SimpleCorsMiddleware:
    """Добавляет CORS-заголовки для SPA-фронтенда на GitHub Pages и локальной разработки."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        origin = request.headers.get('Origin', '').rstrip('/')
        allowed = {item.rstrip('/') for item in getattr(settings, 'CORS_ALLOWED_ORIGINS', ())}
        is_allowed = bool(origin and origin in allowed)

        if request.method == 'OPTIONS' and is_allowed:
            response = HttpResponse(status=204)
        else:
            response = self.get_response(request)

        if is_allowed:
            response['Access-Control-Allow-Origin'] = origin
            response['Access-Control-Allow-Methods'] = 'GET, POST, PATCH, PUT, DELETE, OPTIONS'
            response['Access-Control-Allow-Headers'] = 'Content-Type, Authorization'
            response['Vary'] = 'Origin'
        return response
