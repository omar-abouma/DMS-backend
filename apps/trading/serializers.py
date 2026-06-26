from rest_framework import serializers
from .models import (
    Payment, Declaration, DigitalReceipt, PaymentSchedule, 
    DeclarationHistory, DailyPaymentRecord
)
from apps.core.models import TraderProfile


class PaymentInitiateSerializer(serializers.Serializer):
    """Serializer for initiating payment"""
    amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    phone_number = serializers.CharField(max_length=20, required=False)
    
    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Amount must be greater than 0")
        return value


class PaymentConfirmSerializer(serializers.Serializer):
    """Serializer for confirming payment - Uses checkout_id + PIN from Levypesa"""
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
    
    class Meta:
        model = Payment
        fields = [
            'id', 'reference', 'checkout_id', 'transaction_id', 'amount', 'formatted_amount',
            'status', 'payment_method', 'payment_date', 'receipt_number',
            'trader_name', 'trader_id'
        ]
    
    def get_formatted_amount(self, obj):
        return f"{obj.amount:,.0f} TZS"


class PaymentDetailSerializer(serializers.ModelSerializer):
    """Detailed payment serializer for authority view"""
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    trader_phone = serializers.CharField(source='trader.user.phone_number', read_only=True)
    trader_email = serializers.EmailField(source='trader.user.email', read_only=True)
    trader_category = serializers.CharField(source='trader.category', read_only=True)
    formatted_amount = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = Payment
        fields = '__all__'
    
    def get_formatted_amount(self, obj):
        return f"{obj.amount:,.0f} TZS"


class DeclarationSubmitSerializer(serializers.Serializer):
    """Serializer for submitting declaration"""
    month = serializers.IntegerField(min_value=1, max_value=12)
    year = serializers.IntegerField(min_value=2020, max_value=2030)
    declared_sales = serializers.DecimalField(max_digits=12, decimal_places=2)
    days_in_month = serializers.IntegerField(min_value=28, max_value=31)
    
    def validate_month(self, value):
        from django.utils import timezone
        current_month = timezone.now().month
        current_year = timezone.now().year
        if value != current_month:
            # Allow only current month or previous month for late declaration
            if value != current_month - 1 and value != current_month:
                raise serializers.ValidationError("Declaration can only be submitted for current or previous month")
        return value


class DailyPaymentRecordSerializer(serializers.ModelSerializer):
    """Serializer for daily payment record"""
    day = serializers.SerializerMethodField()
    formatted_amount = serializers.SerializerMethodField()
    formatted_paid_at = serializers.SerializerMethodField()
    status_display = serializers.SerializerMethodField()
    status_color = serializers.SerializerMethodField()
    receipt_number = serializers.SerializerMethodField()
    date_display = serializers.SerializerMethodField()
    
    class Meta:
        model = DailyPaymentRecord
        fields = [
            'id', 'day', 'payment_date', 'date_display', 'amount', 'formatted_amount',
            'status', 'status_display', 'status_color',
            'paid_at', 'formatted_paid_at', 'payment_id', 'receipt_number'
        ]
    
    def get_day(self, obj):
        """Extract day number from payment_date"""
        return obj.payment_date.day
    
    def get_date_display(self, obj):
        """Format date for display"""
        return obj.payment_date.strftime("%d %b %Y")
    
    def get_receipt_number(self, obj):
        """Get receipt number from linked payment"""
        if obj.payment and obj.payment.receipt_number:
            return obj.payment.receipt_number
        return None
    
    def get_formatted_amount(self, obj):
        return f"{obj.amount:,.0f} TZS"
    
    def get_formatted_paid_at(self, obj):
        if obj.paid_at:
            return obj.paid_at.strftime("%d %B %Y, %H:%M")
        return None
    
    def get_status_display(self, obj):
        status_map = {
            'paid': 'Paid',
            'pending': 'Pending',
            'waived': 'Waived',
            'overdue': 'Overdue',
        }
        return status_map.get(obj.status, obj.status)
    
    def get_status_color(self, obj):
        color_map = {
            'paid': 'success',
            'pending': 'warning',
            'waived': 'info',
            'overdue': 'danger',
        }
        return color_map.get(obj.status, 'default')

