from django.urls import path
from .views import (
    AttributeIntelligenceAPIView,
    IntelligenceSummaryAPIView,
    IntelligenceTrendsAPIView,
    TriggerAnalysisAPIView,
)

urlpatterns = [
    path("analyze/", TriggerAnalysisAPIView.as_view(), name="intelligence-analyze"),
    path("summary/", IntelligenceSummaryAPIView.as_view(), name="intelligence-summary"),
    path("attributes/", AttributeIntelligenceAPIView.as_view(), name="intelligence-attributes"),
    path("trends/", IntelligenceTrendsAPIView.as_view(), name="intelligence-trends"),
]
