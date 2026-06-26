# apps/trading/views.py - COMPLETE CORRECTED FILE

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

from apps.core.models import TraderProfile, AuthorityProfile, PaymentMode, InAppNotification
from apps.core.permissions import IsAuthority, HasPermission
from apps.core.services import NotificationService
from .models import Payment, Declaration, DigitalReceipt, TransactionLog, DeclarationHistory, PaymentSchedule, DailyPaymentRecord
from .serializers import (
    PaymentInitiateSerializer, PaymentConfirmSerializer, PaymentHistorySerializer,
    DeclarationSubmitSerializer, DeclarationHistorySerializer, DigitalReceiptSerializer,
    DeclarationDetailSerializer, PaymentScheduleSerializer, DailyPaymentRecordSerializer
)
from .services import LevypesaService, DeclarationService, ReceiptService, GoldenRuleService, EmailService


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
# PAYMENT VIEWS
# ============================================================================

class InitiatePaymentView(APIView):
    """Initiate payment - POST /api/v1/payment/initiate/"""
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can initiate payments'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = PaymentInitiateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        amount = serializer.validated_data['amount']
        phone_number = serializer.validated_data.get('phone_number', request.user.phone_number)
        reference = f"DMS-ORDER-{int(timezone.now().timestamp())}"
        
        # ========== NEW: Get current declaration for this trader ==========
        today = timezone.now().date()
        current_month = today.month
        current_year = today.year
        declaration = Declaration.objects.filter(
            trader=request.user.trader_profile,
            month=current_month,
            year=current_year
        ).first()
        # ==================================================================
        
        payment = Payment.objects.create(
            trader=request.user.trader_profile,
            amount=amount,
            reference=reference,
            status='pending',
            declaration=declaration  # <-- Link to declaration
        )
        
        # If daily mode, also store which day this payment is for
        if declaration and request.user.trader_profile.payment_mode == 'daily':
            payment.payment_for_date = today
            payment.save()
        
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
            payment.status = 'failed'
            payment.save()
            return Response({
                'success': False,
                'error': result.get('error', 'Payment initiation failed')
            }, status=status.HTTP_400_BAD_REQUEST)


class ConfirmPaymentView(APIView):
    """Confirm payment - POST /api/v1/payment/confirm/"""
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
            payment = Payment.objects.get(checkout_id=checkout_id)
        except Payment.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Payment not found for this checkout_id'
            }, status=status.HTTP_404_NOT_FOUND)
        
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


# apps/trading/views.py - Update PaymentStatusView

class PaymentStatusView(APIView):
    """Check payment status - GET /api/v1/payment/status/<checkout_id>/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request, checkout_id):
        try:
            payment = Payment.objects.get(checkout_id=checkout_id)
            
            # Prepare response data
            response_data = {
                'status': payment.status,
                'amount': float(payment.amount)
            }
            
            # If payment is completed, try to get the receipt number
            if payment.status == 'completed':
                try:
                    # Look for receipt associated with this payment
                    receipt = DigitalReceipt.objects.filter(payment=payment).first()
                    if receipt:
                        response_data['receipt_number'] = receipt.receipt_number
                        print(f"[PaymentStatus] Found receipt: {receipt.receipt_number} for checkout: {checkout_id}")
                    else:
                        # Receipt might still be generating, log for debugging
                        print(f"[PaymentStatus] Payment completed but receipt not found yet for checkout: {checkout_id}")
                except Exception as e:
                    print(f"[PaymentStatus] Error fetching receipt: {e}")
            
            print(f"[PaymentStatus] Returning status: {payment.status} for checkout: {checkout_id}")
            return Response(response_data, status=200)
            
        except Payment.DoesNotExist:
            return Response({'status': 'not_found'}, status=404)

class TodayPaymentStatusView(APIView):
    """Check if trader has paid today - GET /api/v1/payment/today-status/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can check payment status'
            }, status=status.HTTP_403_FORBIDDEN)
        
        trader = request.user.trader_profile
        today = timezone.now().date()
        today_start = timezone.make_aware(datetime.combine(today, datetime.min.time()))
        today_end = timezone.make_aware(datetime.combine(today, datetime.max.time()))
        
        has_paid = Payment.objects.filter(
            trader=trader,
            status='completed',
            payment_date__range=(today_start, today_end)
        ).exists()
        
        return Response({
            'success': True,
            'has_paid': has_paid,
        }, status=200)


