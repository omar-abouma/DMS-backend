# apps/trading/admin.py - COMPLETE CLEAN VERSION
# PURE FIXED LEVY SYSTEM - NO DECLARATION

from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.utils import timezone
from .models import (
    Payment, DigitalReceipt, TransactionLog, Excuse
)


# ============================================
# PAYMENT ADMIN
# ============================================

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    """Admin configuration for Payment model"""
    
    list_display = [
        'id', 'reference', 'trader_info', 'amount_display', 
        'payment_for_date', 'status_badge', 'payment_method',
        'payment_date_short'
    ]
    
    list_filter = [
        'status', 'payment_method', 'payment_date', 
        'payment_for_date', 'trader__assigned_zone'
    ]
    
    search_fields = [
        'reference', 'checkout_id', 'transaction_id', 
        'receipt_number', 'trader__trader_id_code',
        'trader__user__full_name', 'trader__user__phone_number'
    ]
    
    readonly_fields = [
        'reference', 'checkout_id', 'transaction_id',
        'payment_date', 'receipt_number'
    ]
    
    fieldsets = (
        ('Payment Information', {
            'fields': ('trader', 'amount', 'payment_for_date', 'payment_method')
        }),
        ('Transaction Details', {
            'fields': ('reference', 'checkout_id', 'transaction_id', 'receipt_number')
        }),
        ('Status', {
            'fields': ('status', 'metadata')
        }),
        ('Timestamps', {
            'fields': ('payment_date',),
            'classes': ('collapse',)
        })
    )
    
    date_hierarchy = 'payment_date'
    list_per_page = 50
    list_select_related = ('trader', 'trader__user')
    
    def trader_info(self, obj):
        """Display trader information with link"""
        url = reverse('admin:core_traderprofile_change', args=[obj.trader.id])
        return format_html(
            '<a href="{}" style="font-weight:bold;">{}</a><br/>'
            '<span style="color:#666;font-size:11px;">{} | {}</span>',
            url,
            obj.trader.trader_id_code,
            obj.trader.user.full_name or obj.trader.user.username,
            obj.trader.user.phone_number
        )
    trader_info.short_description = 'Trader'
    trader_info.admin_order_field = 'trader__trader_id_code'
    
    def amount_display(self, obj):
        """Display amount with currency"""
        return format_html(
            '<span style="font-weight:bold;color:#1A5F7A;">{:,} TZS</span>',
            int(obj.amount)
        )
    amount_display.short_description = 'Amount'
    
    def status_badge(self, obj):
        """Display status with color badge"""
        colors = {
            'pending': '#FFC107',
            'completed': '#28A745',
            'failed': '#DC3545',
            'refunded': '#6C757D'
        }
        color = colors.get(obj.status, '#6C757D')
        status_display = obj.get_status_display()
        return format_html(
            '<span style="background:{};color:white;padding:2px 10px;'
            'border-radius:12px;font-size:11px;font-weight:bold;">{}</span>',
            color, status_display
        )
    status_badge.short_description = 'Status'
    
    def payment_date_short(self, obj):
        """Display payment date in short format"""
        return obj.payment_date.strftime("%d/%m/%Y %H:%M")
    payment_date_short.short_description = 'Payment Date'
    payment_date_short.admin_order_field = 'payment_date'
    
    def get_queryset(self, request):
        """Optimize queryset with select_related"""
        return super().get_queryset(request).select_related('trader__user')
    
    def has_delete_permission(self, request, obj=None):
        """Prevent deletion of completed payments"""
        if obj and obj.status in ['completed']:
            return False
        return super().has_delete_permission(request, obj)
    
    actions = ['mark_as_completed', 'mark_as_failed']
    
    def mark_as_completed(self, request, queryset):
        """Mark selected payments as completed"""
        updated = 0
        for payment in queryset.filter(status='pending'):
            payment.complete()
            updated += 1
        self.message_user(request, f'{updated} payment(s) marked as completed.')
    mark_as_completed.short_description = 'Mark selected as completed'
    
    def mark_as_failed(self, request, queryset):
        """Mark selected payments as failed"""
        updated = queryset.filter(status='pending').update(status='failed')
        self.message_user(request, f'{updated} payment(s) marked as failed.')
    mark_as_failed.short_description = 'Mark selected as failed'


# ============================================
# DIGITAL RECEIPT ADMIN
# ============================================

