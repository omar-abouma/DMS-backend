# apps/ussd/urls.py

from django.urls import path
from . import views

urlpatterns = [
    # USSD Callback - Africa's Talking
    path('ussd/callback/', views.USSDPaymentCallbackView.as_view(), name='ussd-callback'),
    
    # USSD Session
    path('ussd/session/', views.USSDView.as_view(), name='ussd-session'),
]