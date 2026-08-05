# apps/trading/urls.py - COMPLETE CLEAN VERSION
# PURE FIXED LEVY SYSTEM - NO DECLARATION

from django.urls import path
from . import views

app_name = 'trading'

urlpatterns = [
    # ============================================
    # PAYMENT ENDPOINTS
    # ============================================
    
    # Trader payment operations
    path('payment/initiate/', views.InitiatePaymentView.as_view(), name='initiate_payment'),
    path('payment/confirm/', views.ConfirmPaymentView.as_view(), name='confirm_payment'),
    path('payment/status/<str:checkout_id>/', views.PaymentStatusView.as_view(), name='payment_status'),
    path('payment/today-status/', views.TodayPaymentStatusView.as_view(), name='today_payment_status'),
    path('payment/monthly-status/', views.MonthlyPaymentStatusView.as_view(), name='monthly_payment_status'),
    path('payment/history/', views.PaymentHistoryView.as_view(), name='payment_history'),
    
    # Payment callback from Levypesa
    path('payment/callback/', views.PaymentCallbackView.as_view(), name='payment_callback'),
    
    # ============================================
    # RECEIPT ENDPOINTS
    # ============================================
    path('receipt/<str:receipt_number>/', views.ReceiptView.as_view(), name='receipt_detail'),
    path('receipt/<str:receipt_number>/pdf/', views.ReceiptPDFView.as_view(), name='receipt_pdf'),
    
    # ============================================
    # AUTHORITY PAYMENT ENDPOINTS
    # ============================================
    path('authority/payments/', views.AuthorityPaymentListView.as_view(), name='authority_payment_list'),
    path('authority/payments/<int:payment_id>/', views.AuthorityPaymentDetailView.as_view(), name='authority_payment_detail'),
    path('authority/payments/verify/', views.VerifyPaymentView.as_view(), name='verify_payment'),
    
    # ============================================
    # MERCHANT ENDPOINTS (Levypesa)
    # ============================================
    path('merchant/balance/', views.MerchantBalanceView.as_view(), name='merchant_balance'),
    path('merchant/transactions/', views.MerchantTransactionsView.as_view(), name='merchant_transactions'),
    
    # ============================================
    # EXCUSE ENDPOINTS (NEW)
    # ============================================
    # These will be added when excuse views are created
    # path('excuse/request/', views.RequestExcuseView.as_view(), name='request_excuse'),
    # path('excuse/list/', views.ExcuseListView.as_view(), name='excuse_list'),
    # path('excuse/<int:excuse_id>/', views.ExcuseDetailView.as_view(), name='excuse_detail'),
    # path('excuse/<int:excuse_id>/cancel/', views.CancelExcuseView.as_view(), name='cancel_excuse'),
    # path('excuse/statistics/', views.ExcuseStatisticsView.as_view(), name='excuse_statistics'),
    
    # ============================================
    # AUTHORITY EXCUSE ENDPOINTS (NEW)
    # ============================================
    # path('authority/excuses/', views.AuthorityExcuseListView.as_view(), name='authority_excuse_list'),
    # path('authority/excuses/<int:excuse_id>/', views.AuthorityExcuseDetailView.as_view(), name='authority_excuse_detail'),
    # path('authority/excuses/<int:excuse_id>/approve/', views.ApproveExcuseView.as_view(), name='approve_excuse'),
    # path('authority/excuses/<int:excuse_id>/reject/', views.RejectExcuseView.as_view(), name='reject_excuse'),
    # path('authority/excuses/statistics/', views.AuthorityExcuseStatisticsView.as_view(), name='authority_excuse_stats'),
    
    # ============================================
    # TRADER NOTIFICATION ENDPOINTS
    # ============================================
    path('trader/notifications/', views.TraderNotificationListView.as_view(), name='trader_notifications'),
    path('trader/notifications/<int:notification_id>/', views.TraderNotificationDetailView.as_view(), name='trader_notification_detail'),
    path('trader/notifications/<int:notification_id>/read/', views.TraderNotificationMarkReadView.as_view(), name='mark_notification_read'),
    path('trader/notifications/mark-all-read/', views.TraderNotificationMarkAllReadView.as_view(), name='mark_all_notifications_read'),
    path('trader/notifications/unread/', views.TraderNotificationUnreadCountView.as_view(), name='unread_notifications_count'),
    path('trader/notifications/delete-read/', views.TraderNotificationDeleteReadView.as_view(), name='delete_read_notifications'),
]