# ============================================================================
# PAYMENT HISTORY VIEW
# ============================================================================

class PaymentHistoryView(APIView):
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
        
        # Get trader user
        trader_user = payment.trader.user
        
        return Response({
            'success': True,
            'payment': {
                'id': payment.id,
                'payment_date': payment.payment_date,
                'amount': float(payment.amount),
                'receipt_number': receipt.receipt_number if receipt else None,
                'status': payment.status,
                'checkout_id': payment.checkout_id,
                'transaction_id': payment.transaction_id,
                'reference': getattr(payment, 'reference', None),
                'payment_method': payment.payment_method,
                
                # Trader information - Flattened for frontend compatibility
                'trader_name': trader_user.full_name or trader_user.get_full_name() or trader_user.username,
                'trader_id': payment.trader.trader_id_code,
                'trader_phone': trader_user.phone_number,
                'trader_email': trader_user.email,
                'trader_category': payment.trader.category,
                'trader_business_type': payment.trader.business_type,
                
                # Nested trader object (for backward compatibility)
                'trader': {
                    'id': payment.trader.id,
                    'trader_id': payment.trader.trader_id_code,
                    'full_name': trader_user.full_name,
                    'phone_number': trader_user.phone_number,
                    'business_type': payment.trader.business_type,
                    'category': payment.trader.category,
                    'user': {
                        'full_name': trader_user.full_name,
                        'phone_number': trader_user.phone_number,
                        'email': trader_user.email,
                        'username': trader_user.username,
                    }
                },
                
                # Notification status - Set defaults based on receipt existence
                'receipt_sent': bool(receipt),
                'sms_sent': True if receipt else False,  # Update this based on actual SMS status
                'email_sent': True if receipt else False,  # Update this based on actual email status
            }
        }, status=status.HTTP_200_OK)


class VerifyPaymentView(APIView):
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
                'status': payment.status,
                'trader_name': payment.trader.user.full_name,
                'trader_id': payment.trader.trader_id_code,
            }
        }, status=status.HTTP_200_OK)


# ============================================================================
# DECLARATION VIEWS
# ============================================================================

class SubmitDeclarationView(APIView):
    permission_classes = [IsAuthenticated]
    
    def post(self, request):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can submit declarations'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = DeclarationSubmitSerializer(data=request.data)
        
        if not serializer.is_valid():
            return Response({
                'success': False,
                'errors': serializer.errors
            }, status=status.HTTP_400_BAD_REQUEST)
        
        month = serializer.validated_data['month']
        year = serializer.validated_data['year']
        declared_sales = serializer.validated_data['declared_sales']
        days_in_month = serializer.validated_data['days_in_month']
        
        trader = request.user.trader_profile
        
        existing_declaration = Declaration.objects.filter(
            trader=trader,
            month=month,
            year=year
        ).first()
        
        if existing_declaration:
            return Response({
                'success': False,
                'error': f'Declaration for {month}/{year} already exists',
                'declaration_id': existing_declaration.id,
                'calculated_levy': existing_declaration.calculated_levy
            }, status=status.HTTP_400_BAD_REQUEST)
        
        declaration, levy_result = DeclarationService.submit_declaration(
            trader_id=trader.id,
            month=month,
            year=year,
            declared_sales=declared_sales,
            days_in_month=days_in_month
        )
        
        # ========== CREATE DAILY PAYMENT RECORDS FOR DAILY MODE ==========
        if trader.payment_mode == 'daily':
            from decimal import Decimal
            daily_levy = Decimal(str(levy_result['final_levy'])) / Decimal(str(days_in_month))
            
            print(f"[SubmitDeclaration] Creating {days_in_month} daily records")
            print(f"[SubmitDeclaration] Daily levy: {daily_levy}")
            
            records_created = 0
            for day_num in range(1, days_in_month + 1):
                payment_date = datetime(year, month, day_num).date()
                obj, created = DailyPaymentRecord.objects.update_or_create(
                    declaration=declaration,
                    payment_date=payment_date,  # ← Only use payment_date, NOT day
                    defaults={
                        'amount': daily_levy,
                        'status': 'pending'
                    }
                )
                if created:
                    records_created += 1
            
            print(f"[SubmitDeclaration] Created {records_created} new records")
            
            # Update declaration with daily levy and initial values
            declaration.daily_levy = daily_levy
            declaration.days_paid = 0
            declaration.total_paid_amount = Decimal('0')
            declaration.save()
        # ==================================================================
        
        return Response({
            'success': True,
            'declaration_id': declaration.id,
            'calculated_levy': float(levy_result['final_levy']),
            'daily_levy': float(levy_result['final_levy'] / days_in_month) if days_in_month > 0 else 0,
            'days_in_month': days_in_month
        }, status=status.HTTP_201_CREATED)

