# apps/management/urls.py - COMPLETE UPDATED VERSION

from django.urls import path
from . import views

urlpatterns = [
    # =========================
    # DASHBOARDS
    # =========================
    path('authority/dashboard/', views.AuthorityDashboardView.as_view(), name='authority-dashboard'),
    path('admin/dashboard/', views.AdminDashboardView.as_view(), name='admin-dashboard'),
    path('authority/reports/revenue-history/', views.RevenueHistoryView.as_view(), name='revenue-history'),
    
    # =========================
    # AUDIT LOGS (P010)
    # =========================
    path('authority/audit-logs/', views.AuditLogListView.as_view(), name='audit-logs'),
    path('admin/audit-logs/', views.AdminAuditLogListView.as_view(), name='admin-audit-logs'),
    
    # =========================
    # ENFORCEMENT LIST (P002) - COMPLETE
    # =========================
    path('authority/enforcement-list/', views.EnforcementListView.as_view(), name='enforcement-list'),
    path('authority/enforcement-list/generate/', views.GenerateEnforcementListView.as_view(), name='generate-enforcement'),
    path('authority/enforcement-list/<int:list_id>/', views.UpdateEnforcementListView.as_view(), name='update-enforcement'),
    path('authority/enforcement-list/<int:list_id>/detail/', views.EnforcementListDetailView.as_view(), name='enforcement-detail'),
    path('authority/enforcement-list/<int:list_id>/remind/', views.SendReminderView.as_view(), name='send-reminder'),
    path('authority/enforcement-list/<int:list_id>/remind-all/', views.SendBulkReminderView.as_view(), name='send-bulk-reminder'),
    path('authority/enforcement-list/<int:list_id>/remove/', views.RemoveTraderFromEnforcementView.as_view(), name='remove-trader'),
    path('authority/enforcement-list/<int:list_id>/export/', views.ExportEnforcementListCSVView.as_view(), name='export-enforcement'),
    path('authority/enforcement-list/statistics/', views.EnforcementListStatisticsView.as_view(), name='enforcement-statistics'),
    
    # =========================
    # TRADER OVERRIDES (P009)
    # =========================
    path('authority/traders/override/', views.TraderOverrideCreateView.as_view(), name='create-override'),
    path('authority/traders/overrides/', views.TraderOverrideListView.as_view(), name='list-overrides'),
    path('authority/traders/overrides/<int:override_id>/approve/', views.TraderOverrideApproveView.as_view(), name='approve-override'),
    
    # =========================
    # REPORTS - AUTHORITY (P004)
    # =========================
    path('authority/reports/available/', views.AuthorityAvailableReportsView.as_view(), name='authority-reports-available'),
    path('authority/reports/revenue/generate/', views.GenerateAuthorityRevenueReportView.as_view(), name='authority-reports-revenue-generate'),
    path('authority/reports/compliance/generate/', views.GenerateAuthorityComplianceReportView.as_view(), name='authority-reports-compliance-generate'),
    path('authority/reports/trader/generate/', views.GenerateAuthorityTraderReportView.as_view(), name='authority-reports-trader-generate'),
    path('authority/reports/saved/', views.SavedReportsView.as_view(), name='saved-reports'),
    
    # =========================
    # REPORTS - ADMIN (NO REVENUE)
    # =========================
    path('admin/reports/general/', views.GenerateGeneralReportView.as_view(), name='admin-reports-general'),
    path('admin/reports/general/pdf/', views.ExportGeneralReportPDFView.as_view(), name='admin-reports-general-pdf'),
    path('admin/reports/system-health/', views.SystemHealthReportView.as_view(), name='admin-reports-system-health'),
    path('admin/reports/system-health/pdf/', views.ExportSystemHealthPDFView.as_view(), name='admin-reports-system-health-pdf'),
    path('admin/reports/gateway/', views.GatewayStatusReportView.as_view(), name='admin-reports-gateway'),
    path('admin/reports/staff-activity/', views.StaffActivityReportView.as_view(), name='admin-reports-staff-activity'),
    
    # =========================
    # STAFF PERFORMANCE (P015)
    # =========================
    path('authority/staff/performance/', views.StaffPerformanceListView.as_view(), name='staff-performance'),
    
    # =========================
    # SYSTEM ALERTS
    # =========================
    path('admin/alerts/', views.SystemAlertListView.as_view(), name='alerts-list'),
    path('admin/alerts/<int:alert_id>/acknowledge/', views.AcknowledgeAlertView.as_view(), name='acknowledge-alert'),
    
    # =========================
    # NOTIFICATION LOGS
    # =========================
    path('admin/notifications/logs/', views.NotificationLogListView.as_view(), name='notification-logs'),
    
    # =========================
    # SYSTEM METRICS
    # =========================
    path('admin/metrics/', views.SystemMetricsView.as_view(), name='system-metrics'),
    
    # =========================
    # SYSTEM SETTINGS
    # =========================
    path('admin/settings/', views.AdminSettingsView.as_view(), name='admin-settings'),
    path('admin/settings/all/', views.SystemSettingListView.as_view(), name='system-settings-list'),
    path('admin/settings/bulk/', views.SystemSettingBulkUpdateView.as_view(), name='system-settings-bulk'),
    path('admin/settings/categories/', views.SystemSettingCategoriesView.as_view(), name='system-settings-categories'),
    path('admin/settings/<str:key>/', views.SystemSettingDetailView.as_view(), name='system-setting-detail'),
    path('admin/settings/<str:key>/history/', views.SystemSettingHistoryView.as_view(), name='system-setting-history'),
    path('admin/settings/<str:key>/reset/', views.SystemSettingResetView.as_view(), name='system-setting-reset'),
    
    # =========================
    # DYNAMIC GATEWAYS
    # =========================
    path('admin/gateways/', views.GatewayListView.as_view(), name='gateway-list'),
    path('admin/gateways/create/', views.CreateGatewayView.as_view(), name='gateway-create'),
    path('admin/gateways/<int:gateway_id>/', views.UpdateGatewayView.as_view(), name='gateway-update'),
    path('admin/gateways/<int:gateway_id>/delete/', views.DeleteGatewayView.as_view(), name='gateway-delete'),
    path('admin/gateways/<int:gateway_id>/test/', views.TestGatewayView.as_view(), name='gateway-test'),
    path('admin/gateways/logs/', views.GatewayLogsView.as_view(), name='gateway-logs'),
]