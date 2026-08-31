# apps/trading/serializers.py - COMPLETE FIXED VERSION

from rest_framework import serializers
from .models import (
    Payment, DigitalReceipt, TransactionLog, Excuse
)
from apps.core.models import TraderProfile, TraderBusiness


# ============================================
# PAYMENT SERIALIZERS - UPDATED WITH BUSINESS
# ============================================

class PaymentInitiateSerializer(serializers.Serializer):
    """
    Serializer for initiating payment - UPDATED with business selection
    
    Request body:
    {
        "amount": 1000,
        "phone_number": "0712345678",  # optional
        "business_ids": [1, 2]  # optional - if not provided, pay for all
    }
    """
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    phone_number = serializers.CharField(max_length=20, required=False)
    business_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        help_text="List of business IDs to pay for. If empty, pay for all active businesses."
    )
    
    def validate_amount(self, value):
        if value and value <= 0:
            raise serializers.ValidationError("Amount must be greater than 0")
        return value
    
    def validate_business_ids(self, value):
        if value and len(value) == 0:
            raise serializers.ValidationError("At least one business ID is required")
        return value


class PaymentConfirmSerializer(serializers.Serializer):
    """Serializer for confirming payment"""
    checkout_id = serializers.CharField()
    pin = serializers.CharField(max_length=4, required=True)
    
    def validate_pin(self, value):
        print(f"[Serializer] ===== PIN VALIDATION =====")
        print(f"[Serializer] Raw value: {value}")
        print(f"[Serializer] Value type: {type(value)}")
        print(f"[Serializer] Value length: {len(value)}")
        print(f"[Serializer] Value repr: {repr(value)}")
        
        if not value:
            print(f"[Serializer] ❌ PIN is empty or None")
            raise serializers.ValidationError("PIN is required")
        
        pin_str = str(value)
        print(f"[Serializer] After str(): {pin_str}")
        print(f"[Serializer] After str() type: {type(pin_str)}")
        
        if len(pin_str) != 4:
            print(f"[Serializer] ❌ PIN length is {len(pin_str)}, expected 4")
            raise serializers.ValidationError("PIN must be 4 digits")
        
        if not pin_str.isdigit():
            print(f"[Serializer] ❌ PIN contains non-digit characters: {pin_str}")
            raise serializers.ValidationError("PIN must contain only digits")
        
        print(f"[Serializer] ✅ PIN validation passed: {pin_str}")
        return pin_str
    
    def validate_checkout_id(self, value):
        print(f"[Serializer] ===== CHECKOUT ID VALIDATION =====")
        print(f"[Serializer] Raw value: {value}")
        print(f"[Serializer] Value type: {type(value)}")
        print(f"[Serializer] Value repr: {repr(value)}")
        
        if not value:
            print(f"[Serializer] ❌ Checkout ID is empty or None")
            raise serializers.ValidationError("Checkout ID is required")
        
        checkout_str = str(value).strip()
        print(f"[Serializer] After str().strip(): {checkout_str}")
        
        if not checkout_str:
            print(f"[Serializer] ❌ Checkout ID is empty after stripping")
            raise serializers.ValidationError("Checkout ID cannot be empty")
        
        if len(checkout_str) < 5:
            print(f"[Serializer] ❌ Checkout ID is too short: {len(checkout_str)}")
            raise serializers.ValidationError("Invalid checkout_id format")
        
        print(f"[Serializer] ✅ Checkout ID validation passed: {checkout_str}")
        return checkout_str


class PaymentBusinessSerializer(serializers.Serializer):
    """Serializer for business breakdown in payment"""
    id = serializers.IntegerField()
    name = serializers.CharField()
    business_type = serializers.CharField()
    business_type_display = serializers.CharField()
    category = serializers.CharField()
    category_display = serializers.CharField()
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)


# ============================================
# PAYMENT HISTORY SERIALIZER - FIXED
# ============================================

