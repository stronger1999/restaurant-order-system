from django.conf import settings


def navigation(request):
    return {
        "cart_count": sum(request.session.get("cart", {}).values()),
        "google_enabled": settings.GOOGLE_ENABLED,
    }
