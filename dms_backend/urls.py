# dms_backend/urls.py

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # API v1 endpoints - All app routes
    path('api/v1/', include('apps.core.urls')),       # Core: Auth, ID Card, Notifications
    path('api/v1/', include('apps.trading.urls')),    # Trading: Payments, Declarations
    path('api/v1/', include('apps.engagement.urls')), # Engagement: Appeals, News, AI
    path('api/v1/', include('apps.management.urls')), # Management: Admin, Staff
    path('api/v1/', include('apps.ussd.urls')),       # USSD: *152# services
]

# Serve media and static files in development only
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)