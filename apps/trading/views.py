# apps/trading/views.py - COMPLETE CLEAN VERSION
# PURE FIXED LEVY SYSTEM - NO DECLARATION

import uuid
import re
import traceback
import threading
from decimal import Decimal
from datetime import datetime, timedelta
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework import status
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.db.models import Q, Sum, F
from django.http import HttpResponse
from django.core.files.base import ContentFile
from django.conf import settings
from apps.core.renderers import PDFRenderer
from apps.management.models import NotificationLog

from apps.core.models import TraderProfile, AuthorityProfile, PaymentMode
from apps.core.permissions import IsAuthority, HasPermission
from apps.core.services import NotificationService
from .models import Payment, DigitalReceipt, TransactionLog, Excuse
from .serializers import (
    PaymentInitiateSerializer, PaymentConfirmSerializer, PaymentHistorySerializer,
    DigitalReceiptSerializer
)
from .services import LevypesaService, ReceiptService, EmailService


# Helper function to convert Decimal for JSON serialization
def convert_decimal_for_json(obj):
    if isinstance(obj, Decimal):
        return float(obj)
    elif isinstance(obj, dict):
        return {k: convert_decimal_for_json(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [convert_decimal_for_json(item) for item in obj]
    elif isinstance(obj, datetime):
        return obj.isoformat()
    return obj


# apps/trading/views.py - InitiatePaymentView (SIMPLEST FIX)

class InitiatePaymentView(APIView):
    """
    Initiate payment - POST /api/v1/payment/initiate/
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        # Check if user is a trader
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can initiate payments'
            }, status=status.HTTP_403_FORBIDDEN)
        
        # Validate request data
        serializer = PaymentInitiateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        amount = serializer.validated_data['amount']
        phone_number = serializer.validated_data.get('phone_number', request.user.phone_number)
        
        # Generate reference
        reference = f"DMS-{request.user.trader_profile.trader_id_code}-{int(timezone.now().timestamp())}"
        today = timezone.now().date()
        
        # ============================================
        # ✅ STEP 1: ONLY block if ALREADY COMPLETED
        # ============================================
        completed_payment = Payment.objects.filter(
            trader=request.user.trader_profile,
            payment_for_date=today,
            status='completed'
        ).first()
        
        if completed_payment:
            return Response({
                'success': False,
                'error': 'You have already paid for today. Thank you!'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # ============================================
        # ✅ STEP 2: DELETE ALL PENDING PAYMENTS IMMEDIATELY
        # ============================================
        # Delete ALL pending payments for today (allow immediate retry)
        pending_payments = Payment.objects.filter(
            trader=request.user.trader_profile,
            payment_for_date=today,
            status='pending'
        )
        pending_count = pending_payments.count()
        if pending_count > 0:
            pending_payments.delete()
            print(f"✅ Deleted {pending_count} pending payments for trader {request.user.trader_profile.id}")
        
        # ============================================
        # ✅ STEP 3: Delete failed payments
        # ============================================
        failed_payments = Payment.objects.filter(
            trader=request.user.trader_profile,
            payment_for_date=today,
            status='failed'
        )
        failed_count = failed_payments.count()
        if failed_count > 0:
            failed_payments.delete()
            print(f"✅ Deleted {failed_count} failed payments for trader {request.user.trader_profile.id}")
        
        # ============================================
        # ✅ STEP 4: Validate amount
        # ============================================
        expected_amount = request.user.trader_profile.fixed_daily_levy
        if Decimal(str(amount)) != expected_amount:
            return Response({
                'success': False,
                'error': f'Invalid amount. Expected {expected_amount} TZS',
                'expected_amount': float(expected_amount)
            }, status=status.HTTP_400_BAD_REQUEST)
        
        # ============================================
        # ✅ STEP 5: Create NEW payment record
        # ============================================
        payment = Payment.objects.create(
            trader=request.user.trader_profile,
            amount=amount,
            reference=reference,
            status='pending',
            payment_for_date=today
        )
        
        # ============================================
        # ✅ STEP 6: Initiate with Levypesa
        # ============================================
        try:
            levypesa = LevypesaService()
            result = levypesa.initiate_payment(amount, phone_number, reference)
            
            if result.get('success'):
                payment.transaction_id = result.get('transaction_id')
                payment.checkout_id = result.get('checkout_id')
                payment.save()
                
                return Response({
                    'success': True,
                    'transaction_id': result.get('transaction_id'),
                    'checkout_id': result.get('checkout_id'),
                    'payment_url': result.get('payment_url'),
                    'reference': reference
                }, status=status.HTTP_200_OK)
            else:
                # Payment initiation failed - mark as failed
                payment.status = 'failed'
                payment.save()
                return Response({
                    'success': False,
                    'error': result.get('error', 'Payment initiation failed')
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            # Something went wrong - mark as failed
            payment.status = 'failed'
            payment.save()
            return Response({
                'success': False,
                'error': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class ConfirmPaymentView(APIView):
    """
    Confirm payment - POST /api/v1/payment/confirm/
    
    Request body:
    {
        "checkout_id": "CHKT_xxxxx",
        "pin": "1234"
    }
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can confirm payments'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = PaymentConfirmSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        checkout_id = serializer.validated_data['checkout_id']
        pin = serializer.validated_data['pin']
        
        try:
            payment = Payment.objects.get(checkout_id=checkout_id, trader=request.user.trader_profile)
        except Payment.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Payment not found for this checkout_id'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # Confirm with Levypesa
        levypesa = LevypesaService()
        result = levypesa.confirm_payment(checkout_id, pin)
        
        if result.get('success'):
            payment.status = 'processing'
            payment.transaction_id = result.get('transaction_reference')
            payment.save()
            
            return Response({
                'success': True,
                'status': 'processing',
                'message': 'Payment is being processed. You will be notified shortly.',
                'checkout_id': checkout_id,
                'transaction_reference': result.get('transaction_reference')
            }, status=status.HTTP_200_OK)
        else:
            payment.status = 'failed'
            payment.save()
            return Response({
                'success': False,
                'error': result.get('error', 'Payment confirmation failed')
            }, status=status.HTTP_400_BAD_REQUEST)


class PaymentStatusView(APIView):
    """
    Check payment status - GET /api/v1/payment/status/<checkout_id>/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, checkout_id):
        try:
            payment = Payment.objects.get(checkout_id=checkout_id)
            
            response_data = {
                'status': payment.status,
                'amount': float(payment.amount)
            }
            
            if payment.status == 'completed':
                try:
                    receipt = DigitalReceipt.objects.filter(payment=payment).first()
                    if receipt:
                        response_data['receipt_number'] = receipt.receipt_number
                except Exception as e:
                    print(f"[PaymentStatus] Error fetching receipt: {e}")
            
            return Response(response_data, status=200)
            
        except Payment.DoesNotExist:
            return Response({'status': 'not_found'}, status=404)


class TodayPaymentStatusView(APIView):
    """
    Check if trader has paid today - GET /api/v1/payment/today-status/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can check payment status'
            }, status=status.HTTP_403_FORBIDDEN)
        
        trader = request.user.trader_profile
        today = timezone.now().date()
        
        has_paid = Payment.has_paid_on_date(trader, today)
        
        # Check if trader has an approved excuse for today
        excuse = Excuse.objects.filter(
            trader=trader,
            excuse_date=today,
            status__in=['approved', 'auto_approved']
        ).first()
        
        pending_excuse = Excuse.objects.filter(
            trader=trader,
            excuse_date=today,
            status='pending'
        ).first()
        
        if has_paid:
            status_text = 'paid'
            message = 'You have paid for today'
        elif excuse:
            status_text = 'excused'
            message = f'You are excused for today ({excuse.get_excuse_type_display()})'
        elif pending_excuse:
            status_text = 'pending_excuse'
            message = 'Your excuse request is pending review'
        else:
            status_text = 'pending'
            message = 'You have not paid for today'
        
        return Response({
            'success': True,
            'has_paid': has_paid,
            'status': status_text,
            'message': message,
            'amount': float(trader.fixed_daily_levy) if not has_paid else 0,
            'excuse_details': {
                'type': excuse.excuse_type if excuse else None,
                'reason': excuse.reason if excuse else None,
            } if excuse or pending_excuse else None
        }, status=200)