class DeclarationHistorySerializer(serializers.ModelSerializer):
    """Serializer for declaration history (trader view)"""
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    month_name = serializers.SerializerMethodField()
    formatted_sales = serializers.SerializerMethodField()
    formatted_levy = serializers.SerializerMethodField()
    formatted_penalty = serializers.SerializerMethodField()
    rule_display = serializers.SerializerMethodField()
    status_display = serializers.SerializerMethodField()
    status_color = serializers.SerializerMethodField()
    completion_percentage = serializers.SerializerMethodField()
    days_paid = serializers.IntegerField(read_only=True)
    days_remaining = serializers.SerializerMethodField()
    
    class Meta:
        model = Declaration
        fields = [
            'id', 'trader_name', 'trader_id', 'month', 'year', 'month_name',
            'declared_sales', 'formatted_sales', 'calculated_levy', 'formatted_levy',
            'calculated_percentage', 'calculated_minimum', 'rule_display',
            'payment_status', 'status_display', 'status_color',
            'penalty', 'formatted_penalty', 'declared_date',
            'days_paid', 'days_remaining', 'completion_percentage',
            'is_overridden', 'override_reason'
        ]
    
    def get_month_name(self, obj):
        months = ['January', 'February', 'March', 'April', 'May', 'June',
                  'July', 'August', 'September', 'October', 'November', 'December']
        return months[obj.month - 1] if 1 <= obj.month <= 12 else str(obj.month)
    
    def get_formatted_sales(self, obj):
        return f"{obj.declared_sales:,.0f} TZS"
    
    def get_formatted_levy(self, obj):
        return f"{obj.calculated_levy:,.0f} TZS"
    
    def get_formatted_penalty(self, obj):
        if obj.penalty > 0:
            return f"{obj.penalty:,.0f} TZS"
        return "-"
    
    def get_rule_display(self, obj):
        if obj.rule_applied == 'percentage':
            return "Percentage"
        return "Minimum"
    
    def get_status_display(self, obj):
        status_map = {
            'pending': 'Pending',
            'partial': 'Partial Payment',
            'completed': 'Completed',
            'overdue': 'Overdue',
            'exempted': 'Exempted',
        }
        return status_map.get(obj.payment_status, obj.payment_status)
    
    def get_status_color(self, obj):
        color_map = {
            'pending': 'warning',
            'partial': 'info',
            'completed': 'success',
            'overdue': 'danger',
            'exempted': 'secondary',
        }
        return color_map.get(obj.payment_status, 'default')
    
    def get_completion_percentage(self, obj):
        return obj.get_completion_percentage()
    
    def get_days_remaining(self, obj):
        return obj.get_days_remaining()


class DeclarationListSerializer(serializers.ModelSerializer):
    """Serializer for declaration list (authority view)"""
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    trader_category = serializers.CharField(source='trader.category', read_only=True)
    trader_payment_mode = serializers.CharField(source='trader.payment_mode', read_only=True)
    month_name = serializers.SerializerMethodField()
    formatted_sales = serializers.SerializerMethodField()
    formatted_levy = serializers.SerializerMethodField()
    display_levy = serializers.SerializerMethodField()  # Shows daily amount for daily mode
    status_display = serializers.SerializerMethodField()
    status_color = serializers.SerializerMethodField()
    completion_percentage = serializers.SerializerMethodField()
    
    class Meta:
        model = Declaration
        fields = [
            'id', 'trader_name', 'trader_id', 'trader_category', 'trader_payment_mode',
            'month', 'year', 'month_name', 'declared_sales', 'formatted_sales',
            'calculated_levy', 'formatted_levy', 'display_levy',
            'payment_status', 'status_display', 'status_color',
            'completion_percentage', 'declared_date'
        ]
    
    def get_month_name(self, obj):
        months = ['January', 'February', 'March', 'April', 'May', 'June',
                  'July', 'August', 'September', 'October', 'November', 'December']
        return months[obj.month - 1] if 1 <= obj.month <= 12 else str(obj.month)
    
    def get_formatted_sales(self, obj):
        return f"{obj.declared_sales:,.0f} TZS"
    
    def get_formatted_levy(self, obj):
        return f"{obj.calculated_levy:,.0f} TZS"
    
    def get_display_levy(self, obj):
        """Display levy based on payment mode"""
        if obj.trader.payment_mode == 'daily':
            daily_amount = obj.calculate_daily_levy()
            return f"{daily_amount:,.0f} TZS every day"
        return f"{obj.calculated_levy:,.0f} TZS"
    
    def get_status_display(self, obj):
        status_map = {
            'pending': 'Pending',
            'partial': 'Partial',
            'completed': 'Paid',
            'overdue': 'Overdue',
            'exempted': 'Exempted',
        }
        return status_map.get(obj.payment_status, obj.payment_status)
    
    def get_status_color(self, obj):
        color_map = {
            'pending': 'warning',
            'partial': 'info',
            'completed': 'success',
            'overdue': 'danger',
            'exempted': 'secondary',
        }
        return color_map.get(obj.payment_status, 'default')
    
    def get_completion_percentage(self, obj):
        return obj.get_completion_percentage()


