from django.urls import path
from . import views

urlpatterns = [
    path('ussd/callback/', views.USSDCallbackView.as_view(), name='ussd-callback'),
]