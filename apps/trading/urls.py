# apps/trading/urls.py - COMPLETE CORRECTED FILE

from django.urls import path
from . import views

urlpatterns = [
    # =========================
    # TRADER PAYMENT ENDPOINTS
    # =========================
    path('payment/initiate/', views.InitiatePaymentView.as_view(), name='initiate-payment'),
    path('payment/confirm/', views.ConfirmPaymentView.as_view(), name='confirm-payment'),
    path('payment/history/', views.PaymentHistoryView.as_view(), name='payment-history'),
    path('payment/callback/', views.PaymentCallbackView.as_view(), name='payment-callback'),
    path('payment/today-status/', views.TodayPaymentStatusView.as_view(), name='today-payment-status'),
    path('payment/status/<str:checkout_id>/', views.PaymentStatusView.as_view(), name='payment-status'),
    
    # Merchant endpoints (Authority/Admin only)
    path('payment/merchant/balance/', views.MerchantBalanceView.as_view(), name='merchant-balance'),
    path('payment/merchant/transactions/', views.MerchantTransactionsView.as_view(), name='merchant-transactions'),
    
    # =========================
    # DECLARATION ENDPOINTS (Trader)
    # =========================
    path('declaration/submit/', views.SubmitDeclarationView.as_view(), name='submit-declaration'),
    path('declaration/history/', views.DeclarationHistoryView.as_view(), name='declaration-history'),
    path('declaration/current/', views.CurrentDeclarationView.as_view(), name='current-declaration'),
    path('declaration/<int:declaration_id>/', views.DeclarationDetailView.as_view(), name='declaration-detail'),
    
    # =========================
    # RECEIPT ENDPOINTS
    # =========================
    path('receipt/<str:receipt_number>/', views.ReceiptView.as_view(), name='receipt-detail'),
    path('receipt/<str:receipt_number>/pdf/', views.ReceiptPDFView.as_view(), name='receipt-pdf'),
    
    # =========================
    # AUTHORITY DECLARATION MANAGEMENT (P004, P009, P018)
    # =========================
    path('authority/declarations/', views.AuthorityDeclarationListView.as_view(), name='authority-declarations'),
    path('authority/declarations/<int:declaration_id>/', views.AuthorityDeclarationDetailView.as_view(), name='authority-declaration-detail'),
    path('authority/declarations/<int:declaration_id>/override/', views.OverrideDeclarationView.as_view(), name='override-declaration'),
    path('authority/declarations/<int:declaration_id>/history/', views.DeclarationHistoryLogView.as_view(), name='declaration-history-log'),
    
    # =========================
    # AUTHORITY PAYMENTS MANAGEMENT (P011, P006, P001)
    # =========================
    path('authority/payments/', views.AuthorityPaymentListView.as_view(), name='authority-payments-list'),
    path('authority/payments/<int:payment_id>/', views.AuthorityPaymentDetailView.as_view(), name='authority-payments-detail'),
    path('authority/payments/verify/', views.VerifyPaymentView.as_view(), name='authority-payments-verify'),
]