class DeclarationHistoryView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can view their declaration history'
            }, status=status.HTTP_403_FORBIDDEN)
        
        declarations = DeclarationService.get_declaration_history(request.user.trader_profile.id)
        
        return Response({
            'success': True,
            'declarations': declarations
        }, status=status.HTTP_200_OK)


class CurrentDeclarationView(APIView):
    """Get current month declaration status - GET /api/v1/declaration/current/"""
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if request.user.user_type != 'trader':
            return Response({
                'success': False,
                'error': 'Only traders can view their current declaration'
            }, status=status.HTTP_403_FORBIDDEN)
        
        trader = request.user.trader_profile
        today = timezone.now().date()
        current_month = today.month
        current_year = today.year
        
        try:
            declaration = Declaration.objects.get(
                trader=trader,
                month=current_month,
                year=current_year
            )
            
            # Calculate daily levy
            days_in_month = declaration.days_in_month
            daily_levy = declaration.calculated_levy / days_in_month if days_in_month > 0 else 0
            
            # Get days paid so far
            days_paid = DailyPaymentRecord.objects.filter(
                declaration=declaration,
                status='paid'
            ).count()
            
            # Determine status based on days paid
            if days_paid == 0:
                payment_status = 'pending'
                status_display = 'Pending'
            elif days_paid >= days_in_month:
                payment_status = 'completed'
                status_display = 'Completed'
            else:
                payment_status = 'partial'
                status_display = 'Partial Payment'
            
            completion_percentage = (days_paid / days_in_month * 100) if days_in_month > 0 else 0
            
            return Response({
                'success': True,
                'has_declared': True,
                'declared_sales': float(declaration.declared_sales),
                'calculated_levy': float(declaration.calculated_levy),
                'daily_levy': float(daily_levy),
                'payment_status': payment_status,
                'status_display': status_display,
                'declared_date': declaration.declared_date,
                'days_paid': days_paid,
                'days_in_month': days_in_month,
                'completion_percentage': round(completion_percentage, 2)
            }, status=status.HTTP_200_OK)
            
        except Declaration.DoesNotExist:
            # Calculate deadline (25th to end of month)
            if current_month == 12:
                last_day = 31
                next_month_first = datetime(current_year + 1, 1, 1)
            else:
                last_day = 30
                next_month_first = datetime(current_year, current_month + 1, 1)
            
            deadline_date = next_month_first - timedelta(days=1)
            days_remaining = max(0, (deadline_date.date() - today).days)
            
            return Response({
                'success': True,
                'has_declared': False,
                'declaration_deadline': f"{current_month}/25-{last_day}",
                'days_remaining': days_remaining
            }, status=status.HTTP_200_OK)


class DeclarationDetailView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request, declaration_id):
        try:
            declaration = Declaration.objects.get(id=declaration_id)
            
            if request.user.user_type == 'trader':
                if declaration.trader.id != request.user.trader_profile.id:
                    return Response({
                        'success': False,
                        'error': 'Access denied'
                    }, status=status.HTTP_403_FORBIDDEN)
        except Declaration.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Declaration not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        serializer = DeclarationDetailSerializer(declaration)
        
        return Response({
            'success': True,
            'declaration': serializer.data
        }, status=status.HTTP_200_OK)


# ============================================================================
# RECEIPT VIEWS
# ============================================================================

