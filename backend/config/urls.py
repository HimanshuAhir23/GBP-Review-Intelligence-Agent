from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def health_check(request):
    return JsonResponse({"status": "ok", "service": "gbp-review-intelligence-api"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    path("api/businesses/", include("apps.businesses.urls")),
    path("api/attributes/", include("apps.attributes.urls")),
    path("api/reviews/", include("apps.reviews.urls")),
    path("api/imports/", include("apps.imports.urls")),
    path("api/intelligence/", include("apps.intelligence.urls")),
    path("api/exports/", include("apps.exports.urls")),
]
