from django.urls import path
from .views import (
    AttributeSentimentExportAPIView,
    FullWorkbookExportAPIView,
    ReviewSummaryExportAPIView,
)

urlpatterns = [
    path("full/", FullWorkbookExportAPIView.as_view(), name="export-full"),
    path("reviews/", ReviewSummaryExportAPIView.as_view(), name="export-reviews"),
    path("attributes/", AttributeSentimentExportAPIView.as_view(), name="export-attributes"),
]