class PaymentHistorySerializer(serializers.ModelSerializer):
    """Serializer for payment history - UPDATED with business info"""
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    formatted_amount = serializers.SerializerMethodField()
    formatted_payment_for_date = serializers.SerializerMethodField()
    status_display = serializers.SerializerMethodField()
    payment_scope_display = serializers.SerializerMethodField()
    business_names = serializers.SerializerMethodField()
    business_count = serializers.SerializerMethodField()
    business_breakdown = serializers.SerializerMethodField()
    
    class Meta:
        model = Payment
        fields = [
            'id', 'reference', 'checkout_id', 'transaction_id', 'amount', 'formatted_amount',
            'status', 'status_display', 'payment_method', 'payment_date',
            'payment_for_date', 'formatted_payment_for_date', 'receipt_number',
            'trader_name', 'trader_id',
            'payment_scope', 'payment_scope_display',
            'business', 'business_names', 'business_count', 'business_breakdown',
            'covered_businesses'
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
    
    def get_payment_scope_display(self, obj):
        scope_map = {
            'single': 'Single Business',
            'multiple': 'Multiple Businesses',
            'all': 'All Businesses'
        }
        return scope_map.get(obj.payment_scope, obj.payment_scope)
    
    def get_business_names(self, obj):
        return obj.get_business_names()
    
    def get_business_count(self, obj):
        if obj.payment_scope == 'single' and obj.business:
            return 1
        return len(obj.covered_businesses) if obj.covered_businesses else 0
    
    def get_business_breakdown(self, obj):
        """
        ✅ FIXED: Includes BOTH `business` field AND `covered_businesses`
        """
        businesses = []
        
        # 1. Add from covered_businesses
        if obj.covered_businesses:
            businesses_from_covered = TraderBusiness.objects.filter(
                id__in=obj.covered_businesses
            )
            businesses.extend(businesses_from_covered)
        
        # 2. Add from business field (if not already included)
        if obj.business and obj.business.id not in [b.id for b in businesses]:
            businesses.append(obj.business)
        
        # 3. If no businesses found, try to get from payment scope
        if not businesses and obj.payment_scope == 'single' and obj.business:
            businesses = [obj.business]
        
        return [
            {
                'id': b.id,
                'name': b.business_name,
                'business_type': b.get_business_type_display(),
                'category': b.category,
                'category_display': b.get_category_display(),
                'amount': float(b.fixed_daily_levy)
            }
            for b in businesses
        ]


class PaymentDetailSerializer(serializers.ModelSerializer):
    """
    Detailed payment serializer for authority view - UPDATED with business
    """
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    trader_phone = serializers.CharField(source='trader.user.phone_number', read_only=True)
    trader_email = serializers.EmailField(source='trader.user.email', read_only=True)
    formatted_amount = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    formatted_payment_for_date = serializers.SerializerMethodField()
    payment_scope_display = serializers.SerializerMethodField()
    business_names = serializers.SerializerMethodField()
    business_breakdown = serializers.SerializerMethodField()
    business_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Payment
        fields = [
            'id', 'reference', 'checkout_id', 'transaction_id', 'amount', 'formatted_amount',
            'status', 'status_display', 'payment_method', 'payment_date',
            'payment_for_date', 'formatted_payment_for_date', 'receipt_number',
            'trader_name', 'trader_id', 'trader_phone', 'trader_email',
            'metadata',
            'payment_scope', 'payment_scope_display',
            'business', 'business_names', 'business_count', 'business_breakdown',
            'covered_businesses'
        ]
    
    def get_formatted_amount(self, obj):
        return f"{obj.amount:,.0f} TZS"
    
    def get_formatted_payment_for_date(self, obj):
        if obj.payment_for_date:
            return obj.payment_for_date.strftime("%d %B %Y")
        return None
    
    def get_payment_scope_display(self, obj):
        scope_map = {
            'single': 'Single Business',
            'multiple': 'Multiple Businesses',
            'all': 'All Businesses'
        }
        return scope_map.get(obj.payment_scope, obj.payment_scope)
    
    def get_business_names(self, obj):
        return obj.get_business_names()
    
    def get_business_count(self, obj):
        if obj.payment_scope == 'single' and obj.business:
            return 1
        return len(obj.covered_businesses) if obj.covered_businesses else 0
    
    def get_business_breakdown(self, obj):
        """
        ✅ FIXED: Includes BOTH `business` field AND `covered_businesses`
        """
        businesses = []
        
        if obj.covered_businesses:
            businesses_from_covered = TraderBusiness.objects.filter(
                id__in=obj.covered_businesses
            )
            businesses.extend(businesses_from_covered)
        
        if obj.business and obj.business.id not in [b.id for b in businesses]:
            businesses.append(obj.business)
        
        if not businesses and obj.payment_scope == 'single' and obj.business:
            businesses = [obj.business]
        
        return [
            {
                'id': b.id,
                'name': b.business_name,
                'business_type': b.get_business_type_display(),
                'category': b.category,
                'category_display': b.get_category_display(),
                'amount': float(b.fixed_daily_levy)
            }
            for b in businesses
        ]


class PaymentStatusSerializer(serializers.Serializer):
    """Serializer for payment status response - UPDATED with business"""
    status = serializers.CharField()
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    receipt_number = serializers.CharField(required=False, allow_null=True)
    transaction_id = serializers.CharField(required=False, allow_null=True)
    payment_for_date = serializers.DateField(required=False, allow_null=True)
    business_ids = serializers.ListField(child=serializers.IntegerField(), required=False)
    business_count = serializers.IntegerField(required=False)
    payment_scope = serializers.CharField(required=False)
    business_breakdown = serializers.ListField(child=serializers.DictField(), required=False)


# ============================================
# PAYMENT SUMMARY SERIALIZERS
# ============================================

class BusinessPaymentStatusSerializer(serializers.Serializer):
    """Serializer for per-business payment status"""
    id = serializers.IntegerField()
    name = serializers.CharField()
    business_type = serializers.CharField()
    business_type_display = serializers.CharField()
    category = serializers.CharField()
    category_display = serializers.CharField()
    daily_levy = serializers.DecimalField(max_digits=12, decimal_places=2)
    has_paid_today = serializers.BooleanField()
    has_excuse_today = serializers.BooleanField()
    is_compliant_today = serializers.BooleanField()
    status = serializers.CharField()


class PaymentSummarySerializer(serializers.Serializer):
    """Serializer for payment summary response"""
    date = serializers.DateField()
    business_count = serializers.IntegerField()
    businesses = BusinessPaymentStatusSerializer(many=True)
    total_daily_levy = serializers.DecimalField(max_digits=12, decimal_places=2)
    total_paid_today = serializers.DecimalField(max_digits=12, decimal_places=2)
    total_due_today = serializers.DecimalField(max_digits=12, decimal_places=2)
    all_paid = serializers.BooleanField()


# ============================================
# EXCUSE SERIALIZERS - UPDATED WITH BUSINESS
# ============================================

class ExcuseSerializer(serializers.ModelSerializer):
    """Serializer for excuse requests - UPDATED with business"""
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
    
    business_name = serializers.CharField(source='business.business_name', read_only=True, allow_null=True)
    business_type_display = serializers.CharField(source='business.get_business_type_display', read_only=True, allow_null=True)
    category_display = serializers.CharField(source='business.get_category_display', read_only=True, allow_null=True)
    
    class Meta:
        model = Excuse
        fields = [
            'id', 'trader', 'trader_name', 'trader_id',
            'business', 'business_name', 'business_type_display', 'category_display',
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
    """Serializer for creating excuse request - UPDATED with business"""
    trader_id = serializers.IntegerField()
    business_id = serializers.IntegerField(required=False, allow_null=True)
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
    
    def validate_business_id(self, value):
        if value:
            try:
                business = TraderBusiness.objects.get(id=value, status='active')
            except TraderBusiness.DoesNotExist:
                raise serializers.ValidationError("Business not found or not active")
        return value
    
    def validate(self, data):
        trader_id = data.get('trader_id')
        business_id = data.get('business_id')
        excuse_date = data.get('excuse_date')
        
        # ✅ FIXED: Check that business belongs to trader
        if trader_id and business_id:
            try:
                business = TraderBusiness.objects.get(id=business_id, trader_id=trader_id)
            except TraderBusiness.DoesNotExist:
                raise serializers.ValidationError({
                    'business_id': 'This business does not belong to the trader'
                })
        
        if trader_id and business_id and excuse_date:
            # Check if business already has an approved excuse for this date
            existing = Excuse.objects.filter(
                trader_id=trader_id,
                business_id=business_id,
                excuse_date=excuse_date,
                status__in=['approved', 'auto_approved']
            ).first()
            
            if existing:
                raise serializers.ValidationError(
                    f"This business already has an approved excuse for {excuse_date}"
                )
            
            # Check if business already paid for this date
            from .models import Payment
            has_paid = Payment.objects.filter(
                trader_id=trader_id,
                business_id=business_id,
                payment_for_date=excuse_date,
                status='completed'
            ).exists()
            
            if has_paid:
                raise serializers.ValidationError(
                    f"This business already paid for {excuse_date}. Cannot request excuse."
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
    """Serializer for listing excuses (summary view) - UPDATED with business"""
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    excuse_type_display = serializers.CharField(source='get_excuse_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    formatted_excuse_date = serializers.SerializerMethodField()
    is_active = serializers.SerializerMethodField()
    business_name = serializers.CharField(source='business.business_name', read_only=True, allow_null=True)
    
    class Meta:
        model = Excuse
        fields = [
            'id', 'trader_name', 'trader_id',
            'business', 'business_name',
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
# DIGITAL RECEIPT SERIALIZERS - FIXED
# ============================================

class DigitalReceiptSerializer(serializers.ModelSerializer):
    """Serializer for digital receipt - UPDATED with business"""
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    formatted_amount = serializers.SerializerMethodField()
    formatted_date = serializers.SerializerMethodField()
    formatted_payment_date = serializers.SerializerMethodField()
    payment_type_display = serializers.CharField(source='get_payment_type_display', read_only=True)
    payment_method_display = serializers.CharField(source='get_payment_method_display', read_only=True)
    
    business_breakdown = serializers.SerializerMethodField()
    business_count = serializers.SerializerMethodField()
    payment_scope_display = serializers.SerializerMethodField()
    
    class Meta:
        model = DigitalReceipt
        fields = [
            'receipt_number', 'trader_name', 'trader_id', 'amount', 'formatted_amount',
            'payment_method', 'payment_method_display', 'payment_type', 'payment_type_display',
            'transaction_id', 'checkout_id', 'qr_code', 'pdf_file',
            'generated_at', 'formatted_date', 'emailed', 'sms_sent',
            'payment_date', 'formatted_payment_date', 'day_number',
            'business_breakdown', 'business_count', 'payment_scope_display'
        ]
    
    def get_formatted_amount(self, obj):
        return f"{obj.amount:,.0f} TZS"
    
    def get_formatted_date(self, obj):
        return obj.generated_at.strftime("%d %B %Y, %H:%M")
    
    def get_formatted_payment_date(self, obj):
        if obj.payment_date:
            return obj.payment_date.strftime("%d %B %Y")
        return None
    
    def get_business_breakdown(self, obj):
        """
        ✅ FIXED: Includes BOTH `business` field AND `covered_businesses`
        """
        if not obj.payment:
            return []
        
        businesses = []
        payment = obj.payment
        
        if payment.covered_businesses:
            businesses_from_covered = TraderBusiness.objects.filter(
                id__in=payment.covered_businesses
            )
            businesses.extend(businesses_from_covered)
        
        if payment.business and payment.business.id not in [b.id for b in businesses]:
            businesses.append(payment.business)
        
        if not businesses and payment.payment_scope == 'single' and payment.business:
            businesses = [payment.business]
        
        return [
            {
                'id': b.id,
                'name': b.business_name,
                'business_type': b.get_business_type_display(),
                'category': b.category,
                'category_display': b.get_category_display(),
                'amount': float(b.fixed_daily_levy)
            }
            for b in businesses
        ]
    
    def get_business_count(self, obj):
        if obj.payment:
            if obj.payment.payment_scope == 'single' and obj.payment.business:
                return 1
            return len(obj.payment.covered_businesses) if obj.payment.covered_businesses else 0
        return 0
    
    def get_payment_scope_display(self, obj):
        if obj.payment:
            return obj.payment.get_payment_scope_display()
        return 'Single Business'


class ReceiptDataSerializer(serializers.Serializer):
    """Serializer for receipt data response - UPDATED with business"""
    success = serializers.BooleanField()
    receipt = serializers.DictField()
    business_breakdown = serializers.ListField(child=serializers.DictField(), required=False)
    business_count = serializers.IntegerField(required=False)
    payment_scope = serializers.CharField(required=False)
    payment_scope_display = serializers.CharField(required=False)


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
# MONTHLY STATUS SERIALIZERS
# ============================================

class MonthlyBusinessStatusSerializer(serializers.Serializer):
    """Serializer for per-business monthly status"""
    business_id = serializers.IntegerField()
    business_name = serializers.CharField()
    business_type = serializers.CharField()
    category = serializers.CharField()
    category_display = serializers.CharField()
    daily_levy = serializers.DecimalField(max_digits=12, decimal_places=2)
    days_paid = serializers.IntegerField()
    days_excused = serializers.IntegerField()
    days_remaining = serializers.IntegerField()
    completion_percentage = serializers.FloatField()
    total_amount_paid = serializers.FloatField()
    expected_amount = serializers.FloatField()
    status = serializers.CharField()


class MonthlyPaymentStatusSerializer(serializers.Serializer):
    """Serializer for monthly payment status - UPDATED with per-business breakdown"""
    days_paid = serializers.IntegerField()
    days_excused = serializers.IntegerField()
    days_in_month = serializers.IntegerField()
    days_remaining = serializers.IntegerField()
    completion_percentage = serializers.FloatField()
    total_amount_paid = serializers.FloatField()
    expected_amount = serializers.FloatField()
    status = serializers.CharField()
    
    business_breakdown = MonthlyBusinessStatusSerializer(many=True, required=False)
    business_count = serializers.IntegerField(required=False)


# ============================================
# TODAY STATUS SERIALIZERS
# ============================================

class TodayBusinessStatusSerializer(serializers.Serializer):
    """Serializer for per-business today's status"""
    business_id = serializers.IntegerField()
    business_name = serializers.CharField()
    business_type = serializers.CharField()
    business_type_display = serializers.CharField()
    category = serializers.CharField()
    category_display = serializers.CharField()
    daily_levy = serializers.DecimalField(max_digits=12, decimal_places=2)
    has_paid = serializers.BooleanField()
    has_excuse = serializers.BooleanField()
    is_compliant = serializers.BooleanField()
    status = serializers.CharField()


class TodayPaymentStatusSerializer(serializers.Serializer):
    """Serializer for today's payment status - UPDATED with per-business breakdown"""
    has_paid = serializers.BooleanField()
    status = serializers.CharField()
    message = serializers.CharField()
    amount = serializers.FloatField()
    excuse_details = serializers.DictField(required=False, allow_null=True)
    
    business_breakdown = TodayBusinessStatusSerializer(many=True, required=False)
    business_count = serializers.IntegerField(required=False)
    businesses_paid = serializers.IntegerField(required=False)
    businesses_excused = serializers.IntegerField(required=False)
    businesses_unpaid = serializers.IntegerField(required=False)
    total_daily_levy = serializers.FloatField(required=False)
    total_paid_today = serializers.FloatField(required=False)
    total_excused_today = serializers.FloatField(required=False)
    total_due_today = serializers.FloatField(required=False)


# ============================================
# BUSINESS SERIALIZERS (From core app)
# ============================================

class TraderBusinessSerializer(serializers.ModelSerializer):
    """Serializer for trader businesses"""
    category_display = serializers.CharField(source='get_category_display', read_only=True)
    business_type_display = serializers.CharField(source='get_business_type_display', read_only=True)
    physical_setup_display = serializers.CharField(source='get_physical_setup_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    daily_levy_formatted = serializers.SerializerMethodField()
    monthly_levy_formatted = serializers.SerializerMethodField()
    monthly_completion = serializers.SerializerMethodField()
    monthly_status = serializers.SerializerMethodField()
    has_paid_today = serializers.SerializerMethodField()
    has_excuse_today = serializers.SerializerMethodField()
    is_compliant_today = serializers.SerializerMethodField()
    
    class Meta:
        model = TraderBusiness
        fields = [
            'id', 'business_name', 'business_type', 'business_type_display',
            'physical_setup', 'physical_setup_display', 'location',
            'category', 'category_display', 'fixed_daily_levy', 'daily_levy_formatted',
            'fixed_monthly_levy', 'monthly_levy_formatted', 'payment_mode',
            'status', 'status_display', 'is_primary',
            'total_days_paid', 'total_days_excused', 'last_payment_date',
            'estimated_sales', 'created_at', 'updated_at',
            'assigned_zone', 'registration_date',
            'current_month_days_paid', 'current_month_days_excused',
            'monthly_completion', 'monthly_status',
            'has_paid_today', 'has_excuse_today', 'is_compliant_today'
        ]
        read_only_fields = [
            'id', 'created_at', 'updated_at', 'total_days_paid',
            'total_days_excused', 'last_payment_date',
            'current_month_days_paid', 'current_month_days_excused'
        ]
    
    def get_daily_levy_formatted(self, obj):
        return f"{obj.fixed_daily_levy:,.0f} TZS"
    
    def get_monthly_levy_formatted(self, obj):
        return f"{obj.fixed_monthly_levy:,.0f} TZS"
    
    def get_monthly_completion(self, obj):
        return obj.get_monthly_completion()
    
    def get_monthly_status(self, obj):
        return obj.get_monthly_status()
    
    def get_has_paid_today(self, obj):
        from django.utils import timezone
        return obj.has_paid_on_date(timezone.now().date())
    
    def get_has_excuse_today(self, obj):
        from django.utils import timezone
        return obj.has_excuse_on_date(timezone.now().date())
    
    def get_is_compliant_today(self, obj):
        from django.utils import timezone
        return obj.is_compliant_on_date(timezone.now().date())