@admin.register(DigitalReceipt)
class DigitalReceiptAdmin(admin.ModelAdmin):
    """Admin configuration for DigitalReceipt model"""
    
    list_display = [
        'receipt_number', 'trader_info', 'amount_display',
        'payment_method', 'payment_type', 'generated_at_short',
        'qr_code_preview'
    ]
    
    list_filter = [
        'payment_method', 'payment_type', 'status',
        'generated_at', 'emailed', 'sms_sent'
    ]
    
    search_fields = [
        'receipt_number', 'transaction_id', 'checkout_id',
        'trader__trader_id_code', 'trader__user__full_name',
        'trader__user__phone_number'
    ]
    
    readonly_fields = [
        'receipt_number', 'generated_at', 'qr_code_preview'
    ]
    
    fieldsets = (
        ('Receipt Information', {
            'fields': ('receipt_number', 'trader', 'payment', 'amount')
        }),
        ('Payment Details', {
            'fields': ('payment_method', 'payment_type', 'transaction_id', 'checkout_id')
        }),
        ('Status', {
            'fields': ('status', 'payment_date', 'day_number')
        }),
        ('Files', {
            'fields': ('qr_code', 'pdf_file', 'html_template', 'qr_code_preview')
        }),
        ('Notifications', {
            'fields': ('emailed', 'sms_sent')
        }),
        ('Timestamps', {
            'fields': ('generated_at',),
            'classes': ('collapse',)
        })
    )
    
    date_hierarchy = 'generated_at'
    list_per_page = 50
    list_select_related = ('trader', 'trader__user', 'payment')
    
    def trader_info(self, obj):
        """Display trader information"""
        return format_html(
            '{}<br/><span style="color:#666;font-size:11px;">{} | {}</span>',
            obj.trader.trader_id_code,
            obj.trader.user.full_name or obj.trader.user.username,
            obj.trader.user.phone_number
        )
    trader_info.short_description = 'Trader'
    
    def amount_display(self, obj):
        """Display amount with currency"""
        return format_html(
            '<span style="font-weight:bold;color:#1A5F7A;">{:,} TZS</span>',
            int(obj.amount)
        )
    amount_display.short_description = 'Amount'
    
    def generated_at_short(self, obj):
        """Display generation date in short format"""
        return obj.generated_at.strftime("%d/%m/%Y %H:%M")
    generated_at_short.short_description = 'Generated At'
    
    def qr_code_preview(self, obj):
        """Display QR code preview"""
        if obj.qr_code:
            return format_html(
                '<img src="{}" width="80" height="80" style="border:1px solid #ddd;border-radius:4px;"/>',
                obj.qr_code.url
            )
        return '-'
    qr_code_preview.short_description = 'QR Code'
    
    def has_delete_permission(self, request, obj=None):
        """Prevent deletion of receipts"""
        return False


# ============================================
# EXCUSE ADMIN (NEW)
# ============================================