class DeclarationDetailSerializer(serializers.ModelSerializer):
    """Detailed declaration serializer for single view"""
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    trader_phone = serializers.CharField(source='trader.user.phone_number', read_only=True)
    trader_email = serializers.EmailField(source='trader.user.email', read_only=True)
    trader_location = serializers.CharField(source='trader.location', read_only=True)
    trader_category = serializers.CharField(source='trader.category', read_only=True)
    trader_payment_mode = serializers.CharField(source='trader.payment_mode', read_only=True)
    trader_business_type = serializers.CharField(source='trader.get_business_type_display', read_only=True)
    trader_physical_setup = serializers.CharField(source='trader.get_physical_setup_display', read_only=True)
    month_name = serializers.SerializerMethodField()
    formatted_sales = serializers.SerializerMethodField()
    formatted_levy = serializers.SerializerMethodField()
    formatted_percentage = serializers.SerializerMethodField()
    formatted_minimum = serializers.SerializerMethodField()
    formatted_penalty = serializers.SerializerMethodField()
    rule_display = serializers.SerializerMethodField()
    status_display = serializers.SerializerMethodField()
    status_color = serializers.SerializerMethodField()
    override_by_name = serializers.CharField(source='override_by.full_name', read_only=True, allow_null=True)
    daily_levy = serializers.SerializerMethodField()
    daily_levy_formatted = serializers.SerializerMethodField()
    days_paid = serializers.IntegerField(read_only=True)
    days_remaining = serializers.SerializerMethodField()
    amount_remaining = serializers.SerializerMethodField()
    completion_percentage = serializers.SerializerMethodField()
    daily_payments = DailyPaymentRecordSerializer(many=True, read_only=True)
    
    class Meta:
        model = Declaration
        fields = [
            'id', 'trader_name', 'trader_id', 'trader_phone', 'trader_email',
            'trader_location', 'trader_category', 'trader_payment_mode',
            'trader_business_type', 'trader_physical_setup',
            'month', 'year', 'month_name', 'declared_sales', 'formatted_sales',
            'calculated_percentage', 'formatted_percentage',
            'calculated_minimum', 'formatted_minimum',
            'calculated_levy', 'formatted_levy', 'rule_display',
            'payment_status', 'status_display', 'status_color',
            'penalty', 'formatted_penalty', 'declared_date',
            'daily_levy', 'daily_levy_formatted', 'days_in_month',
            'days_paid', 'days_remaining', 'amount_remaining',
            'completion_percentage', 'daily_payments',
            'is_overridden', 'override_reason', 'override_by_name', 'override_until'
        ]
    
    def get_month_name(self, obj):
        months = ['January', 'February', 'March', 'April', 'May', 'June',
                  'July', 'August', 'September', 'October', 'November', 'December']
        return months[obj.month - 1] if 1 <= obj.month <= 12 else str(obj.month)
    
    def get_formatted_sales(self, obj):
        return f"{obj.declared_sales:,.0f} TZS"
    
    def get_formatted_levy(self, obj):
        return f"{obj.calculated_levy:,.0f} TZS"
    
    def get_formatted_percentage(self, obj):
        return f"{obj.calculated_percentage:,.0f} TZS"
    
    def get_formatted_minimum(self, obj):
        return f"{obj.calculated_minimum:,.0f} TZS"
    
    def get_formatted_penalty(self, obj):
        if obj.penalty > 0:
            return f"{obj.penalty:,.0f} TZS"
        return "-"
    
    def get_rule_display(self, obj):
        if obj.rule_applied == 'percentage':
            return "Percentage Rule"
        return "Minimum Rule"
    
    def get_status_display(self, obj):
        status_map = {
            'pending': 'Pending',
            'partial': 'Partial Payment',
            'completed': 'Completed',
            'overdue': 'Overdue',
            'exempted': 'Exempted',
        }
        return status_map.get(obj.payment_status, obj.payment_status)
    
    def get_status_color(self, obj):
        color_map = {
            'pending': 'warning',
            'partial': 'info',
            'completed': 'success',
            'overdue': 'danger',
            'exempted': 'secondary',
        }
        return color_map.get(obj.payment_status, 'default')
    
    def get_daily_levy(self, obj):
        return obj.calculate_daily_levy()
    
    def get_daily_levy_formatted(self, obj):
        return f"{obj.calculate_daily_levy():,.0f} TZS"
    
    def get_days_remaining(self, obj):
        return obj.get_days_remaining()
    
    def get_amount_remaining(self, obj):
        return f"{obj.get_amount_remaining():,.0f} TZS"
    
    def get_completion_percentage(self, obj):
        return obj.get_completion_percentage()


