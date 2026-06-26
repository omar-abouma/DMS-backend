# apps/engagement/urls.py

from django.urls import path
from . import views

urlpatterns = [
    # Appeals (Trader)
    path('appeal/submit/', views.SubmitAppealView.as_view(), name='appeal-submit'),
    path('appeal/list/', views.AppealListView.as_view(), name='appeal-list'),
    path('appeal/<int:appeal_id>/', views.AppealDetailView.as_view(), name='appeal-detail'),
    path('appeal/<int:appeal_id>/evidence/', views.UploadEvidenceView.as_view(), name='appeal-evidence'),
    
    # News (Trader)
    path('news/', views.NewsListView.as_view(), name='news-list'),
    path('news/<int:news_id>/', views.NewsDetailView.as_view(), name='news-detail'),
    path('news/categories/', views.NewsCategoriesView.as_view(), name='news-categories'),
    path('news/<int:news_id>/read/', views.MarkNewsReadView.as_view(), name='news-read'),
    path('news/unread/count/', views.UnreadNewsCountView.as_view(), name='news-unread-count'),
    
    # Location QR (Public)
    path('location-qr/scan/', views.ScanQRView.as_view(), name='location-qr-scan'),
    path('location-qr/register/', views.RegisterFromQRView.as_view(), name='location-qr-register'),
    
    # Authority Appeals
    path('authority/appeals/', views.AuthorityAppealListView.as_view(), name='authority-appeals'),
    path('authority/appeals/<int:appeal_id>/resolve/', views.ResolveAppealView.as_view(), name='authority-appeal-resolve'),
    path('authority/appeals/<int:appeal_id>/escalate/', views.EscalateAppealView.as_view(), name='authority-appeal-escalate'),
    path('authority/appeals/statistics/', views.AppealStatisticsView.as_view(), name='authority-appeal-statistics'),
    
    # Authority News
    path('authority/news/create/', views.CreateNewsView.as_view(), name='authority-news-create'),
    path('authority/news/<int:news_id>/update/', views.UpdateNewsView.as_view(), name='authority-news-update'),
    path('authority/news/<int:news_id>/publish/', views.PublishNewsView.as_view(), name='authority-news-publish'),
    path('authority/news/', views.AuthorityNewsListView.as_view(), name='authority-news-list'),
    
    # Authority Location QR
    path('authority/location-qr/generate/', views.GenerateLocationQRView.as_view(), name='authority-location-qr-generate'),
    path('authority/location-qr/list/', views.LocationQRListView.as_view(), name='authority-location-qr-list'),
    path('authority/location-qr/<int:qr_id>/toggle/', views.ToggleLocationQRView.as_view(), name='authority-location-qr-toggle'),
    path('authority/location-qr/<int:qr_id>/delete/', views.DeleteLocationQRView.as_view(), name='authority-location-qr-delete'),
    path('authority/location-qr/scans/', views.QRScanLogsView.as_view(), name='authority-location-qr-scans'),
    
    # Admin Auto-Resolve Rules
    path('admin/auto-resolve-rules/', views.AutoResolveRuleListView.as_view(), name='admin-auto-resolve-rules'),
    path('admin/auto-resolve-rules/create/', views.CreateAutoResolveRuleView.as_view(), name='admin-auto-resolve-rules-create'),
    
    # AI Assistant (TensorFlow)
    path('ai/chat/', views.AIAssistantChatView.as_view(), name='ai-chat'),
    path('ai/help/', views.AIAssistantHelpView.as_view(), name='ai-help'),
    path('ai/status/', views.AIAssistantStatusView.as_view(), name='ai-status'),
]