class MonthlyPaymentStatusView(APIView):
    """
    Get monthly payment status - GET /api/v1/payment/monthly-status/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can view payment status'
            }, status=status.HTTP_403_FORBIDDEN)
        
        trader = request.user.trader_profile
        today = timezone.now().date()
        month_start = today.replace(day=1)
        
        # Count paid days this month
        days_paid = Payment.objects.filter(
            trader=trader,
            status='completed',
            payment_for_date__gte=month_start,
            payment_for_date__lte=today
        ).count()
        
        # Count excused days this month
        days_excused = Excuse.objects.filter(
            trader=trader,
            status__in=['approved', 'auto_approved'],
            excuse_date__gte=month_start,
            excuse_date__lte=today
        ).count()
        
        # Total days in month
        if today.month == 12:
            next_month = today.replace(year=today.year + 1, month=1, day=1)
        else:
            next_month = today.replace(month=today.month + 1, day=1)
        days_in_month = (next_month - month_start).days
        
        total_covered = days_paid + days_excused
        remaining = days_in_month - total_covered
        
        return Response({
            'success': True,
            'data': {
                'days_paid': days_paid,
                'days_excused': days_excused,
                'days_in_month': days_in_month,
                'days_remaining': remaining,
                'completion_percentage': round((total_covered / days_in_month) * 100, 2) if days_in_month > 0 else 0,
                'total_amount_paid': float(days_paid * trader.fixed_daily_levy),
                'expected_amount': float(days_in_month * trader.fixed_daily_levy),
                'status': 'completed' if total_covered >= days_in_month else 'pending' if total_covered == 0 else 'partial'
            }
        }, status=status.HTTP_200_OK)


# ============================================================================
# PAYMENT HISTORY VIEW
# ============================================================================

class PaymentHistoryView(APIView):
    """
    Get payment history - GET /api/v1/payment/history/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        trader_id = request.query_params.get('trader_id')
        
        if request.user.user_type == 'authority' and trader_id:
            return self._get_payments_for_trader(request, trader_id)
        elif request.user.user_type == 'trader':
            return self._get_my_payments(request)
        elif request.user.user_type == 'authority':
            return Response({
                'success': False,
                'error': 'trader_id parameter is required for authority users'
            }, status=status.HTTP_400_BAD_REQUEST)
        else:
            return Response({
                'success': False,
                'error': 'Access denied'
            }, status=status.HTTP_403_FORBIDDEN)
    
    def _get_my_payments(self, request):
        try:
            trader = request.user.trader_profile
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        payments = Payment.objects.filter(trader=trader).order_by('-payment_date')
        serializer = PaymentHistorySerializer(payments, many=True)
        
        return Response({
            'success': True,
            'payments': serializer.data
        }, status=status.HTTP_200_OK)
    
    def _get_payments_for_trader(self, request, trader_id):
        try:
            staff = request.user.authority_profile
        except AuthorityProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Staff profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if not staff.has_permission('P011') and not staff.has_permission('P006'):
            return Response({
                'success': False,
                'error': 'Permission denied. P011 or P006 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            trader = TraderProfile.objects.get(id=trader_id)
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if not staff.has_permission('P018') and trader.assigned_zone != staff.assigned_zone:
            return Response({
                'success': False,
                'error': 'Access denied. Trader not in your zone.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        payments = Payment.objects.filter(trader=trader).order_by('-payment_date')
        serializer = PaymentHistorySerializer(payments, many=True)
        
        total_paid = Payment.objects.filter(
            trader=trader,
            status='completed'
        ).aggregate(total=Sum('amount'))['total'] or 0
        
        return Response({
            'success': True,
            'payments': serializer.data,
            'summary': {'total_paid': float(total_paid)}
        }, status=status.HTTP_200_OK)


# ============================================================================
# AUTHORITY PAYMENTS LIST VIEW
# ============================================================================

class AuthorityPaymentListView(APIView):
    """
    Get all payments (Authority) - GET /api/v1/authority/payments/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if request.user.user_type != 'authority':
            return Response({
                'success': False,
                'error': 'Access denied. Authority staff only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            staff = request.user.authority_profile
        except AuthorityProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Staff profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if not staff.has_permission('P011') and not staff.has_permission('P006'):
            return Response({
                'success': False,
                'error': 'Permission denied. P011 or P006 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        payments = Payment.objects.select_related('trader__user').all().order_by('-payment_date')
        
        if not staff.has_permission('P018') and staff.assigned_zone:
            payments = payments.filter(trader__assigned_zone=staff.assigned_zone)
        
        status_filter = request.query_params.get('status')
        if status_filter:
            payments = payments.filter(status=status_filter)
        
        start_date = request.query_params.get('start_date')
        if start_date:
            payments = payments.filter(payment_date__gte=start_date)
        
        end_date = request.query_params.get('end_date')
        if end_date:
            payments = payments.filter(payment_date__lte=end_date)
        
        search = request.query_params.get('search')
        if search:
            payments = payments.filter(
                Q(receipt_number__icontains=search) |
                Q(trader__trader_id_code__icontains=search) |
                Q(trader__user__full_name__icontains=search) |
                Q(trader__user__phone_number__icontains=search)
            )
        
        payment_data = []
        for payment in payments:
            payment_data.append({
                'id': payment.id,
                'payment_date': payment.payment_date,
                'payment_for_date': payment.payment_for_date,
                'amount': float(payment.amount),
                'payment_method': payment.payment_method,
                'receipt_number': payment.receipt_number,
                'status': payment.status,
                'trader_name': payment.trader.user.full_name,
                'trader_id': payment.trader.trader_id_code,
            })
        
        total_collected = payments.filter(status='completed').aggregate(total=Sum('amount'))['total'] or 0
        completed_count = payments.filter(status='completed').count()
        pending_count = payments.filter(status='pending').count()
        failed_count = payments.filter(status='failed').count()
        total_count = payments.count()
        
        return Response({
            'success': True,
            'payments': payment_data,
            'total_count': total_count,
            'summary': {
                'total_collected': float(total_collected),
                'completed': completed_count,
                'pending': pending_count,
                'failed': failed_count,
            }
        }, status=status.HTTP_200_OK)


class AuthorityPaymentDetailView(APIView):
    """
    Get payment details (Authority) - GET /api/v1/authority/payments/<payment_id>/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, payment_id):
        if request.user.user_type != 'authority':
            return Response({
                'success': False,
                'error': 'Access denied. Authority staff only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            staff = request.user.authority_profile
        except AuthorityProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Staff profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if not staff.has_permission('P011') and not staff.has_permission('P006'):
            return Response({
                'success': False,
                'error': 'Permission denied. P011 or P006 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            payment = Payment.objects.select_related('trader', 'trader__user').get(id=payment_id)
        except Payment.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Payment not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if not staff.has_permission('P018') and payment.trader.assigned_zone != staff.assigned_zone:
            return Response({
                'success': False,
                'error': 'Access denied. Trader not in your zone.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        receipt = DigitalReceipt.objects.filter(payment=payment).first()
        trader_user = payment.trader.user
        
        return Response({
            'success': True,
            'payment': {
                'id': payment.id,
                'payment_date': payment.payment_date,
                'payment_for_date': payment.payment_for_date,
                'amount': float(payment.amount),
                'receipt_number': receipt.receipt_number if receipt else None,
                'status': payment.status,
                'checkout_id': payment.checkout_id,
                'transaction_id': payment.transaction_id,
                'reference': getattr(payment, 'reference', None),
                'payment_method': payment.payment_method,
                'trader_name': trader_user.full_name or trader_user.get_full_name() or trader_user.username,
                'trader_id': payment.trader.trader_id_code,
                'trader_phone': trader_user.phone_number,
                'trader_email': trader_user.email,
                'trader_category': payment.trader.category,
                'trader_business_type': payment.trader.business_type,
                'trader': {
                    'id': payment.trader.id,
                    'trader_id': payment.trader.trader_id_code,
                    'full_name': trader_user.full_name,
                    'phone_number': trader_user.phone_number,
                    'business_type': payment.trader.business_type,
                    'category': payment.trader.category,
                },
                'receipt_sent': bool(receipt),
            }
        }, status=status.HTTP_200_OK)


class VerifyPaymentView(APIView):
    """
    Verify payment by receipt number (Authority) - POST /api/v1/payment/verify/
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        if request.user.user_type != 'authority':
            return Response({
                'success': False,
                'error': 'Access denied. Authority staff only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            staff = request.user.authority_profile
        except AuthorityProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Staff profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if not staff.has_permission('P001'):
            return Response({
                'success': False,
                'error': 'Permission denied. P001 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        receipt_no = request.data.get('receipt_no')
        
        if not receipt_no:
            return Response({
                'success': False,
                'error': 'receipt_no is required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            receipt = DigitalReceipt.objects.get(receipt_number=receipt_no)
            payment = receipt.payment
        except DigitalReceipt.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Receipt not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if not staff.has_permission('P018') and payment.trader.assigned_zone != staff.assigned_zone:
            return Response({
                'success': False,
                'error': 'Access denied. Trader not in your zone.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        return Response({
            'success': True,
            'verified': True,
            'payment': {
                'id': payment.id,
                'amount': float(payment.amount),
                'payment_date': payment.payment_date,
                'payment_for_date': payment.payment_for_date,
                'status': payment.status,
                'trader_name': payment.trader.user.full_name,
                'trader_id': payment.trader.trader_id_code,
            }
        }, status=status.HTTP_200_OK)


# ============================================================================
# RECEIPT VIEWS
# ============================================================================

class ReceiptView(APIView):
    """
    Get receipt details - GET /api/v1/receipt/<receipt_number>/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, receipt_number):
        try:
            receipt = DigitalReceipt.objects.select_related(
                'trader', 'trader__user', 'payment'
            ).get(receipt_number=receipt_number)
        except DigitalReceipt.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Receipt not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if request.user.user_type == 'trader':
            try:
                trader = request.user.trader_profile
                if receipt.trader.id != trader.id:
                    return Response({
                        'success': False,
                        'error': 'Access denied. This receipt does not belong to you.'
                    }, status=status.HTTP_403_FORBIDDEN)
            except TraderProfile.DoesNotExist:
                return Response({
                    'success': False,
                    'error': 'Trader profile not found'
                }, status=status.HTTP_404_NOT_FOUND)
        
        elif request.user.user_type == 'authority':
            try:
                staff = request.user.authority_profile
            except AuthorityProfile.DoesNotExist:
                return Response({
                    'success': False,
                    'error': 'Staff profile not found'
                }, status=status.HTTP_404_NOT_FOUND)
            
            if not staff.has_permission('P011') and not staff.has_permission('P006'):
                return Response({
                    'success': False,
                    'error': 'Permission denied. P011 or P006 required.'
                }, status=status.HTTP_403_FORBIDDEN)
            
            if not staff.has_permission('P018') and receipt.trader.assigned_zone != staff.assigned_zone:
                return Response({
                    'success': False,
                    'error': 'Access denied. Trader not in your zone.'
                }, status=status.HTTP_403_FORBIDDEN)
        
        else:
            return Response({
                'success': False,
                'error': 'Access denied. Only traders and authority staff can view receipts.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        receipt_data = ReceiptService.get_receipt_data(receipt)
        return Response(receipt_data, status=status.HTTP_200_OK)


class ReceiptPDFView(APIView):
    """
    Download receipt PDF - GET /api/v1/receipt/<receipt_number>/pdf/
    """
    permission_classes = [IsAuthenticated]
    renderer_classes = [PDFRenderer]
    
    def get(self, request, receipt_number):
        try:
            receipt = DigitalReceipt.objects.select_related(
                'trader', 'trader__user', 'payment'
            ).get(receipt_number=receipt_number)
        except DigitalReceipt.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Receipt not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if request.user.user_type == 'trader':
            try:
                trader = request.user.trader_profile
                if receipt.trader.id != trader.id:
                    return Response({
                        'success': False,
                        'error': 'Access denied. This receipt does not belong to you.'
                    }, status=status.HTTP_403_FORBIDDEN)
            except TraderProfile.DoesNotExist:
                return Response({
                    'success': False,
                    'error': 'Trader profile not found'
                }, status=status.HTTP_404_NOT_FOUND)
        
        elif request.user.user_type == 'authority':
            try:
                staff = request.user.authority_profile
            except AuthorityProfile.DoesNotExist:
                return Response({
                    'success': False,
                    'error': 'Staff profile not found'
                }, status=status.HTTP_404_NOT_FOUND)
            
            if not staff.has_permission('P011') and not staff.has_permission('P006'):
                return Response({
                    'success': False,
                    'error': 'Permission denied. P011 or P006 required.'
                }, status=status.HTTP_403_FORBIDDEN)
            
            if not staff.has_permission('P018') and receipt.trader.assigned_zone != staff.assigned_zone:
                return Response({
                    'success': False,
                    'error': 'Access denied. Trader not in your zone.'
                }, status=status.HTTP_403_FORBIDDEN)
        
        else:
            return Response({
                'success': False,
                'error': 'Access denied'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            pdf_content = ReceiptService.generate_pdf(receipt)
        except Exception as e:
            print(f"[PDF] PDF generation error: {e}")
            traceback.print_exc()
            return Response({
                'success': False,
                'error': 'Failed to generate PDF'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        if not pdf_content:
            return Response({
                'success': False,
                'error': 'Failed to generate PDF content'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        response = Response(pdf_content, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="receipt_{receipt.receipt_number}.pdf"'
        response['Content-Length'] = len(pdf_content)
        
        return response


# ============================================================================
# MERCHANT VIEWS
# ============================================================================

class MerchantBalanceView(APIView):
    """
    Get merchant balance - GET /api/v1/merchant/balance/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if request.user.user_type not in ['authority', 'admin']:
            return Response({
                'success': False,
                'error': 'Permission denied'
            }, status=status.HTTP_403_FORBIDDEN)
        
        levypesa = LevypesaService()
        result = levypesa.get_merchant_balance()
        
        return Response(result, status=status.HTTP_200_OK)


class MerchantTransactionsView(APIView):
    """
    Get merchant transactions - GET /api/v1/merchant/transactions/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if request.user.user_type not in ['authority', 'admin']:
            return Response({
                'success': False,
                'error': 'Permission denied'
            }, status=status.HTTP_403_FORBIDDEN)
        
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        levypesa = LevypesaService()
        result = levypesa.get_merchant_transactions(start_date, end_date)
        
        return Response(result, status=status.HTTP_200_OK)


# ============================================================================
# PAYMENT CALLBACK VIEW
# ============================================================================

@method_decorator(csrf_exempt, name='dispatch')
class PaymentCallbackView(APIView):
    """
    Payment callback from Levypesa - POST /api/v1/payment/callback/
    
    FAST RESPONSE FLOW:
    1. Update payment status
    2. Mark payment as completed
    3. Generate receipt
    4. Return receipt to frontend IMMEDIATELY
    5. Background thread sends notifications
    """
    permission_classes = [AllowAny]
    
    def post(self, request):
        from decimal import Decimal
        
        data = request.data
        checkout_id = data.get('checkout_id')
        merchant_reference = data.get('merchant_reference') or data.get('reference')
        status_from_levypesa = data.get('status')
        transaction_reference = data.get('transaction_reference') or data.get('transaction_id')
        amount = data.get('amount')
        
        print(f"\n[CALLBACK] ========== START ==========")
        print(f"[CALLBACK] Checkout ID: {checkout_id}")
        print(f"[CALLBACK] Reference: {merchant_reference}")
        print(f"[CALLBACK] Status: {status_from_levypesa}")
        print(f"[CALLBACK] Transaction: {transaction_reference}")
        print(f"[CALLBACK] Amount: {amount}")
        
        try:
            payment = Payment.objects.get(Q(reference=merchant_reference) | Q(checkout_id=checkout_id))
            print(f"[CALLBACK] Payment found: {payment.id}")
            print(f"[CALLBACK] Trader: {payment.trader.trader_id_code}")
        except Payment.DoesNotExist:
            print(f"[CALLBACK] Payment not found for reference: {merchant_reference}")
            return Response({
                'success': False, 
                'error': 'Payment not found'
            }, status=404)
        
        # STEP 1: Update payment status
        if status_from_levypesa and status_from_levypesa.upper() == 'SUCCESS':
            # Complete the payment using the model method
            payment.complete()
            print(f"[CALLBACK] Payment status updated to: COMPLETED")
        else:
            payment.status = 'failed'
            payment.save()
            print(f"[CALLBACK] Payment status updated to: FAILED")
            return Response({
                'success': False, 
                'error': 'Payment failed'
            }, status=400)
        
        # STEP 2: Generate receipt
        receipt_data = None
        receipt_id = None
        
        try:
            receipt = ReceiptService.generate_receipt(payment.id)
            receipt_data = ReceiptService.get_receipt_data(receipt)
            receipt_id = receipt.id
            print(f"[CALLBACK] Receipt generated: {receipt.receipt_number}")
            
        except Exception as e:
            print(f"[CALLBACK] Receipt generation error: {e}")
            traceback.print_exc()
            receipt_data = {
                'success': True,
                'receipt': None,
                'warning': 'Receipt generation pending, will be available shortly'
            }
        
        # STEP 3: Return response immediately
        response = Response(receipt_data, status=200)
        
        # STEP 4: Send notifications in background
        if receipt_id:
            threading.Thread(
                target=ReceiptService.send_notifications_by_receipt,
                args=(receipt_id,),
                daemon=True
            ).start()
        else:
            threading.Thread(
                target=ReceiptService.send_notifications,
                args=(payment.id,),
                daemon=True
            ).start()
        
        print(f"[CALLBACK] ========== END ==========")
        return response


# ============================================================================
# TRADER NOTIFICATION VIEWS
# ============================================================================

class TraderNotificationListView(APIView):
    """
    Get trader's notifications - GET /api/v1/trader/notifications/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can view their notifications'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            trader = request.user.trader_profile
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        notifications = NotificationLog.objects.filter(
            recipient_type='trader',
            recipient_id=trader.id
        ).order_by('-created_at')
        
        channel = request.query_params.get('channel')
        if channel:
            notifications = notifications.filter(channel=channel)
        
        notification_type = request.query_params.get('type')
        if notification_type:
            notifications = notifications.filter(notification_type=notification_type)
        
        status_filter = request.query_params.get('status')
        if status_filter:
            notifications = notifications.filter(status=status_filter)
        
        unread_count = NotificationLog.objects.filter(
            recipient_type='trader',
            recipient_id=trader.id,
            channel='in_app',
            is_read=False
        ).count()
        
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 20))
        start = (page - 1) * page_size
        end = start + page_size
        
        total = notifications.count()
        paginated = notifications[start:end]
        
        notification_data = []
        for notif in paginated:
            notification_data.append({
                'id': notif.id,
                'title': notif.subject or 'Notification',
                'message': notif.message,
                'channel': notif.channel,
                'channel_display': notif.get_channel_display(),
                'type': notif.notification_type,
                'type_display': notif.get_notification_type_display(),
                'status': notif.status,
                'status_display': notif.get_status_display(),
                'is_read': notif.is_read if notif.channel == 'in_app' else True,
                'created_at': notif.created_at.isoformat(),
                'sent_at': notif.sent_at.isoformat() if notif.sent_at else None,
                'read_at': notif.read_at.isoformat() if notif.read_at else None,
                'action_url': notif.action_url,
            })
        
        return Response({
            'success': True,
            'notifications': notification_data,
            'unread_count': unread_count,
            'pagination': {
                'total': total,
                'page': page,
                'page_size': page_size,
                'total_pages': (total + page_size - 1) // page_size if total > 0 else 0
            }
        }, status=status.HTTP_200_OK)


class TraderNotificationDetailView(APIView):
    """
    Get single notification details - GET /api/v1/trader/notifications/{id}/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, notification_id):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can view notifications'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            trader = request.user.trader_profile
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        try:
            notif = NotificationLog.objects.get(
                id=notification_id,
                recipient_type='trader',
                recipient_id=trader.id
            )
        except NotificationLog.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Notification not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if notif.channel == 'in_app' and not notif.is_read:
            notif.is_read = True
            notif.read_at = timezone.now()
            notif.save()
        
        return Response({
            'success': True,
            'notification': {
                'id': notif.id,
                'title': notif.subject or 'Notification',
                'message': notif.message,
                'channel': notif.channel,
                'channel_display': notif.get_channel_display(),
                'type': notif.notification_type,
                'type_display': notif.get_notification_type_display(),
                'status': notif.status,
                'status_display': notif.get_status_display(),
                'is_read': notif.is_read if notif.channel == 'in_app' else True,
                'created_at': notif.created_at.isoformat(),
                'sent_at': notif.sent_at.isoformat() if notif.sent_at else None,
                'read_at': notif.read_at.isoformat() if notif.read_at else None,
                'action_url': notif.action_url,
                'error_message': notif.error_message if notif.status == 'failed' else None,
            }
        }, status=status.HTTP_200_OK)


class TraderNotificationMarkReadView(APIView):
    """
    Mark a single notification as read - PUT /api/v1/trader/notifications/{id}/read/
    """
    permission_classes = [IsAuthenticated]
    
    def put(self, request, notification_id):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can mark notifications'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            trader = request.user.trader_profile
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        try:
            notif = NotificationLog.objects.get(
                id=notification_id,
                recipient_type='trader',
                recipient_id=trader.id,
                channel='in_app'
            )
        except NotificationLog.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Notification not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if not notif.is_read:
            notif.is_read = True
            notif.read_at = timezone.now()
            notif.save()
        
        return Response({
            'success': True,
            'message': 'Notification marked as read'
        }, status=status.HTTP_200_OK)


class TraderNotificationMarkAllReadView(APIView):
    """
    Mark all notifications as read - PUT /api/v1/trader/notifications/mark-all-read/
    """
    permission_classes = [IsAuthenticated]
    
    def put(self, request):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can mark notifications'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            trader = request.user.trader_profile
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        updated = NotificationLog.objects.filter(
            recipient_type='trader',
            recipient_id=trader.id,
            channel='in_app',
            is_read=False
        ).update(
            is_read=True,
            read_at=timezone.now()
        )
        
        return Response({
            'success': True,
            'message': f'Marked {updated} notification(s) as read',
            'updated_count': updated
        }, status=status.HTTP_200_OK)


class TraderNotificationUnreadCountView(APIView):
    """
    Get unread notification count - GET /api/v1/trader/notifications/unread/
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can view their notifications'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            trader = request.user.trader_profile
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        unread_count = NotificationLog.objects.filter(
            recipient_type='trader',
            recipient_id=trader.id,
            channel='in_app',
            is_read=False
        ).count()
        
        return Response({
            'success': True,
            'unread_count': unread_count
        }, status=status.HTTP_200_OK)


class TraderNotificationDeleteReadView(APIView):
    """
    Delete all read notifications - DELETE /api/v1/trader/notifications/delete-read/
    """
    permission_classes = [IsAuthenticated]
    
    def delete(self, request):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can delete notifications'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            trader = request.user.trader_profile
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        deleted = NotificationLog.objects.filter(
            recipient_type='trader',
            recipient_id=trader.id,
            channel='in_app',
            is_read=True
        ).delete()
        
        return Response({
            'success': True,
            'message': f'Deleted {deleted[0]} notification(s)',
            'deleted_count': deleted[0]
        }, status=status.HTTP_200_OK)