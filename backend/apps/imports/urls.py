from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import ExcelImportAPIView, ExcelPreviewAPIView, ImportBatchViewSet

router = DefaultRouter()
router.register("", ImportBatchViewSet, basename="import-batch")

urlpatterns = [
    path("preview/", ExcelPreviewAPIView.as_view(), name="import-preview"),
    path("upload/", ExcelImportAPIView.as_view(), name="import-upload"),
    path("", include(router.urls)),
]