@admin.register(Excuse)
class ExcuseAdmin(admin.ModelAdmin):
    """Admin configuration for Excuse model"""
    
    list_display = [
        'id', 'trader_info', 'excuse_date', 'excuse_type_display',
        'status_badge', 'auto_approved_badge', 'requested_at_short'
    ]
    
    list_filter = [
        'status', 'excuse_type', 'auto_approved',
        'excuse_date', 'requested_at', 'trader__assigned_zone'
    ]
    
    search_fields = [
        'trader__trader_id_code', 'trader__user__full_name',
        'trader__user__phone_number', 'reason', 'rejection_reason'
    ]
    
    readonly_fields = [
        'requested_at', 'created_at', 'updated_at'
    ]
    
    fieldsets = (
        ('Excuse Information', {
            'fields': ('trader', 'excuse_date', 'excuse_type', 'reason')
        }),
        ('Evidence', {
            'fields': ('evidence',)
        }),
        ('Status', {
            'fields': ('status', 'rejection_reason')
        }),
        ('Auto-Approval', {
            'fields': ('auto_approved', 'auto_approval_reason', 'auto_approval_confidence')
        }),
        ('Review', {
            'fields': ('reviewed_by', 'reviewed_at')
        }),
        ('Relationships', {
            'fields': ('appeal',)
        }),
        ('Timestamps', {
            'fields': ('requested_at', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )
    
    date_hierarchy = 'excuse_date'
    list_per_page = 50
    list_select_related = ('trader', 'trader__user', 'reviewed_by')
    
    def trader_info(self, obj):
        """Display trader information with link"""
        url = reverse('admin:core_traderprofile_change', args=[obj.trader.id])
        return format_html(
            '<a href="{}" style="font-weight:bold;">{}</a><br/>'
            '<span style="color:#666;font-size:11px;">{} | {}</span>',
            url,
            obj.trader.trader_id_code,
            obj.trader.user.full_name or obj.trader.user.username,
            obj.trader.user.phone_number
        )
    trader_info.short_description = 'Trader'
    
    def excuse_type_display(self, obj):
        """Display excuse type"""
        return obj.get_excuse_type_display()
    excuse_type_display.short_description = 'Type'
    
    def status_badge(self, obj):
        """Display status with color badge"""
        colors = {
            'pending': '#FFC107',
            'approved': '#28A745',
            'auto_approved': '#17A2B8',
            'rejected': '#DC3545'
        }
        color = colors.get(obj.status, '#6C757D')
        status_display = obj.get_status_display()
        return format_html(
            '<span style="background:{};color:white;padding:2px 10px;'
            'border-radius:12px;font-size:11px;font-weight:bold;">{}</span>',
            color, status_display
        )
    status_badge.short_description = 'Status'
    
    def auto_approved_badge(self, obj):
        """Display auto-approved status"""
        if obj.auto_approved:
            return format_html(
                '<span style="background:#17A2B8;color:white;padding:2px 8px;'
                'border-radius:12px;font-size:10px;">Auto</span>'
            )
        return '-'
    auto_approved_badge.short_description = 'Auto'
    
    def requested_at_short(self, obj):
        """Display request date in short format"""
        return obj.requested_at.strftime("%d/%m/%Y %H:%M")
    requested_at_short.short_description = 'Requested'
    
    def get_queryset(self, request):
        """Optimize queryset with select_related"""
        return super().get_queryset(request).select_related('trader__user', 'reviewed_by')
    
    actions = ['approve_excuses', 'reject_excuses']
    
    def approve_excuses(self, request, queryset):
        """Approve selected excuses"""
        updated = 0
        for excuse in queryset.filter(status='pending'):
            excuse.approve()
            updated += 1
        self.message_user(request, f'{updated} excuse(s) approved.')
    approve_excuses.short_description = 'Approve selected excuses'
    
    def reject_excuses(self, request, queryset):
        """Reject selected excuses"""
        updated = 0
        for excuse in queryset.filter(status='pending'):
            excuse.reject()
            updated += 1
        self.message_user(request, f'{updated} excuse(s) rejected.')
    reject_excuses.short_description = 'Reject selected excuses'


# ============================================
# TRANSACTION LOG ADMIN
# ============================================

@admin.register(TransactionLog)
class TransactionLogAdmin(admin.ModelAdmin):
    """Admin configuration for TransactionLog model"""
    
    list_display = [
        'id', 'transaction_id', 'transaction_type_badge',
        'status_badge', 'created_at_short'
    ]
    
    list_filter = [
        'transaction_type', 'status', 'created_at'
    ]
    
    search_fields = [
        'transaction_id', 'request_data', 'response_data'
    ]
    
    readonly_fields = [
        'transaction_id', 'transaction_type', 'request_data',
        'response_data', 'status', 'error_message', 'created_at'
    ]
    
    fieldsets = (
        ('Transaction Information', {
            'fields': ('transaction_id', 'transaction_type', 'status')
        }),
        ('Data', {
            'fields': ('request_data', 'response_data')
        }),
        ('Error', {
            'fields': ('error_message',)
        }),
        ('Timestamps', {
            'fields': ('created_at',)
        })
    )
    
    date_hierarchy = 'created_at'
    list_per_page = 50
    
    def transaction_type_badge(self, obj):
        """Display transaction type with color badge"""
        colors = {
            'initiate': '#007BFF',
            'confirm': '#28A745',
            'callback': '#FFC107',
            'status': '#6C757D'
        }
        color = colors.get(obj.transaction_type, '#6C757D')
        return format_html(
            '<span style="background:{};color:white;padding:2px 10px;'
            'border-radius:12px;font-size:11px;">{}</span>',
            color, obj.get_transaction_type_display()
        )
    transaction_type_badge.short_description = 'Type'
    
    def status_badge(self, obj):
        """Display status with color badge"""
        colors = {
            'sent': '#17A2B8',
            'completed': '#28A745',
            'failed': '#DC3545',
            'pending': '#FFC107'
        }
        color = colors.get(obj.status, '#6C757D')
        return format_html(
            '<span style="background:{};color:white;padding:2px 10px;'
            'border-radius:12px;font-size:11px;">{}</span>',
            color, obj.status.upper()
        )
    status_badge.short_description = 'Status'
    
    def created_at_short(self, obj):
        """Display created date in short format"""
        return obj.created_at.strftime("%d/%m/%Y %H:%M:%S")
    created_at_short.short_description = 'Created At'
    
    def has_add_permission(self, request):
        """Prevent manual addition of transaction logs"""
        return False
    
    def has_delete_permission(self, request, obj=None):
        """Prevent deletion of transaction logs"""
        return False
    
    def has_change_permission(self, request, obj=None):
        """Prevent modification of transaction logs"""
        return False


# ============================================
# ADMIN SITE CUSTOMIZATION
# ============================================

# Customize admin site header and title
admin.site.site_header = 'DMS Trading Administration'
admin.site.site_title = 'DMS Trading Admin'
admin.site.index_title = 'Digital Micro-Levy System - Trading Management'


# ============================================
# SUMMARY OF ADMIN REGISTRATIONS
# ============================================
"""
ADMIN REGISTRATIONS:

✅ PaymentAdmin - Full CRUD with actions
✅ DigitalReceiptAdmin - View only with preview
✅ ExcuseAdmin - Full CRUD with actions (NEW)
✅ TransactionLogAdmin - Read only

❌ REMOVED (NO DECLARATION):
- DeclarationAdmin
- DailyPaymentRecordAdmin
- PaymentScheduleAdmin
- DeclarationHistoryAdmin
- TraderExcuseAdmin (deprecated)
"""