# apps/trading/views.py - CORRECTED ReceiptView (No Admin)

class ReceiptView(APIView):
    """
    Get receipt details - GET /api/v1/receipt/<receipt_number>/
    Returns receipt data and HTML template
    
    Accessible by:
    - Trader: Can view their own receipts
    - Authority: Can view receipts for traders in their zone (requires P011 or P006)
    """
    permission_classes = [IsAuthenticated]
    
    def get(self, request, receipt_number):
        # Try to get receipt
        try:
            receipt = DigitalReceipt.objects.select_related(
                'trader', 'trader__user', 'payment'
            ).get(receipt_number=receipt_number)
        except DigitalReceipt.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Receipt not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # ========================================
        # CASE 1: Trader User
        # ========================================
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
        
        # ========================================
        # CASE 2: Authority User
        # ========================================
        elif request.user.user_type == 'authority':
            try:
                staff = request.user.authority_profile
            except AuthorityProfile.DoesNotExist:
                return Response({
                    'success': False,
                    'error': 'Staff profile not found'
                }, status=status.HTTP_404_NOT_FOUND)
            
            # Check permission P011 (Manage Traders) or P006 (View Basic Data)
            if not staff.has_permission('P011') and not staff.has_permission('P006'):
                return Response({
                    'success': False,
                    'error': 'Permission denied. P011 or P006 required.'
                }, status=status.HTTP_403_FORBIDDEN)
            
            # Check zone access (unless user has P018 - View All Data)
            if not staff.has_permission('P018') and receipt.trader.assigned_zone != staff.assigned_zone:
                return Response({
                    'success': False,
                    'error': 'Access denied. Trader not in your zone.'
                }, status=status.HTTP_403_FORBIDDEN)
        
        # ========================================
        # CASE 3: Other User Types (Not allowed)
        # ========================================
        else:
            return Response({
                'success': False,
                'error': 'Access denied. Only traders and authority staff can view receipts.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        # Return receipt data
        receipt_data = ReceiptService.get_receipt_data(receipt)
        
        return Response(receipt_data, status=status.HTTP_200_OK)


# apps/trading/views.py - CORRECTED ReceiptPDFView

class ReceiptPDFView(APIView):
    """
    Download receipt PDF - GET /api/v1/receipt/<receipt_number>/pdf/
    
    Accessible by:
    - Trader: Can download their own receipts
    - Authority: Can download receipts (requires P011 or P006)
    """
    permission_classes = [IsAuthenticated]
    
    # ✅ Specify that this view can return PDF
    renderer_classes = [PDFRenderer]  # Import this from apps.core.renderers
    
    def get(self, request, receipt_number):
        print(f"[PDF] User: {request.user.username} (type: {request.user.user_type})")
        print(f"[PDF] Receipt: {receipt_number}")
        print(f"[PDF] Accept header: {request.headers.get('Accept', 'None')}")
        
        # Try to get receipt
        try:
            receipt = DigitalReceipt.objects.select_related(
                'trader', 'trader__user', 'payment'
            ).get(receipt_number=receipt_number)
            print(f"[PDF] Receipt found - Trader: {receipt.trader.user.full_name}")
        except DigitalReceipt.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Receipt not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        # ========================================
        # TRADER USER
        # ========================================
        if request.user.user_type == 'trader':
            try:
                trader = request.user.trader_profile
                if receipt.trader.id != trader.id:
                    return Response({
                        'success': False,
                        'error': 'Access denied. This receipt does not belong to you.'
                    }, status=status.HTTP_403_FORBIDDEN)
                print(f"[PDF] Trader access granted - own receipt")
            except TraderProfile.DoesNotExist:
                return Response({
                    'success': False,
                    'error': 'Trader profile not found'
                }, status=status.HTTP_404_NOT_FOUND)
        
        # ========================================
        # AUTHORITY USER
        # ========================================
        elif request.user.user_type == 'authority':
            try:
                staff = request.user.authority_profile
                print(f"[PDF] Staff: {staff.full_name}")
                print(f"[PDF] Staff zone: {staff.assigned_zone}")
                print(f"[PDF] Trader zone: {receipt.trader.assigned_zone}")
                print(f"[PDF] Permissions: {staff.permissions}")
            except AuthorityProfile.DoesNotExist:
                return Response({
                    'success': False,
                    'error': 'Staff profile not found'
                }, status=status.HTTP_404_NOT_FOUND)
            
            # Check permission P011 or P006
            if not staff.has_permission('P011') and not staff.has_permission('P006'):
                print(f"[PDF] Permission denied - No P011 or P006")
                return Response({
                    'success': False,
                    'error': 'Permission denied. P011 or P006 required.'
                }, status=status.HTTP_403_FORBIDDEN)
            
            # Check zone access
            if not staff.has_permission('P018') and receipt.trader.assigned_zone != staff.assigned_zone:
                print(f"[PDF] Zone mismatch")
                return Response({
                    'success': False,
                    'error': 'Access denied. Trader not in your zone.'
                }, status=status.HTTP_403_FORBIDDEN)
            
            print(f"[PDF] Authority access granted")
        
        # ========================================
        # OTHER USERS
        # ========================================
        else:
            return Response({
                'success': False,
                'error': 'Access denied'
            }, status=status.HTTP_403_FORBIDDEN)
        
        # Generate PDF
        try:
            pdf_content = ReceiptService.generate_pdf(receipt)
            print(f"[PDF] PDF generated, size: {len(pdf_content) if pdf_content else 0} bytes")
        except Exception as e:
            print(f"[PDF] PDF generation error: {e}")
            import traceback
            traceback.print_exc()
            return Response({
                'success': False,
                'error': 'Failed to generate PDF'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        if not pdf_content:
            print(f"[PDF] PDF content is empty")
            return Response({
                'success': False,
                'error': 'Failed to generate PDF content'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        # ✅ Return PDF using DRF Response with PDFRenderer
        # Set Content-Disposition header for download
        response = Response(pdf_content, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="receipt_{receipt.receipt_number}.pdf"'
        response['Content-Length'] = len(pdf_content)
        
        print(f"[PDF] PDF download successful")
        return response
# ============================================================================
# MERCHANT VIEWS
# ============================================================================

class MerchantBalanceView(APIView):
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
# PAYMENT CALLBACK VIEW - FAST RESPONSE WITH DAILY PAYMENT TRACKING
# ============================================================================

@method_decorator(csrf_exempt, name='dispatch')
class PaymentCallbackView(APIView):
    """
    Payment callback from Levypesa - POST /api/v1/payment/callback/
    
    FAST RESPONSE FLOW:
    1. Update payment status
    2. Mark daily payment as paid (if daily mode)
    3. Update declaration status
    4. Generate receipt
    5. Return receipt to frontend IMMEDIATELY
    6. Background thread sends notifications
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
            print(f"[CALLBACK] Trader payment mode: {payment.trader.payment_mode}")
        except Payment.DoesNotExist:
            print(f"[CALLBACK] Payment not found for reference: {merchant_reference}")
            return Response({
                'success': False, 
                'error': 'Payment not found'
            }, status=404)
        
        # ============================================================
        # STEP 1: Update payment status
        # ============================================================
        if status_from_levypesa and status_from_levypesa.upper() == 'SUCCESS':
            payment.status = 'completed'
            payment.payment_date = timezone.now()
            payment.transaction_id = transaction_reference
            payment.save()
            print(f"[CALLBACK] Payment status updated to: COMPLETED")
        else:
            payment.status = 'failed'
            payment.save()
            print(f"[CALLBACK] Payment status updated to: FAILED")
            return Response({
                'success': False, 
                'error': 'Payment failed'
            }, status=400)
        
        # ============================================================
        # STEP 2: Mark daily payment as paid (for daily mode)
        # ============================================================
        declaration = None
        try:
            # Get current month declaration for this trader
            today = timezone.now().date()
            current_day = today.day
            
            declaration = Declaration.objects.filter(
                trader=payment.trader,
                month=today.month,
                year=today.year
            ).first()
            
            if declaration:
                print(f"[CALLBACK] Declaration found: {declaration.id}")
                print(f"[CALLBACK] Declaration days_in_month: {declaration.days_in_month}")
                print(f"[CALLBACK] Current days_paid before: {declaration.days_paid}")
                print(f"[CALLBACK] Current total_paid_amount before: {declaration.total_paid_amount}")
                print(f"[CALLBACK] Current payment_status before: {declaration.payment_status}")
                
                # Ensure days_in_month has a value
                if not declaration.days_in_month or declaration.days_in_month == 0:
                    declaration.days_in_month = 30
                    declaration.save()
                    print(f"[CALLBACK] Fixed days_in_month to 30")
                
                if payment.trader.payment_mode == 'daily':
                    # Find the daily record for today
                    daily_record = DailyPaymentRecord.objects.filter(
                        declaration=declaration,
                        payment_date=today
                    ).first()
                    
                    if daily_record:
                        print(f"[CALLBACK] Daily record found - status: {daily_record.status}")
                        
                        if daily_record.status != 'paid':
                            daily_record.status = 'paid'
                            daily_record.paid_at = timezone.now()
                            daily_record.payment = payment
                            daily_record.save()
                            print(f"[CALLBACK] Day {current_day} marked as PAID")
                            
                            # Update declaration days_paid count
                            new_days_paid = DailyPaymentRecord.objects.filter(
                                declaration=declaration,
                                status='paid'
                            ).count()
                            declaration.days_paid = new_days_paid
                            print(f"[CALLBACK] New days_paid count: {new_days_paid}")
                            
                            # Update declaration total paid amount
                            declaration.total_paid_amount += Decimal(str(payment.amount))
                            print(f"[CALLBACK] New total_paid_amount: {declaration.total_paid_amount}")
                            
                            # Update declaration status based on days paid
                            if declaration.days_paid >= declaration.days_in_month:
                                declaration.payment_status = 'completed'
                                print(f"[CALLBACK] Declaration status: COMPLETED (all {declaration.days_paid} days paid)")
                            elif declaration.days_paid > 0:
                                declaration.payment_status = 'partial'
                                print(f"[CALLBACK] Declaration status: PARTIAL ({declaration.days_paid}/{declaration.days_in_month} days paid)")
                            else:
                                declaration.payment_status = 'pending'
                            
                            # Save the declaration
                            declaration.save()
                            print(f"[CALLBACK] Declaration saved successfully!")
                            print(f"[CALLBACK] FINAL - days_paid: {declaration.days_paid}")
                            print(f"[CALLBACK] FINAL - payment_status: {declaration.payment_status}")
                            print(f"[CALLBACK] FINAL - completion_percentage: {declaration.get_completion_percentage()}%")
                            print(f"[CALLBACK] FINAL - amount_remaining: {declaration.get_amount_remaining()}")
                        else:
                            print(f"[CALLBACK] Day {current_day} was already paid")
                    else:
                        print(f"[CALLBACK] No daily record found for {today}")
                        # Create daily record if missing
                        daily_levy = declaration.calculate_daily_levy()
                        daily_record = DailyPaymentRecord.objects.create(
                            declaration=declaration,
                            payment_date=today,
                            amount=daily_levy,
                            status='paid',
                            payment=payment,
                            paid_at=timezone.now()
                        )
                        print(f"[CALLBACK] Created missing daily record for {today}")
                        
                        # Update days_paid
                        declaration.days_paid = DailyPaymentRecord.objects.filter(
                            declaration=declaration,
                            status='paid'
                        ).count()
                        declaration.total_paid_amount += Decimal(str(payment.amount))
                        
                        if declaration.days_paid >= declaration.days_in_month:
                            declaration.payment_status = 'completed'
                        elif declaration.days_paid > 0:
                            declaration.payment_status = 'partial'
                        declaration.save()
                else:
                    # Monthly mode - just update total paid
                    declaration.total_paid_amount += Decimal(str(payment.amount))
                    if declaration.total_paid_amount >= declaration.calculated_levy:
                        declaration.payment_status = 'completed'
                        print(f"[CALLBACK] Declaration status: COMPLETED (monthly)")
                    else:
                        declaration.payment_status = 'partial'
                        print(f"[CALLBACK] Declaration status: PARTIAL (monthly)")
                    declaration.save()
                    
            else:
                print(f"[CALLBACK] No declaration found for {today.month}/{today.year}")
                print(f"[CALLBACK] Trader: {payment.trader.trader_id_code}")
                    
        except Exception as e:
            print(f"[CALLBACK] Error updating declaration: {e}")
            traceback.print_exc()
        
        # ============================================================
        # STEP 3: Generate receipt
        # ============================================================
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
        
        # ============================================================
        # STEP 4: Return response immediately
        # ============================================================
        response = Response(receipt_data, status=200)
        
        # ============================================================
        # STEP 5: Send notifications in background
        # ============================================================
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
# AUTHORITY DECLARATION VIEWS
# ============================================================================

class AuthorityDeclarationListView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        if request.user.user_type != 'authority':
            return Response({
                'success': False,
                'error': 'Access denied. Authority staff only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        staff = request.user.authority_profile
        if not staff.has_any_permission(['P004', 'P018']):
            return Response({
                'success': False,
                'error': 'Permission denied. P004 or P018 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        declarations = Declaration.objects.all().select_related('trader', 'trader__user')
        
        if not staff.has_permission('P018') and staff.assigned_zone:
            declarations = declarations.filter(trader__assigned_zone=staff.assigned_zone)
        
        # Apply filters
        month = request.query_params.get('month')
        if month:
            declarations = declarations.filter(month=month)
        
        year = request.query_params.get('year')
        if year:
            declarations = declarations.filter(year=year)
        
        status_filter = request.query_params.get('status')
        if status_filter:
            declarations = declarations.filter(payment_status=status_filter)
        
        category = request.query_params.get('category')
        if category:
            declarations = declarations.filter(trader__category=category)
        
        search = request.query_params.get('search')
        if search:
            declarations = declarations.filter(
                Q(trader__trader_id_code__icontains=search) |
                Q(trader__user__full_name__icontains=search)
            )
        
        # Prepare data
        declaration_data = []
        for decl in declarations.order_by('-year', '-month'):
            days_in_month = decl.days_in_month
            daily_levy = decl.calculated_levy / days_in_month if days_in_month > 0 else 0
            
            # Get days paid count
            days_paid = DailyPaymentRecord.objects.filter(
                declaration=decl,
                status='paid'
            ).count()
            
            # Determine status based on days paid for daily mode
            if decl.trader.payment_mode == 'daily':
                if days_paid == 0:
                    payment_status = 'pending'
                    status_display = 'Pending'
                    status_color = 'warning'
                elif days_paid >= days_in_month:
                    payment_status = 'completed'
                    status_display = 'Paid'
                    status_color = 'success'
                else:
                    payment_status = 'partial'
                    status_display = f'Partial ({days_paid}/{days_in_month})'
                    status_color = 'info'
                completion_percentage = (days_paid / days_in_month * 100) if days_in_month > 0 else 0
            else:
                # Monthly mode
                payment_status = decl.payment_status
                if payment_status == 'completed':
                    status_display = 'Paid'
                    status_color = 'success'
                elif payment_status == 'pending':
                    status_display = 'Pending'
                    status_color = 'warning'
                else:
                    status_display = decl.payment_status.capitalize()
                    status_color = 'default'
                completion_percentage = 100 if payment_status == 'completed' else 0
            
            # Format levy display
            if decl.trader.payment_mode == 'daily':
                display_levy = f"{daily_levy:,.0f} TZS every day"
            else:
                display_levy = f"{decl.calculated_levy:,.0f} TZS"
            
            declaration_data.append({
                'id': decl.id,
                'trader_id': decl.trader.trader_id_code,
                'trader_name': decl.trader.user.full_name,
                'trader_category': decl.trader.category,
                'trader_payment_mode': decl.trader.payment_mode,
                'month': decl.month,
                'year': decl.year,
                'month_name': decl.get_month_display(),
                'declared_sales': float(decl.declared_sales),
                'calculated_levy': float(decl.calculated_levy),
                'display_levy': display_levy,
                'payment_status': payment_status,
                'status_display': status_display,
                'status_color': status_color,
                'completion_percentage': round(completion_percentage, 2),
                'days_paid': days_paid,
                'days_in_month': days_in_month,
                'declared_date': decl.declared_date,
                'is_overridden': decl.is_overridden
            })
        
        # Calculate statistics
        total_count = len(declaration_data)
        pending_count = len([d for d in declaration_data if d['payment_status'] == 'pending'])
        partial_count = len([d for d in declaration_data if d['payment_status'] == 'partial'])
        completed_count = len([d for d in declaration_data if d['payment_status'] == 'completed'])
        compliance_rate = (completed_count / total_count * 100) if total_count > 0 else 0
        
        return Response({
            'success': True,
            'count': total_count,
            'declarations': declaration_data,
            'statistics': {
                'total_declarations': total_count,
                'pending_count': pending_count,
                'partial_count': partial_count,
                'completed_count': completed_count,
                'compliance_rate': round(compliance_rate, 2)
            }
        }, status=status.HTTP_200_OK)
    

class AuthorityDeclarationDetailView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request, declaration_id):
        if request.user.user_type != 'authority':
            return Response({
                'success': False,
                'error': 'Access denied. Authority staff only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        staff = request.user.authority_profile
        if not staff.has_any_permission(['P004', 'P018']):
            return Response({
                'success': False,
                'error': 'Permission denied. P004 or P018 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            declaration = Declaration.objects.get(id=declaration_id)
        except Declaration.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Declaration not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if not staff.has_permission('P018') and declaration.trader.assigned_zone != staff.assigned_zone:
            return Response({
                'success': False,
                'error': 'Access denied for this zone'
            }, status=status.HTTP_403_FORBIDDEN)
        
        serializer = DeclarationDetailSerializer(declaration)
        
        return Response({
            'success': True,
            'declaration': serializer.data
        }, status=status.HTTP_200_OK)


class OverrideDeclarationView(APIView):
    permission_classes = [IsAuthenticated]
    
    def post(self, request, declaration_id):
        if request.user.user_type != 'authority':
            return Response({
                'success': False,
                'error': 'Access denied. Authority staff only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        staff = request.user.authority_profile
        if not staff.has_permission('P009'):
            return Response({
                'success': False,
                'error': 'Permission denied. P009 required for overrides.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            declaration = Declaration.objects.get(id=declaration_id)
        except Declaration.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Declaration not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        override_type = request.data.get('override_type')
        override_reason = request.data.get('override_reason')
        
        if not override_reason:
            return Response({
                'success': False,
                'error': 'Override reason is required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        if override_type == 'waive':
            declaration.payment_status = 'paid'
            declaration.is_overridden = True
            declaration.override_reason = override_reason
            declaration.override_by = staff
            declaration.save()
            message = f"Levy waived by {staff.full_name}. Reason: {override_reason}"
        else:
            declaration.payment_status = 'exempted'
            declaration.is_overridden = True
            declaration.override_reason = override_reason
            declaration.override_by = staff
            declaration.save()
            message = f"Levy exempted by {staff.full_name}. Reason: {override_reason}"
        
        return Response({
            'success': True,
            'message': message,
            'declaration': DeclarationDetailSerializer(declaration).data
        }, status=status.HTTP_200_OK)


class DeclarationHistoryLogView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request, declaration_id):
        if request.user.user_type != 'authority':
            return Response({
                'success': False,
                'error': 'Access denied. Authority staff only.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        staff = request.user.authority_profile
        if not staff.has_any_permission(['P010', 'P018']):
            return Response({
                'success': False,
                'error': 'Permission denied. P010 or P018 required.'
            }, status=status.HTTP_403_FORBIDDEN)
        
        try:
            declaration = Declaration.objects.get(id=declaration_id)
        except Declaration.DoesNotExist:
            return Response({
                'success': False,
                'error': 'Declaration not found'
            }, status=status.HTTP_404_NOT_FOUND)
        
        history = DeclarationHistory.objects.filter(declaration=declaration).order_by('-changed_at')
        
        history_data = []
        for h in history:
            history_data.append({
                'id': h.id,
                'field_name': h.field_name,
                'old_value': h.old_value,
                'new_value': h.new_value,
                'change_reason': h.change_reason,
                'changed_by': h.changed_by.full_name if h.changed_by else 'System',
                'changed_at': h.changed_at
            })
        
        return Response({
            'success': True,
            'history': history_data
        }, status=status.HTTP_200_OK)