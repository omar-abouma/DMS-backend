# apps/trading/views.py - COMPLETE FIXED VERSION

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

from apps.core.models import TraderProfile, AuthorityProfile, PaymentMode, TraderBusiness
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


# ============================================================================
# INITIATE PAYMENT VIEW
# ============================================================================

class InitiatePaymentView(APIView):
    """
    Initiate payment - POST /api/v1/payment/initiate/
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can initiate payments'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            trader = request.user.trader_profile
        except TraderProfile.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Trader profile not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        business_ids = request.data.get('business_ids', [])
        phone_number = request.data.get('phone_number', request.user.phone_number)
        amount = request.data.get('amount')
        
        if business_ids:
            businesses = TraderBusiness.objects.filter(
                id__in=business_ids,
                trader=trader,
                status='active'
            )
            if businesses.count() != len(business_ids):
                return Response({
                    'success': False,
                    'error': 'One or more businesses not found or not active'
                }, status=status.HTTP_400_BAD_REQUEST)
        else:
            businesses = trader.get_active_businesses()
            if not businesses.exists():
                return Response({
                    'success': False,
                    'error': 'No active businesses found'
                }, status=status.HTTP_400_BAD_REQUEST)
        
        total_amount = sum(float(b.fixed_daily_levy) for b in businesses)
        
        if amount:
            if Decimal(str(amount)) != total_amount:
                return Response({
                    'success': False,
                    'error': f'Amount mismatch. Expected {total_amount:,.0f} TZS',
                    'expected_amount': float(total_amount)
                }, status=status.HTTP_400_BAD_REQUEST)
        
        today = timezone.now().date()
        
        paid_businesses = []
        unpaid_businesses = []
        
        for business in businesses:
            if Payment.has_business_paid_on_date(business, today):
                paid_businesses.append(business)
            else:
                unpaid_businesses.append(business)
        
        if not unpaid_businesses:
            return Response({
                'success': False,
                'error': 'All selected businesses have already been paid for today',
                'status': 'completed',
                'already_paid': True,
                'all_paid': True,
                'paid_businesses': [
                    {'id': b.id, 'name': b.business_name, 'amount': float(b.fixed_daily_levy)}
                    for b in paid_businesses
                ]
            }, status=status.HTTP_400_BAD_REQUEST)
        
        all_businesses = trader.get_active_businesses()
        all_paid = all(
            Payment.has_business_paid_on_date(b, today) 
            for b in all_businesses
        )
        
        if all_paid:
            return Response({
                'success': False,
                'error': 'All your businesses have already been paid for today. Thank you!',
                'status': 'completed',
                'already_paid': True,
                'all_paid': True,
            }, status=status.HTTP_400_BAD_REQUEST)
        
        pending_payments = Payment.objects.filter(
            trader=trader,
            payment_for_date=today,
            status='pending'
        )
        if pending_payments.count() > 0:
            pending_payments.delete()
            print(f"✅ Deleted {pending_payments.count()} pending payments for trader {trader.id}")
        
        total_amount = sum(float(b.fixed_daily_levy) for b in unpaid_businesses)
        reference = f"DMS-{trader.trader_id_code}-{int(timezone.now().timestamp())}"
        
        if len(unpaid_businesses) == 1:
            payment_scope = 'single'
        elif len(unpaid_businesses) == businesses.count():
            payment_scope = 'all'
        else:
            payment_scope = 'multiple'
        
        payment = Payment.objects.create(
            trader=trader,
            amount=total_amount,
            reference=reference,
            status='pending',
            payment_for_date=today,
            payment_scope=payment_scope,
            covered_businesses=[b.id for b in unpaid_businesses]
        )
        
        if len(unpaid_businesses) == 1:
            payment.business = unpaid_businesses[0]
            payment.save()
        
        print(f"[INITIATE] Payment created: {payment.id}, amount: {total_amount}, scope: {payment_scope}")
        print(f"[INITIATE] Unpaid businesses: {[b.id for b in unpaid_businesses]}")
        
        try:
            levypesa = LevypesaService()
            result = levypesa.initiate_payment(total_amount, phone_number, reference)
            
            if result.get('success'):
                payment.transaction_id = result.get('transaction_id')
                payment.checkout_id = result.get('checkout_id')
                payment.save()
                
                return Response({
                    'success': True,
                    'payment': {
                        'total_amount': float(total_amount),
                        'businesses': [
                            {
                                'id': b.id,
                                'name': b.business_name,
                                'business_type': b.get_business_type_display(),
                                'category': b.category,
                                'category_display': b.get_category_display(),
                                'amount': float(b.fixed_daily_levy)
                            }
                            for b in unpaid_businesses
                        ],
                        'business_count': len(unpaid_businesses),
                        'payment_scope': payment_scope,
                        'paid_count': len(paid_businesses),
                        'unpaid_count': len(unpaid_businesses),
                        'reference': reference,
                        'checkout_id': result.get('checkout_id'),
                        'transaction_id': result.get('transaction_id')
                    }
                }, status=status.HTTP_200_OK)
            else:
                payment.status = 'failed'
                payment.save()
                return Response({
                    'success': False,
                    'error': result.get('error', 'Payment initiation failed'),
                    'status': 'failed'
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            payment.status = 'failed'
            payment.save()
            return Response({
                'success': False,
                'error': str(e),
                'status': 'failed'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ============================================================================
# CONFIRM PAYMENT VIEW
# ============================================================================

class ConfirmPaymentView(APIView):
    """
    Confirm payment - POST /api/v1/payment/confirm/
    """
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        print(f"\n[CONFIRM] ===== START =====")
        print(f"[CONFIRM] User: {request.user.username}")
        print(f"[CONFIRM] Full request data: {request.data}")
        
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can confirm payments'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = PaymentConfirmSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors,
                'received_data': dict(request.data)
            }, status=status.HTTP_400_BAD_REQUEST)
        
        checkout_id = serializer.validated_data['checkout_id']
        pin = serializer.validated_data['pin']
        
        try:
            payment = Payment.objects.get(
                checkout_id=checkout_id, 
                trader=request.user.trader_profile
            )
            print(f"[CONFIRM] Payment found: {payment.id}, status: {payment.status}")
        except Payment.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Payment not found for this checkout_id',
                'checkout_id': checkout_id
            }, status=status.HTTP_404_NOT_FOUND)
        
        if payment.status == 'completed':
            return Response({
                'success': True,
                'already_paid': True,
                'status': 'completed',
                'message': 'Payment already completed',
                'receipt_number': payment.receipt_number
            }, status=status.HTTP_200_OK)
        
        if payment.status == 'processing':
            return Response({
                'success': True,
                'status': 'processing',
                'message': 'Payment is already being processed',
                'checkout_id': checkout_id,
                'transaction_reference': payment.transaction_id
            }, status=status.HTTP_200_OK)
        
        today = timezone.now().date()
        old_pending = Payment.objects.filter(
            trader=request.user.trader_profile,
            payment_for_date=today,
            status='pending'
        ).exclude(id=payment.id)
        if old_pending.count() > 0:
            old_pending.delete()
            print(f"[CONFIRM] Deleted {old_pending.count()} old pending payments")
        
        try:
            levypesa = LevypesaService()
            result = levypesa.confirm_payment(checkout_id, pin)
            
            if result and result.get('success'):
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
                error_msg = result.get('error', 'Payment confirmation failed') if result else 'No response'
                return Response({
                    'success': False,
                    'error': error_msg,
                    'status': 'failed'
                }, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            payment.status = 'failed'
            payment.save()
            return Response({
                'success': False,
                'error': f'Payment gateway error: {str(e)}',
                'status': 'failed'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ============================================================================
# TODAY PAYMENT STATUS VIEW
# ============================================================================
# apps/trading/views.py - TodayPaymentStatusView (COMPLETE FIXED)

class TodayPaymentStatusView(APIView):
    """
    Check if trader has paid today - GET /api/v1/payment/today-status/
    
    UPDATED: Always returns receipt_number if payment exists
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
        
        # ============================================
        # GET PER-BUSINESS STATUS
        # ============================================
        businesses = trader.get_active_businesses()
        business_statuses = []
        
        total_daily_levy = 0
        total_paid = 0
        total_excused = 0
        
        for business in businesses:
            has_paid = Payment.has_business_paid_on_date(business, today)
            has_excuse = business.has_excuse_on_date(today)
            
            daily_levy = float(business.fixed_daily_levy)
            total_daily_levy += daily_levy
            
            if has_paid:
                total_paid += daily_levy
            if has_excuse:
                total_excused += daily_levy
            
            business_statuses.append({
                'id': business.id,
                'name': business.business_name,
                'business_type': business.get_business_type_display(),
                'category': business.category,
                'category_display': business.get_category_display(),
                'daily_levy': daily_levy,
                'has_paid': has_paid,
                'has_excuse': has_excuse,
                'is_compliant': has_paid or has_excuse,
                'status': 'paid' if has_paid else 'excused' if has_excuse else 'pending'
            })
        
        all_paid = all(b['has_paid'] for b in business_statuses) if business_statuses else False
        any_paid = any(b['has_paid'] for b in business_statuses) if business_statuses else False
        
        # Check overall status
        if all_paid:
            status_text = 'paid'
            message = 'All businesses have been paid for today'
        elif any_paid:
            status_text = 'partial'
            message = 'Some businesses have been paid for today'
        elif any(b['has_excuse'] for b in business_statuses):
            status_text = 'excused'
            message = 'Some businesses are excused for today'
        else:
            status_text = 'pending'
            message = 'No businesses have been paid for today'
        
        # ============================================
        # ✅ FIXED: ALWAYS GET RECEIPT NUMBER
        # ============================================
        receipt_number = None
        
        # 1. Check from Payment
        latest_payment = Payment.objects.filter(
            trader=trader,
            payment_for_date=today,
            status='completed'
        ).order_by('-payment_date').first()
        
        if latest_payment and latest_payment.receipt_number:
            receipt_number = latest_payment.receipt_number
            print(f"[TodayPaymentStatus] Receipt from Payment: {receipt_number}")
        
        # 2. If not found, check from DigitalReceipt
        if not receipt_number:
            from .models import DigitalReceipt
            receipt = DigitalReceipt.objects.filter(
                trader=trader,
                payment__payment_for_date=today,
                payment__status='completed'
            ).order_by('-generated_at').first()
            if receipt:
                receipt_number = receipt.receipt_number
                print(f"[TodayPaymentStatus] Receipt from DigitalReceipt: {receipt_number}")
        
        # 3. If still not found, try to generate receipt
        if not receipt_number and latest_payment:
            try:
                from .services import ReceiptService
                receipt = ReceiptService.generate_receipt(latest_payment.id)
                if receipt:
                    receipt_number = receipt.receipt_number
                    print(f"[TodayPaymentStatus] Receipt generated: {receipt_number}")
            except Exception as e:
                print(f"[TodayPaymentStatus] Failed to generate receipt: {e}")
        
        print(f"[TodayPaymentStatus] Final receipt_number: {receipt_number}")
        
        # Get excuse details if any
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
        
        return Response({
            'success': True,
            'has_paid': all_paid,
            'status': status_text,
            'message': message,
            'total_daily_levy': total_daily_levy,
            'total_paid_today': total_paid,
            'total_excused_today': total_excused,
            'total_due_today': total_daily_levy - total_paid - total_excused,
            'business_count': len(business_statuses),
            'businesses_paid': sum(1 for b in business_statuses if b['has_paid']),
            'businesses_excused': sum(1 for b in business_statuses if b['has_excuse']),
            'businesses_unpaid': sum(1 for b in business_statuses if not b['has_paid'] and not b['has_excuse']),
            'businesses': business_statuses,
            'receipt_number': receipt_number,  # ✅ ALWAYS SEND
            'excuse_details': {
                'type': excuse.excuse_type if excuse else None,
                'reason': excuse.reason if excuse else None,
                'business_id': excuse.business_id if excuse else None,
                'business_name': excuse.business.business_name if excuse and excuse.business else None,
            } if excuse or pending_excuse else None
        }, status=200)
