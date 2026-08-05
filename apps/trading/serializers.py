# apps/trading/serializers.py - COMPLETE CLEAN VERSION
# PURE FIXED LEVY SYSTEM - NO DECLARATION

from rest_framework import serializers
from .models import (
    Payment, DigitalReceipt, TransactionLog, Excuse
)
from apps.core.models import TraderProfile


# ============================================
# PAYMENT SERIALIZERS
# ============================================

class PaymentInitiateSerializer(serializers.Serializer):
    """Serializer for initiating payment"""
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    phone_number = serializers.CharField(max_length=20, required=False)
    
    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Amount must be greater than 0")
        return value


class PaymentConfirmSerializer(serializers.Serializer):
    """Serializer for confirming payment"""
    checkout_id = serializers.CharField()
    pin = serializers.CharField(max_length=4, required=True)
    
    def validate_pin(self, value):
        if len(value) != 4:
            raise serializers.ValidationError("PIN must be 4 digits")
        if not value.isdigit():
            raise serializers.ValidationError("PIN must contain only digits")
        return value


class PaymentHistorySerializer(serializers.ModelSerializer):
    """Serializer for payment history"""
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    formatted_amount = serializers.SerializerMethodField()
    formatted_payment_for_date = serializers.SerializerMethodField()
    status_display = serializers.SerializerMethodField()
    
    class Meta:
        model = Payment
        fields = [
            'id', 'reference', 'checkout_id', 'transaction_id', 'amount', 'formatted_amount',
            'status', 'status_display', 'payment_method', 'payment_date', 
            'payment_for_date', 'formatted_payment_for_date', 'receipt_number',
            'trader_name', 'trader_id'
        ]
    
    def get_formatted_amount(self, obj):
        return f"{obj.amount:,.0f} TZS"
    
    def get_formatted_payment_for_date(self, obj):
        if obj.payment_for_date:
            return obj.payment_for_date.strftime("%d %B %Y")
        return None
    
    def get_status_display(self, obj):
        status_map = {
            'pending': 'Inasubiri',
            'completed': 'Imekamilika',
            'failed': 'Imeshindwa',
            'refunded': 'Imerejeshwa'
        }
        return status_map.get(obj.status, obj.status)


class PaymentDetailSerializer(serializers.ModelSerializer):
    """Detailed payment serializer for authority view"""
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    trader_phone = serializers.CharField(source='trader.user.phone_number', read_only=True)
    trader_email = serializers.EmailField(source='trader.user.email', read_only=True)
    trader_category = serializers.CharField(source='trader.category', read_only=True)
    formatted_amount = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    formatted_payment_for_date = serializers.SerializerMethodField()
    
    class Meta:
        model = Payment
        fields = [
            'id', 'reference', 'checkout_id', 'transaction_id', 'amount', 'formatted_amount',
            'status', 'status_display', 'payment_method', 'payment_date',
            'payment_for_date', 'formatted_payment_for_date', 'receipt_number',
            'trader_name', 'trader_id', 'trader_phone', 'trader_email', 'trader_category',
            'metadata'
        ]
    
    def get_formatted_amount(self, obj):
        return f"{obj.amount:,.0f} TZS"
    
    def get_formatted_payment_for_date(self, obj):
        if obj.payment_for_date:
            return obj.payment_for_date.strftime("%d %B %Y")
        return None


class PaymentStatusSerializer(serializers.Serializer):
    """Serializer for payment status response"""
    status = serializers.CharField()
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    receipt_number = serializers.CharField(required=False, allow_null=True)
    transaction_id = serializers.CharField(required=False, allow_null=True)
    payment_for_date = serializers.DateField(required=False, allow_null=True)


# ============================================
# EXCUSE SERIALIZERS (NEW)
# ============================================

