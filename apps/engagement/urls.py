# apps/engagement/urls.py - COMPLETE CORRECTED VERSION
# UPDATED FOR FIXED LEVY SYSTEM - NO DECLARATION
# CORRECTED: Added all missing endpoints, removed admin_notes references

from django.urls import path
from . import views

urlpatterns = [
    # =========================
    # APPEALS (Trader)
    # =========================
    path('appeal/submit/', views.SubmitAppealView.as_view(), name='appeal-submit'),
    path('appeal/list/', views.AppealListView.as_view(), name='appeal-list'),
    path('appeal/<int:appeal_id>/', views.AppealDetailView.as_view(), name='appeal-detail'),
    path('appeal/<int:appeal_id>/evidence/', views.UploadEvidenceView.as_view(), name='appeal-evidence'),
    path('appeal/<int:appeal_id>/cancel/', views.CancelAppealView.as_view(), name='appeal-cancel'),  # ✅ ADDED
    
    # =========================
    # NEWS (Trader)
    # =========================
    path('news/', views.NewsListView.as_view(), name='news-list'),
    path('news/<int:news_id>/', views.NewsDetailView.as_view(), name='news-detail'),
    path('news/categories/', views.NewsCategoriesView.as_view(), name='news-categories'),
    path('news/<int:news_id>/read/', views.MarkNewsReadView.as_view(), name='news-read'),
    path('news/unread/count/', views.UnreadNewsCountView.as_view(), name='news-unread-count'),
    
    # =========================
    # AUTHORITY APPEALS (P007 required)
    # =========================
    path('authority/appeals/', views.AuthorityAppealListView.as_view(), name='authority-appeals'),
    path('authority/appeals/<int:appeal_id>/', views.AuthorityAppealDetailView.as_view(), name='authority-appeal-detail'),
    path('authority/appeals/<int:appeal_id>/resolve/', views.ResolveAppealView.as_view(), name='authority-appeal-resolve'),
    path('authority/appeals/<int:appeal_id>/escalate/', views.EscalateAppealView.as_view(), name='authority-appeal-escalate'),  # ✅ KEPT
    path('authority/appeals/bulk-resolve/', views.BulkResolveAppealsView.as_view(), name='authority-appeal-bulk-resolve'),  # ✅ ADDED
    path('authority/appeals/statistics/', views.AppealStatisticsView.as_view(), name='authority-appeal-statistics'),
    
    # =========================
    # ADMIN - EXCUSE RULES (System Configuration)
    # =========================
    path('admin/excuse-rules/', views.ExcuseRuleListView.as_view(), name='admin-excuse-rules'),  # ✅ ADDED
    path('admin/excuse-rules/create/', views.CreateExcuseRuleView.as_view(), name='admin-excuse-rules-create'),  # ✅ ADDED
    path('admin/excuse-rules/<int:rule_id>/', views.UpdateExcuseRuleView.as_view(), name='admin-excuse-rules-update'),  # ✅ ADDED
    
    # =========================
    # ADMIN AUTO-RESOLVE RULES (System Configuration)
    # =========================
    path('admin/auto-resolve-rules/', views.AutoResolveRuleListView.as_view(), name='admin-auto-resolve-rules'),
    path('admin/auto-resolve-rules/create/', views.CreateAutoResolveRuleView.as_view(), name='admin-auto-resolve-rules-create'),
    
    # =========================
    # AUTHORITY NEWS (P014 required)
    # =========================
    path('authority/news/create/', views.CreateNewsView.as_view(), name='authority-news-create'),
    path('authority/news/<int:news_id>/update/', views.UpdateNewsView.as_view(), name='authority-news-update'),
    path('authority/news/<int:news_id>/publish/', views.PublishNewsView.as_view(), name='authority-news-publish'),
    path('authority/news/', views.AuthorityNewsListView.as_view(), name='authority-news-list'),
    
    # ============================================
    # ❌ REMOVED: Location QR (Not needed)
    # ============================================
    # path('location-qr/scan/', ...),  # REMOVED
    # path('location-qr/register/', ...),  # REMOVED
    # path('authority/location-qr/generate/', ...),  # REMOVED
    # path('authority/location-qr/list/', ...),  # REMOVED
    # path('authority/location-qr/<int:qr_id>/toggle/', ...),  # REMOVED
    # path('authority/location-qr/<int:qr_id>/delete/', ...),  # REMOVED
    # path('authority/location-qr/scans/', ...),  # REMOVED
    
    # ============================================
    # ❌ REMOVED: Declaration Settings (Not needed)
    # ============================================
    # path('authority/settings/declaration/', ...),  # REMOVED
    
    # =========================
    # AI ASSISTANT (TensorFlow)
    # =========================
    path('ai/chat/', views.AIAssistantChatView.as_view(), name='ai-chat'),
    path('ai/help/', views.AIAssistantHelpView.as_view(), name='ai-help'),
    path('ai/status/', views.AIAssistantStatusView.as_view(), name='ai-status'),
    path('ai/clear-memory/', views.AIAssistantClearMemoryView.as_view(), name='ai-clear-memory'),  # ✅ ADDED
    path('ai/feedback/', views.AIFeedbackView.as_view(), name='ai-feedback'),  # ✅ ADDED
]