# ============================================================================
# MONTHLY PAYMENT STATUS VIEW
# ============================================================================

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
        
        if today.month == 12:
            next_month = today.replace(year=today.year + 1, month=1, day=1)
        else:
            next_month = today.replace(month=today.month + 1, day=1)
        days_in_month = (next_month - month_start).days
        
        businesses = trader.get_active_businesses()
        business_breakdown = []
        
        total_days_paid = 0
        total_days_excused = 0
        total_amount_paid = 0
        total_expected = 0
        
        for business in businesses:
            days_paid = Payment.objects.filter(
                Q(business=business) | Q(covered_businesses__contains=[business.id]),
                status='completed',
                payment_for_date__gte=month_start,
                payment_for_date__lte=today
            ).count()
            
            days_excused = Excuse.objects.filter(
                business=business,
                status__in=['approved', 'auto_approved'],
                excuse_date__gte=month_start,
                excuse_date__lte=today
            ).count()
            
            daily_levy = float(business.fixed_daily_levy)
            amount_paid = days_paid * daily_levy
            expected = days_in_month * daily_levy
            
            total_days_paid += days_paid
            total_days_excused += days_excused
            total_amount_paid += amount_paid
            total_expected += expected
            
            business_breakdown.append({
                'business_id': business.id,
                'business_name': business.business_name,
                'business_type': business.get_business_type_display(),
                'category': business.category,
                'category_display': business.get_category_display(),
                'daily_levy': daily_levy,
                'days_paid': days_paid,
                'days_excused': days_excused,
                'days_remaining': days_in_month - days_paid - days_excused,
                'completion_percentage': round(((days_paid + days_excused) / days_in_month) * 100, 2) if days_in_month > 0 else 0,
                'total_amount_paid': amount_paid,
                'expected_amount': expected,
                'status': 'completed' if days_paid >= days_in_month else 'completed_with_excuses' if (days_paid + days_excused) >= days_in_month else 'partial' if days_paid > 0 else 'pending'
            })
        
        total_covered = total_days_paid + total_days_excused
        remaining = days_in_month - total_covered
        
        if total_days_paid >= days_in_month:
            overall_status = 'completed'
        elif total_covered >= days_in_month:
            overall_status = 'completed_with_excuses'
        elif total_days_paid > 0:
            overall_status = 'partial'
        else:
            overall_status = 'pending'
        
        return Response({
            'success': True,
            'data': {
                'days_paid': total_days_paid,
                'days_excused': total_days_excused,
                'days_in_month': days_in_month,
                'days_remaining': remaining,
                'completion_percentage': round((total_covered / days_in_month) * 100, 2) if days_in_month > 0 else 0,
                'total_amount_paid': total_amount_paid,
                'expected_amount': total_expected,
                'status': overall_status,
                'business_count': len(business_breakdown),
                'business_breakdown': business_breakdown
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
        
        business_summary = []
        for business in trader.get_active_businesses():
            business_payments = Payment.objects.filter(
                Q(business=business) | Q(covered_businesses__contains=[business.id]),
                status='completed'
            )
            total_paid = business_payments.aggregate(total=Sum('amount'))['total'] or 0
            
            business_summary.append({
                'id': business.id,
                'name': business.business_name,
                'total_paid': float(total_paid),
                'payment_count': business_payments.count(),
                'days_paid_this_month': business.current_month_days_paid,
                'days_excused_this_month': business.current_month_days_excused,
                'completion_rate': business.get_monthly_completion()
            })
        
        return Response({
            'success': True,
            'payments': serializer.data,
            'business_summary': business_summary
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
# PAYMENT CALLBACK VIEW - COMPLETE FIXED
# ============================================================================

@method_decorator(csrf_exempt, name='dispatch')
class PaymentCallbackView(APIView):
    """
    Payment callback from Levypesa - POST /api/v1/payment/callback/
    
    ✅ COMPLETE FIXED: Proper error handling for receipt generation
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
        
        # STEP 1: Find payment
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
        
        # STEP 2: Update payment status
        if status_from_levypesa and status_from_levypesa.upper() == 'SUCCESS':
            payment.complete()
            print(f"[CALLBACK] Payment status updated to: COMPLETED")
            print(f"[CALLBACK] Businesses updated: {payment.covered_businesses}")
        else:
            payment.status = 'failed'
            payment.save()
            print(f"[CALLBACK] Payment status updated to: FAILED")
            return Response({
                'success': False, 
                'error': 'Payment failed'
            }, status=400)
        
        # STEP 3: Generate receipt
        receipt_data = None
        receipt_id = None
        receipt = None
        
        try:
            receipt = ReceiptService.generate_receipt(payment.id)
            
            if receipt:
                receipt_id = receipt.id
                receipt_data = ReceiptService.get_receipt_data(receipt)
                
                # Add business breakdown
                receipt_data['business_breakdown'] = payment.get_business_breakdown()
                receipt_data['business_count'] = len(payment.covered_businesses) if payment.covered_businesses else 0
                receipt_data['payment_scope'] = payment.payment_scope
                receipt_data['payment_scope_display'] = payment.get_payment_scope_display()
                
                print(f"[CALLBACK] ✅ Receipt generated: {receipt.receipt_number}")
            else:
                print(f"[CALLBACK] ⚠️ Receipt generation returned None")
                receipt_data = {
                    'success': True,
                    'message': 'Payment completed',
                    'payment_id': payment.id,
                    'amount': float(payment.amount),
                    'business_breakdown': payment.get_business_breakdown(),
                    'business_count': len(payment.covered_businesses) if payment.covered_businesses else 0,
                    'warning': 'Receipt generation failed, please contact support'
                }
            
        except Exception as e:
            print(f"[CALLBACK] ❌ Receipt generation error: {e}")
            traceback.print_exc()
            
            # Even if receipt fails, return success to Levypesa
            receipt_data = {
                'success': True,
                'message': 'Payment completed, receipt generation pending',
                'payment_id': payment.id,
                'amount': float(payment.amount),
                'business_breakdown': payment.get_business_breakdown(),
                'business_count': len(payment.covered_businesses) if payment.covered_businesses else 0,
                'warning': 'Receipt generation failed, please contact support'
            }
        
        # STEP 4: Send notifications in background (only if receipt exists)
        if receipt_id and receipt:
            try:
                threading.Thread(
                    target=ReceiptService.send_notifications_by_receipt,
                    args=(receipt_id,),
                    daemon=True
                ).start()
                print(f"[CALLBACK] ✅ Notifications scheduled for receipt: {receipt.receipt_number}")
            except Exception as e:
                print(f"[CALLBACK] ❌ Notification scheduling error: {e}")
        else:
            print(f"[CALLBACK] ⚠️ No receipt to send notifications for")
        
        print(f"[CALLBACK] ========== END ==========")
        return Response(receipt_data, status=200)


# ============================================================================
# PAYMENT STATUS VIEW
# ============================================================================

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
                        response_data['business_breakdown'] = payment.get_business_breakdown()
                        response_data['business_count'] = len(payment.covered_businesses) if payment.covered_businesses else 0
                except Exception as e:
                    print(f"[PaymentStatus] Error fetching receipt: {e}")
            
            return Response(response_data, status=200)
            
        except Payment.DoesNotExist:
            return Response({'status': 'not_found'}, status=404)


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
        
        if receipt.payment:
            receipt_data['business_breakdown'] = receipt.payment.get_business_breakdown()
            receipt_data['business_count'] = len(receipt.payment.covered_businesses) if receipt.payment.covered_businesses else 0
            receipt_data['payment_scope'] = receipt.payment.payment_scope
            receipt_data['payment_scope_display'] = receipt.payment.get_payment_scope_display()
        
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
# AUTHORITY PAYMENT VIEWS
# ============================================================================

class AuthorityPaymentListView(APIView):
    """Get all payments (Authority) - GET /api/v1/authority/payments/"""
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
        
        payments = Payment.objects.select_related('trader__user', 'business').all().order_by('-payment_date')
        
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
                'payment_scope': payment.payment_scope,
                'business_name': payment.business.business_name if payment.business else None,
                'business_count': len(payment.covered_businesses) if payment.covered_businesses else 0,
                'business_breakdown': payment.get_business_breakdown()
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
    """Get payment details (Authority) - GET /api/v1/authority/payments/<payment_id>/"""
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
            payment = Payment.objects.select_related('trader', 'trader__user', 'business').get(id=payment_id)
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
                'payment_scope': payment.payment_scope,
                'payment_scope_display': payment.get_payment_scope_display(),
                'trader_name': trader_user.full_name or trader_user.get_full_name() or trader_user.username,
                'trader_id': payment.trader.trader_id_code,
                'trader_phone': trader_user.phone_number,
                'trader_email': trader_user.email,
                'business_breakdown': payment.get_business_breakdown(),
                'business_count': len(payment.covered_businesses) if payment.covered_businesses else 0,
                'business_name': payment.business.business_name if payment.business else None,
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
    """Verify payment by receipt number (Authority) - POST /api/v1/payment/verify/"""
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
                'business_breakdown': payment.get_business_breakdown(),
                'business_count': len(payment.covered_businesses) if payment.covered_businesses else 0
            }
        }, status=status.HTTP_200_OK)


# ============================================================================
# MERCHANT VIEWS
# ============================================================================

class MerchantBalanceView(APIView):
    """Get merchant balance - GET /api/v1/merchant/balance/"""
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
    """Get merchant transactions - GET /api/v1/merchant/transactions/"""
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
# TRADER NOTIFICATION VIEWS
# ============================================================================

class TraderNotificationListView(APIView):
    """Get trader's notifications - GET /api/v1/trader/notifications/"""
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
    """Get single notification details - GET /api/v1/trader/notifications/{id}/"""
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
    """Mark a single notification as read - PUT /api/v1/trader/notifications/{id}/read/"""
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
    """Mark all notifications as read - PUT /api/v1/trader/notifications/mark-all-read/"""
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
    """Get unread notification count - GET /api/v1/trader/notifications/unread/"""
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
    """Delete all read notifications - DELETE /api/v1/trader/notifications/delete-read/"""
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