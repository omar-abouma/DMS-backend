# apps/ussd/views.py - COMPLETE FIXED VERSION
# PURE FIXED LEVY SYSTEM - NO DECLARATION

import json
import re
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework import status
from django.utils import timezone
from django.db.models import Sum

from apps.core.models import TraderProfile, User

# ✅ FIXED: Declaration na DailyPaymentRecord zimeondolewa
from apps.trading.models import Payment

from .services import USSDService


class USSDView(APIView):
    """
    USSD View - Handles USSD requests from Africa's Talking
    POST /api/v1/ussd/session/
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        # Get USSD parameters
        session_id = request.data.get('sessionId')
        service_code = request.data.get('serviceCode')
        phone_number = request.data.get('phoneNumber')
        text = request.data.get('text', '')
        
        # Log USSD request
        print(f"[USSD] Session: {session_id}")
        print(f"[USSD] Phone: {phone_number}")
        print(f"[USSD] Text: {text}")
        
        # Process USSD session
        response = USSDService.process_session(
            session_id=session_id,
            phone_number=phone_number,
            text=text
        )
        
        return Response(response, status=status.HTTP_200_OK)


class USSDPaymentCallbackView(APIView):
    """
    USSD Payment Callback - Handle payments from USSD
    POST /api/v1/ussd/callback/
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        # Get payment data
        phone_number = request.data.get('phoneNumber')
        amount = request.data.get('amount')
        reference = request.data.get('reference')
        status_from_ussd = request.data.get('status')
        payment_for_date = request.data.get('payment_for_date')
        
        print(f"[USSD Payment] Phone: {phone_number}")
        print(f"[USSD Payment] Amount: {amount}")
        print(f"[USSD Payment] Reference: {reference}")
        print(f"[USSD Payment] Status: {status_from_ussd}")
        print(f"[USSD Payment] Date: {payment_for_date}")
        
        # Process payment
        result = USSDService.process_payment_callback(
            phone_number=phone_number,
            amount=amount,
            reference=reference,
            status=status_from_ussd,
            payment_for_date=payment_for_date
        )
        
        return Response(result, status=status.HTTP_200_OK)