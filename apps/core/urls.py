# apps/core/urls.py - COMPLETE WITH BUSINESS SUPPORT (CORRECTED)

from django.urls import path
from . import views

urlpatterns = [
    # =========================
    # AUTHENTICATION
    # =========================
    path('auth/register/', views.TraderRegisterView.as_view(), name='trader-register'),
    path('auth/login/', views.TraderLoginView.as_view(), name='trader-login'),
    path('auth/login/verify-otp/', views.VerifyOTPView.as_view(), name='verify-otp'),
    path('auth/resend-otp/', views.ResendOTPView.as_view(), name='resend-otp'),
    path('auth/forgot-pin/', views.ForgotPinView.as_view(), name='forgot-pin'),
    path('auth/reset-pin/', views.ResetPinView.as_view(), name='reset-pin'),
    path('auth/logout/', views.LogoutView.as_view(), name='logout'),
    path('auth/change-password/', views.ChangePasswordView.as_view(), name='change-password'),

    # Admin Login
    path('admin/auth/login/', views.AdminLoginView.as_view(), name='admin-login'),
    
    # Authority Login
    path('authority/auth/login/', views.AuthorityLoginView.as_view(), name='authority-login'),
    
    # =========================
    # TRADER - DASHBOARD & PROFILE
    # =========================
    path('trader/dashboard/', views.TraderDashboardView.as_view(), name='trader-dashboard'),
    path('trader/profile/', views.TraderProfileView.as_view(), name='trader-profile'),
    path('trader/category/', views.TraderCategoryView.as_view(), name='trader-category'),
    path('trader/change-pin/', views.ChangePinView.as_view(), name='change-pin'),
    path('trader/id-card/', views.GetIDCardView.as_view(), name='get-id-card'),
    path('trader/id-card/generate/', views.GenerateIDCardView.as_view(), name='generate-id-card'),
    
    # =========================
    # TRADER - BUSINESS (READ ONLY)
    # =========================
    path('trader/businesses/', views.TraderBusinessListView.as_view(), name='trader-businesses'),
    path('trader/businesses/<int:business_id>/', views.TraderBusinessDetailView.as_view(), name='trader-business-detail'),
    path('trader/businesses/payment-summary/', views.BusinessPaymentSummaryView.as_view(), name='business-payment-summary'),
    
    # =========================
    # ADMIN - STAFF MANAGEMENT
    # =========================
    path('admin/authorities/', views.StaffListView.as_view(), name='staff-list'),
    path('admin/authorities/register/', views.StaffRegisterView.as_view(), name='staff-register'),
    path('admin/authorities/<int:staff_id>/', views.StaffDetailView.as_view(), name='staff-detail'),
    path('admin/authorities/<int:staff_id>/permissions/', views.UpdateStaffPermissionsView.as_view(), name='update-permissions'),
    path('admin/authorities/<int:staff_id>/toggle-status/', views.ToggleStaffStatusView.as_view(), name='toggle-status'),

    # =========================
    # AUTHORITY - TRADERS MANAGEMENT (P011, P012)
    # =========================
    path('authority/traders/', views.AuthorityTraderListView.as_view(), name='authority-traders-list'),
    path('authority/traders/<int:trader_id>/', views.AuthorityTraderDetailView.as_view(), name='authority-traders-detail'),
    path('authority/traders/create/', views.AuthorityTraderCreateView.as_view(), name='authority-traders-create'),
    path('authority/traders/<int:trader_id>/update/', views.AuthorityTraderUpdateView.as_view(), name='authority-traders-update'),
    path('authority/traders/<int:trader_id>/delete/', views.AuthorityTraderDeleteView.as_view(), name='authority-traders-delete'),
    path('authority/traders/<int:trader_id>/upload-photo/', views.AuthorityTraderUploadPhotoView.as_view(), name='authority-traders-upload-photo'),
    
    # =========================
    # AUTHORITY - BUSINESS MANAGEMENT (Full CRUD - P011)
    # =========================
    path('authority/traders/<int:trader_id>/businesses/', views.AuthorityBusinessListView.as_view(), name='authority-business-list'),
    path('authority/traders/<int:trader_id>/businesses/create/', views.AuthorityBusinessCreateView.as_view(), name='authority-business-create'),
    path('authority/traders/<int:trader_id>/businesses/<int:business_id>/', views.AuthorityBusinessDetailView.as_view(), name='authority-business-detail'),
    path('authority/traders/<int:trader_id>/businesses/<int:business_id>/update/', views.AuthorityBusinessUpdateView.as_view(), name='authority-business-update'),
    path('authority/traders/<int:trader_id>/businesses/<int:business_id>/delete/', views.AuthorityBusinessDeleteView.as_view(), name='authority-business-delete'),
    path('authority/traders/<int:trader_id>/businesses/<int:business_id>/set-primary/', views.AuthorityBusinessSetPrimaryView.as_view(), name='authority-business-set-primary'),
    
    # =========================
    # TRADER LOCATION TRACKING
    # =========================
    path('trader/location/update/', views.TraderUpdateLocationView.as_view(), name='trader-location-update'),
    path('authority/traders/locations/', views.AuthorityTradersLocationsView.as_view(), name='authority-traders-locations'),
    path('authority/traders/locations/history/', views.AuthorityTraderLocationHistoryView.as_view(), name='authority-traders-locations-history'),
    
    # =========================
    # AUTHORITY - ID CARD MANAGEMENT (P013)
    # =========================
    path('authority/traders/<int:trader_id>/id-card/', views.AuthorityGetIDCardView.as_view(), name='authority-get-id-card'),
    path('authority/traders/<int:trader_id>/id-card/generate/', views.AuthorityGenerateIDCardView.as_view(), name='authority-generate-id-card'),
    path('authority/traders/<int:trader_id>/id-card/pdf/', views.AuthorityDownloadIDCardPDFView.as_view(), name='authority-download-id-card-pdf'),
    
    # =========================
    # ADMIN - ZONE MANAGEMENT (Full CRUD)
    # =========================
    path('admin/zones/', views.AdminZoneListView.as_view(), name='admin-zone-list'),
    path('admin/zones/create/', views.AdminZoneCreateView.as_view(), name='admin-zone-create'),
    path('admin/zones/<int:zone_id>/', views.AdminZoneDetailView.as_view(), name='admin-zone-detail'),
    path('admin/zones/<int:zone_id>/update/', views.AdminZoneUpdateView.as_view(), name='admin-zone-update'),
    path('admin/zones/<int:zone_id>/delete/', views.AdminZoneDeleteView.as_view(), name='admin-zone-delete'),
    path('admin/zones/<int:zone_id>/toggle/', views.AdminZoneToggleView.as_view(), name='admin-zone-toggle'),
    path('admin/zones/bulk-assign/', views.AdminZoneBulkAssignView.as_view(), name='admin-zone-bulk-assign'),
    path('admin/zones/statistics/', views.AdminZoneStatisticsView.as_view(), name='admin-zone-statistics'),
    
    # =========================
    # AUTHORITY - SCAN VERIFY (P001) - ORDER NI MUHIMU! ✅
    # =========================
    
    # ✅ MWANZO: Pattern zisizo na trader_id (upload, base64)
    path('authority/scan-verify/upload/', 
         views.AuthorityScanVerifyView.as_view(), 
         name='authority-scan-verify-upload'),
    
    path('authority/scan-verify/base64/', 
         views.AuthorityScanVerifyBase64View.as_view(), 
         name='authority-scan-verify-base64'),
    
    # ✅ MWISHO: Pattern yenye trader_id (manual entry)
    path('authority/scan-verify/<str:trader_id>/', 
         views.AuthorityScanVerifyView.as_view(), 
         name='authority-scan-verify'),
    
    # =========================
    # AUTHORITY - ZONES (Read Only)
    # =========================
    path('authority/zones/', views.AuthorityZoneListView.as_view(), name='authority-zone-list'),
    
    # =========================
    # AUTHORITY SETTINGS - LEVY CATEGORIES (P003)
    # =========================
    path('authority/settings/categories/', views.LevyCategoryListView.as_view(), name='levy-categories-list'),
    path('authority/settings/categories/create/', views.LevyCategoryCreateView.as_view(), name='levy-categories-create'),
    path('authority/settings/categories/<str:code>/', views.LevyCategoryDetailView.as_view(), name='levy-categories-detail'),
    path('authority/settings/categories/<str:code>/toggle/', views.LevyCategoryToggleView.as_view(), name='levy-categories-toggle'),
    
    # =========================
    # AUTHORITY SETTINGS - PENALTIES (P003)
    # =========================
    path('authority/settings/penalties/', views.PenaltyConfigListView.as_view(), name='penalty-config-list'),
    path('authority/settings/penalties/<str:category_code>/', views.PenaltyConfigUpdateView.as_view(), name='penalty-config-update'),
    
    # =========================
    # AUTHORITY SETTINGS - PAYMENT MODES (P008)
    # =========================
    path('authority/settings/payment-modes/', views.PaymentModeListView.as_view(), name='payment-modes-list'),
    path('authority/settings/payment-modes/create/', views.PaymentModeCreateView.as_view(), name='payment-modes-create'),
    path('authority/settings/payment-modes/<int:mode_id>/', views.PaymentModeDetailView.as_view(), name='payment-modes-detail'),

    # =========================
    # AUTHORITY PROFILE
    # =========================
    path('authority/profile/', views.AuthorityProfileView.as_view(), name='authority-profile'),
    path('authority/profile/photo/', views.AuthorityProfilePhotoView.as_view(), name='authority-profile-photo'),

    # =========================
    # ADMIN PROFILE
    # =========================
    path('admin/profile/', views.AdminProfileView.as_view(), name='admin-profile'),
    path('admin/profile/photo/', views.AdminProfilePhotoView.as_view(), name='admin-profile-photo'),

    # =========================
    # AUTHORITY STAFF PROFILE (View other staff)
    # =========================
    path('authority/staff/<int:staff_id>/profile/', views.AuthorityStaffProfileView.as_view(), name='authority-staff-profile'),
]