class ExcuseSerializer(serializers.ModelSerializer):
    """Serializer for excuse requests"""
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    excuse_type_display = serializers.CharField(source='get_excuse_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    reviewed_by_name = serializers.CharField(source='reviewed_by.full_name', read_only=True, allow_null=True)
    formatted_excuse_date = serializers.SerializerMethodField()
    formatted_requested_at = serializers.SerializerMethodField()
    formatted_reviewed_at = serializers.SerializerMethodField()
    evidence_url = serializers.SerializerMethodField()
    is_active = serializers.SerializerMethodField()
    
    class Meta:
        model = Excuse
        fields = [
            'id', 'trader', 'trader_name', 'trader_id',
            'excuse_date', 'formatted_excuse_date',
            'excuse_type', 'excuse_type_display',
            'reason', 'evidence', 'evidence_url',
            'status', 'status_display',
            'auto_approved', 'auto_approval_reason', 'auto_approval_confidence',
            'requested_at', 'formatted_requested_at',
            'reviewed_at', 'formatted_reviewed_at',
            'reviewed_by', 'reviewed_by_name',
            'rejection_reason',
            'appeal', 'is_active',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'requested_at']
    
    def get_formatted_excuse_date(self, obj):
        return obj.excuse_date.strftime("%d %B %Y")
    
    def get_formatted_requested_at(self, obj):
        return obj.requested_at.strftime("%d %B %Y, %H:%M")
    
    def get_formatted_reviewed_at(self, obj):
        if obj.reviewed_at:
            return obj.reviewed_at.strftime("%d %B %Y, %H:%M")
        return None
    
    def get_evidence_url(self, obj):
        if obj.evidence:
            return obj.evidence.url
        return None
    
    def get_is_active(self, obj):
        return obj.status in ['approved', 'auto_approved']


class ExcuseCreateSerializer(serializers.Serializer):
    """Serializer for creating excuse request"""
    trader_id = serializers.IntegerField()
    excuse_date = serializers.DateField()
    excuse_type = serializers.ChoiceField(choices=Excuse.EXCUSE_TYPES)
    reason = serializers.CharField(max_length=500)
    evidence = serializers.FileField(required=False, allow_null=True)
    
    def validate_excuse_date(self, value):
        from django.utils import timezone
        if value > timezone.now().date():
            raise serializers.ValidationError("Cannot request excuse for a future date")
        return value
    
    def validate_trader_id(self, value):
        try:
            TraderProfile.objects.get(id=value)
        except TraderProfile.DoesNotExist:
            raise serializers.ValidationError("Trader not found")
        return value
    
    def validate(self, data):
        trader_id = data.get('trader_id')
        excuse_date = data.get('excuse_date')
        
        if trader_id and excuse_date:
            # Check if trader already has an approved excuse for this date
            existing = Excuse.objects.filter(
                trader_id=trader_id,
                excuse_date=excuse_date,
                status__in=['approved', 'auto_approved']
            ).first()
            
            if existing:
                raise serializers.ValidationError(
                    f"Trader already has an approved excuse for {excuse_date}"
                )
            
            # Check if trader already paid for this date
            from .models import Payment
            has_paid = Payment.objects.filter(
                trader_id=trader_id,
                payment_for_date=excuse_date,
                status='completed'
            ).exists()
            
            if has_paid:
                raise serializers.ValidationError(
                    f"Trader already paid for {excuse_date}. Cannot request excuse."
                )
        
        return data


class ExcuseApproveSerializer(serializers.Serializer):
    """Serializer for approving/rejecting excuse"""
    status = serializers.ChoiceField(choices=['approved', 'rejected'])
    notes = serializers.CharField(max_length=500, required=False, allow_blank=True)
    
    def validate_notes(self, value):
        if value and len(value.strip()) < 3:
            raise serializers.ValidationError("Notes must be at least 3 characters if provided")
        return value


class ExcuseListSerializer(serializers.ModelSerializer):
    """Serializer for listing excuses (summary view)"""
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    excuse_type_display = serializers.CharField(source='get_excuse_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    formatted_excuse_date = serializers.SerializerMethodField()
    is_active = serializers.SerializerMethodField()
    
    class Meta:
        model = Excuse
        fields = [
            'id', 'trader_name', 'trader_id',
            'excuse_date', 'formatted_excuse_date',
            'excuse_type_display', 'status', 'status_display',
            'auto_approved', 'is_active',
            'requested_at', 'reviewed_at'
        ]
    
    def get_formatted_excuse_date(self, obj):
        return obj.excuse_date.strftime("%d %B %Y")
    
    def get_is_active(self, obj):
        return obj.status in ['approved', 'auto_approved']


# ============================================
# DIGITAL RECEIPT SERIALIZERS
# ============================================

class DigitalReceiptSerializer(serializers.ModelSerializer):
    """Serializer for digital receipt"""
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    formatted_amount = serializers.SerializerMethodField()
    formatted_date = serializers.SerializerMethodField()
    formatted_payment_date = serializers.SerializerMethodField()
    payment_type_display = serializers.CharField(source='get_payment_type_display', read_only=True)
    payment_method_display = serializers.CharField(source='get_payment_method_display', read_only=True)
    
    class Meta:
        model = DigitalReceipt
        fields = [
            'receipt_number', 'trader_name', 'trader_id', 'amount', 'formatted_amount',
            'payment_method', 'payment_method_display', 'payment_type', 'payment_type_display',
            'transaction_id', 'checkout_id', 'qr_code', 'pdf_file',
            'generated_at', 'formatted_date', 'emailed', 'sms_sent',
            'payment_date', 'formatted_payment_date', 'day_number'
        ]
    
    def get_formatted_amount(self, obj):
        return f"{obj.amount:,.0f} TZS"
    
    def get_formatted_date(self, obj):
        return obj.generated_at.strftime("%d %B %Y, %H:%M")
    
    def get_formatted_payment_date(self, obj):
        if obj.payment_date:
            return obj.payment_date.strftime("%d %B %Y")
        return None


class ReceiptDataSerializer(serializers.Serializer):
    """Serializer for receipt data response"""
    success = serializers.BooleanField()
    receipt = serializers.DictField()


# ============================================
# TRANSACTION LOG SERIALIZER
# ============================================

class TransactionLogSerializer(serializers.ModelSerializer):
    """Serializer for transaction logs"""
    transaction_type_display = serializers.CharField(source='get_transaction_type_display', read_only=True)
    formatted_created_at = serializers.SerializerMethodField()
    
    class Meta:
        model = TransactionLog
        fields = [
            'id', 'transaction_id', 'transaction_type', 'transaction_type_display',
            'request_data', 'response_data', 'status', 'error_message',
            'created_at', 'formatted_created_at'
        ]
    
    def get_formatted_created_at(self, obj):
        return obj.created_at.strftime("%d %B %Y, %H:%M:%S")


# ============================================
# MONTHLY STATUS SERIALIZER (NEW)
# ============================================

class MonthlyPaymentStatusSerializer(serializers.Serializer):
    """Serializer for monthly payment status"""
    days_paid = serializers.IntegerField()
    days_excused = serializers.IntegerField()
    days_in_month = serializers.IntegerField()
    days_remaining = serializers.IntegerField()
    completion_percentage = serializers.FloatField()
    total_amount_paid = serializers.FloatField()
    expected_amount = serializers.FloatField()
    status = serializers.CharField()


# ============================================
# TODAY STATUS SERIALIZER (NEW)
# ============================================

class TodayPaymentStatusSerializer(serializers.Serializer):
    """Serializer for today's payment status"""
    has_paid = serializers.BooleanField()
    status = serializers.CharField()
    message = serializers.CharField()
    amount = serializers.FloatField()
    excuse_details = serializers.DictField(required=False, allow_null=True)


# ============================================
# SUMMARY OF ALL SERIALIZERS
# ============================================
"""
PAYMENT SERIALIZERS:
- PaymentInitiateSerializer - For initiating payment
- PaymentConfirmSerializer - For confirming payment
- PaymentHistorySerializer - For payment history (trader view)
- PaymentDetailSerializer - For payment details (authority view)
- PaymentStatusSerializer - For payment status response

EXCUSE SERIALIZERS (NEW):
- ExcuseSerializer - For excuse details (full view)
- ExcuseCreateSerializer - For creating excuse request
- ExcuseApproveSerializer - For approving/rejecting excuse
- ExcuseListSerializer - For listing excuses (summary view)

RECEIPT SERIALIZERS:
- DigitalReceiptSerializer - For digital receipt details
- ReceiptDataSerializer - For receipt data response

TRANSACTION LOG SERIALIZER:
- TransactionLogSerializer - For transaction logs

STATUS SERIALIZERS (NEW):
- MonthlyPaymentStatusSerializer - For monthly payment status
- TodayPaymentStatusSerializer - For today's payment status
"""