from django.urls import include, path
from rest_framework.routers import DefaultRouter
from apps.imports.views import ExcelImportAPIView
from .views import ReviewViewSet

router = DefaultRouter()
router.register("", ReviewViewSet, basename="review")

urlpatterns = [
    path("import/", ExcelImportAPIView.as_view(), name="review-import"),
    path("", include(router.urls)),
]
