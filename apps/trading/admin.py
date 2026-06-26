from django.contrib import admin
from django.utils.html import format_html
from django.db import ProgrammingError, OperationalError
from django.core.exceptions import ImproperlyConfigured
import logging

logger = logging.getLogger(__name__)

from .models import Payment, Declaration, DigitalReceipt, TransactionLog, PaymentSchedule, DeclarationHistory


# ============================================================================
# SAFE MODEL REGISTRATION - Prevents errors if tables don't exist yet
# ============================================================================

def safe_register(model, admin_class=None):
    """Safely register a model with admin if the table exists"""
    try:
        # Check if table exists by trying a simple query
        if model.objects.exists():
            pass
        if admin_class:
            admin.site.register(model, admin_class)
        else:
            admin.site.register(model)
        logger.info(f"Successfully registered {model.__name__} in admin")
        return True
    except (ProgrammingError, OperationalError, ImproperlyConfigured) as e:
        logger.warning(f"Could not register {model.__name__} in admin: {e}")
        return False
    except Exception as e:
        logger.error(f"Unexpected error registering {model.__name__}: {e}")
        return False


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('id', 'reference', 'trader', 'amount_formatted', 'status', 'payment_method', 'payment_date')
    list_filter = ('status', 'payment_method', 'payment_date')
    search_fields = ('reference', 'trader__trader_id_code', 'trader__user__full_name', 'transaction_id')
    readonly_fields = ('payment_date',)
    
    fieldsets = (
        ('Payment Information', {
            'fields': ('reference', 'amount', 'status', 'payment_method')
        }),
        ('Transaction Details', {
            'fields': ('checkout_id', 'transaction_id', 'receipt_number')
        }),
        ('Trader Information', {
            'fields': ('trader',)
        }),
        ('Notifications', {
            'fields': ('receipt_sent', 'sms_sent', 'email_sent'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('payment_date',),
            'classes': ('collapse',)
        })
    )
    
    def amount_formatted(self, obj):
        return f"{obj.amount:,.0f} TZS"
    amount_formatted.short_description = 'Amount'
    
    def get_queryset(self, request):
        try:
            return super().get_queryset(request).select_related('trader', 'trader__user')
        except (ProgrammingError, OperationalError):
            return super().get_queryset(request)


@admin.register(Declaration)
class DeclarationAdmin(admin.ModelAdmin):
    list_display = ('id', 'trader', 'month', 'year', 'calculated_levy_formatted', 'payment_status', 'rule_applied', 'declared_date')
    list_filter = ('payment_status', 'rule_applied', 'month', 'year', 'declared_date')
    search_fields = ('trader__trader_id_code', 'trader__user__full_name')
    readonly_fields = ('declared_date',)
    
    fieldsets = (
        ('Declaration Information', {
            'fields': ('trader', 'month', 'year', 'days_in_month', 'declared_sales')
        }),
        ('Calculation Results', {
            'fields': ('calculated_percentage', 'calculated_minimum', 'calculated_levy', 'rule_applied')
        }),
        ('Payment Status', {
            'fields': ('payment_status', 'penalty', 'penalty_reason')
        }),
        ('Override Information', {
            'fields': ('is_overridden', 'override_reason', 'override_by', 'override_until'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('declared_date',),
            'classes': ('collapse',)
        })
    )
    
    def calculated_levy_formatted(self, obj):
        return f"{obj.calculated_levy:,.0f} TZS"
    calculated_levy_formatted.short_description = 'Levy Amount'
    
    def get_queryset(self, request):
        try:
            return super().get_queryset(request).select_related('trader', 'trader__user', 'override_by')
        except (ProgrammingError, OperationalError):
            return super().get_queryset(request)


@admin.register(DigitalReceipt)
class DigitalReceiptAdmin(admin.ModelAdmin):
    list_display = ('receipt_number', 'trader', 'amount_formatted', 'payment_method', 'generated_at', 'qr_preview')
    list_filter = ('payment_method', 'generated_at', 'emailed', 'sms_sent')
    search_fields = ('receipt_number', 'trader__trader_id_code', 'trader__user__full_name', 'transaction_id')
    readonly_fields = ('generated_at',)
    
    fieldsets = (
        ('Receipt Information', {
            'fields': ('receipt_number', 'trader', 'payment', 'amount', 'payment_method')
        }),
        ('Transaction Details', {
            'fields': ('transaction_id', 'qr_code', 'pdf_file')
        }),
        ('Notifications', {
            'fields': ('emailed', 'sms_sent'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('generated_at',),
            'classes': ('collapse',)
        })
    )
    
    def amount_formatted(self, obj):
        return f"{obj.amount:,.0f} TZS"
    amount_formatted.short_description = 'Amount'
    
    def qr_preview(self, obj):
        if obj.qr_code:
            return format_html('<img src="{}" width="50" height="50" />', obj.qr_code.url)
        return '-'
    qr_preview.short_description = 'QR Code'
    
    def get_queryset(self, request):
        try:
            return super().get_queryset(request).select_related('trader', 'trader__user', 'payment')
        except (ProgrammingError, OperationalError):
            return super().get_queryset(request)


@admin.register(TransactionLog)
class TransactionLogAdmin(admin.ModelAdmin):
    list_display = ('id', 'transaction_id', 'transaction_type', 'status', 'created_at')
    list_filter = ('transaction_type', 'status', 'created_at')
    search_fields = ('transaction_id', 'error_message')
    readonly_fields = ('created_at',)
    
    fieldsets = (
        ('Transaction Details', {
            'fields': ('transaction_id', 'transaction_type', 'status')
        }),
        ('Data', {
            'fields': ('request_data', 'response_data', 'error_message')
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        })
    )
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False
    
    def get_queryset(self, request):
        try:
            return super().get_queryset(request)
        except (ProgrammingError, OperationalError):
            return super().get_queryset(request)


@admin.register(PaymentSchedule)
class PaymentScheduleAdmin(admin.ModelAdmin):
    list_display = ('trader', 'payment_mode', 'next_payment_due', 'current_period_amount_formatted', 'is_active')
    list_filter = ('payment_mode', 'is_active')
    search_fields = ('trader__trader_id_code', 'trader__user__full_name')
    readonly_fields = ('updated_at',)
    
    fieldsets = (
        ('Schedule Information', {
            'fields': ('trader', 'payment_mode', 'is_active')
        }),
        ('Current Period', {
            'fields': ('current_period_start', 'current_period_end', 'current_period_amount')
        }),
        ('Next Payment', {
            'fields': ('next_payment_due',)
        }),
        ('Timestamps', {
            'fields': ('updated_at',),
            'classes': ('collapse',)
        })
    )
    
    def current_period_amount_formatted(self, obj):
        return f"{obj.current_period_amount:,.0f} TZS"
    current_period_amount_formatted.short_description = 'Period Amount'
    
    def get_queryset(self, request):
        try:
            return super().get_queryset(request).select_related('trader', 'trader__user', 'payment_mode')
        except (ProgrammingError, OperationalError):
            return super().get_queryset(request)


@admin.register(DeclarationHistory)
class DeclarationHistoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'declaration', 'field_name', 'old_value', 'new_value', 'changed_by', 'changed_at')
    list_filter = ('field_name', 'changed_at')
    search_fields = ('declaration__trader__trader_id_code', 'declaration__trader__user__full_name', 'change_reason')
    readonly_fields = ('changed_at',)
    
    fieldsets = (
        ('Declaration', {
            'fields': ('declaration',)
        }),
        ('Change Details', {
            'fields': ('field_name', 'old_value', 'new_value', 'change_reason')
        }),
        ('Changed By', {
            'fields': ('changed_by',)
        }),
        ('Timestamps', {
            'fields': ('changed_at',),
            'classes': ('collapse',)
        })
    )
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False
    
    def get_queryset(self, request):
        try:
            return super().get_queryset(request).select_related('declaration', 'changed_by')
        except (ProgrammingError, OperationalError):
            return super().get_queryset(request)


# ============================================================================
# ALTERNATIVE: Manual registration with error handling
# ============================================================================

# Uncomment the lines below if you want to try manual registration
# This will attempt to register all models without crashing if some fail

# models_to_register = [
#     Payment,
#     Declaration,
#     DigitalReceipt,
#     TransactionLog,
#     PaymentSchedule,
#     DeclarationHistory,
# ]
#
# for model in models_to_register:
#     safe_register(model)