class DigitalReceiptSerializer(serializers.ModelSerializer):
    """Serializer for digital receipt"""
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    formatted_amount = serializers.SerializerMethodField()
    formatted_date = serializers.SerializerMethodField()
    payment_type_display = serializers.CharField(source='get_payment_type_display', read_only=True)
    payment_method_display = serializers.CharField(source='get_payment_method_display', read_only=True)
    
    class Meta:
        model = DigitalReceipt
        fields = [
            'receipt_number', 'trader_name', 'trader_id', 'amount', 'formatted_amount',
            'payment_method', 'payment_method_display', 'payment_type', 'payment_type_display',
            'transaction_id', 'checkout_id', 'qr_code', 'pdf_file',
            'generated_at', 'formatted_date', 'emailed', 'sms_sent',
            'payment_date', 'day_number'
        ]
    
    def get_formatted_amount(self, obj):
        return f"{obj.amount:,.0f} TZS"
    
    def get_formatted_date(self, obj):
        return obj.generated_at.strftime("%d %B %Y, %H:%M")


class PaymentScheduleSerializer(serializers.ModelSerializer):
    """Serializer for payment schedule"""
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    payment_mode_name = serializers.CharField(source='payment_mode.name', read_only=True)
    formatted_period_amount = serializers.SerializerMethodField()
    
    class Meta:
        model = PaymentSchedule
        fields = [
            'id', 'trader', 'trader_name', 'trader_id', 'payment_mode', 'payment_mode_name',
            'next_payment_due', 'current_period_start', 'current_period_end',
            'current_period_amount', 'formatted_period_amount', 'is_active'
        ]
    
    def get_formatted_period_amount(self, obj):
        return f"{obj.current_period_amount:,.0f} TZS"


class DeclarationHistoryLogSerializer(serializers.ModelSerializer):
    """Serializer for declaration change history"""
    changed_by_name = serializers.CharField(source='changed_by.full_name', read_only=True, allow_null=True)
    formatted_changed_at = serializers.SerializerMethodField()
    
    class Meta:
        model = DeclarationHistory
        fields = [
            'id', 'declaration', 'changed_by', 'changed_by_name',
            'field_name', 'old_value', 'new_value', 'change_reason',
            'changed_at', 'formatted_changed_at'
        ]
    
    def get_formatted_changed_at(self, obj):
        return obj.changed_at.strftime("%d %B %Y, %H:%M")


class CurrentDeclarationStatusSerializer(serializers.Serializer):
    """Serializer for current month declaration status"""
    has_declared = serializers.BooleanField()
    declared_sales = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True)
    calculated_levy = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True)
    daily_levy = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True)
    payment_status = serializers.CharField(required=False, allow_null=True)
    status_display = serializers.CharField(required=False, allow_null=True)
    declared_date = serializers.DateField(required=False, allow_null=True)
    declaration_deadline = serializers.CharField(required=False, allow_null=True)
    days_remaining = serializers.IntegerField(required=False, allow_null=True)
    days_paid = serializers.IntegerField(required=False, allow_null=True)
    completion_percentage = serializers.IntegerField(required=False, allow_null=True)


class OverrideDeclarationSerializer(serializers.Serializer):
    """Serializer for overriding a declaration"""
    override_type = serializers.ChoiceField(choices=['waive', 'exempt', 'extend'])
    override_reason = serializers.CharField(max_length=200)
    override_days = serializers.IntegerField(min_value=1, max_value=365, required=False, default=30)
    
    def validate_override_reason(self, value):
        if len(value.strip()) < 5:
            raise serializers.ValidationError("Override reason must be at least 5 characters")
        return value.strip()


class DailyPaymentStatusSerializer(serializers.Serializer):
    """Serializer for daily payment status (used by authority declaration page)"""
    declaration_id = serializers.IntegerField()
    trader_name = serializers.CharField()
    trader_id = serializers.CharField()
    month = serializers.IntegerField()
    year = serializers.IntegerField()
    month_name = serializers.CharField()
    daily_levy = serializers.DecimalField(max_digits=12, decimal_places=2)
    total_levy = serializers.DecimalField(max_digits=12, decimal_places=2)
    days_paid = serializers.IntegerField()
    days_total = serializers.IntegerField()
    completion_percentage = serializers.IntegerField()
    overall_status = serializers.CharField()
    daily_records = DailyPaymentRecordSerializer(many=True)


class DeclarationStatisticsSerializer(serializers.Serializer):
    """Serializer for declaration statistics (used by authority dashboard)"""
    total_declarations = serializers.IntegerField()
    pending_count = serializers.IntegerField()
    partial_count = serializers.IntegerField()
    completed_count = serializers.IntegerField()
    overdue_count = serializers.IntegerField()
    compliance_rate = serializers.DecimalField(max_digits=5, decimal_places=2)
    total_sales = serializers.DecimalField(max_digits=15, decimal_places=2)
    total_levy = serializers.DecimalField(max_digits=15, decimal_places=2)
    total_collected = serializers.DecimalField(max_digits=15, decimal_places=2)