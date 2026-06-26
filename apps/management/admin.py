from django.contrib import admin
from django.utils.html import format_html
from django.db import ProgrammingError, OperationalError
from django.core.exceptions import ImproperlyConfigured
import logging

from .models import (
    AuditLog, EnforcementList, TraderOverride, SavedReport,
    SystemMetric, NotificationLog, StaffPerformance, SystemAlert,
    Gateway, GatewayLog  # ADDED Gateway models
)

logger = logging.getLogger(__name__)


# ============================================================================
# SAFE REGISTRATION HELPER
# ============================================================================

def safe_register(model, admin_class=None):
    """Safely register a model with admin if the table exists"""
    try:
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


# ============================================================================
# AUDIT LOG ADMIN
# ============================================================================

@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'action_type', 'description', 'ip_address', 'created_at')
    list_filter = ('action_type', 'user_type', 'created_at')
    search_fields = ('user__username', 'user__full_name', 'description')
    readonly_fields = ('created_at',)
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False
    
    def has_delete_permission(self, request, obj=None):
        return False


# ============================================================================
# ENFORCEMENT LIST ADMIN
# ============================================================================

@admin.register(EnforcementList)
class EnforcementListAdmin(admin.ModelAdmin):
    list_display = ('id', 'date', 'trader_count', 'status', 'priority', 'assigned_to', 'auto_generated')
    list_filter = ('status', 'priority', 'auto_generated', 'date')
    search_fields = ('authority__user__full_name', 'notes')
    filter_horizontal = ('traders',)
    
    def trader_count(self, obj):
        return obj.traders.count()
    trader_count.short_description = 'Traders'


# ============================================================================
# TRADER OVERRIDE ADMIN
# ============================================================================

@admin.register(TraderOverride)
class TraderOverrideAdmin(admin.ModelAdmin):
    list_display = ('trader', 'override_type', 'old_value', 'new_value', 'approval_status', 'changed_at')
    list_filter = ('override_type', 'approval_status', 'changed_at')
    search_fields = ('trader__trader_id_code', 'trader__user__full_name', 'reason')
    readonly_fields = ('changed_at', 'approved_at')


# ============================================================================
# SAVED REPORT ADMIN
# ============================================================================

@admin.register(SavedReport)
class SavedReportAdmin(admin.ModelAdmin):
    list_display = ('name', 'report_type', 'generated_by', 'generated_at', 'download_count')
    list_filter = ('report_type', 'file_format', 'generated_at')
    search_fields = ('name', 'generated_by__user__full_name')
    readonly_fields = ('generated_at', 'download_count')


# ============================================================================
# SYSTEM METRIC ADMIN
# ============================================================================

@admin.register(SystemMetric)
class SystemMetricAdmin(admin.ModelAdmin):
    list_display = ('metric_type', 'value', 'recorded_at')
    list_filter = ('metric_type', 'recorded_at')
    readonly_fields = ('recorded_at',)
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False


# ============================================================================
# NOTIFICATION LOG ADMIN
# ============================================================================

@admin.register(NotificationLog)
class NotificationLogAdmin(admin.ModelAdmin):
    list_display = ('id', 'recipient_type', 'recipient_id', 'channel', 'status', 'created_at')
    list_filter = ('channel', 'status', 'created_at')
    search_fields = ('recipient_phone', 'recipient_email', 'message')
    readonly_fields = ('created_at',)
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False


# ============================================================================
# STAFF PERFORMANCE ADMIN
# ============================================================================

@admin.register(StaffPerformance)
class StaffPerformanceAdmin(admin.ModelAdmin):
    list_display = ('staff', 'period_start', 'period_end', 'verifications_completed', 'overall_rating')
    list_filter = ('period_start', 'period_end')
    search_fields = ('staff__full_name',)


# ============================================================================
# SYSTEM ALERT ADMIN
# ============================================================================

@admin.register(SystemAlert)
class SystemAlertAdmin(admin.ModelAdmin):
    list_display = ('title', 'alert_level', 'status', 'created_at')
    list_filter = ('alert_level', 'status', 'created_at')
    search_fields = ('title', 'message')
    readonly_fields = ('created_at', 'acknowledged_at', 'resolved_at')


# ============================================================================
# GATEWAY ADMIN (NEW)
# ============================================================================

@admin.register(Gateway)
class GatewayAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'code', 'gateway_type', 'provider', 'is_active', 'is_default', 'created_at')
    list_filter = ('gateway_type', 'provider', 'is_active', 'is_default', 'created_at')
    search_fields = ('name', 'code', 'provider')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('name', 'code', 'gateway_type', 'provider')
        }),
        ('Configuration', {
            'fields': ('config',),
            'classes': ('wide',),
            'description': 'JSON configuration for the gateway (API URL, keys, etc.)'
        }),
        ('Status', {
            'fields': ('is_active', 'is_default')
        }),
        ('Metadata', {
            'fields': ('created_by', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )
    
    def get_readonly_fields(self, request, obj=None):
        if obj:  # Editing existing object
            return self.readonly_fields + ('code',)
        return self.readonly_fields
    
    def save_model(self, request, obj, form, change):
        if not obj.pk:  # New object
            obj.created_by = request.user.authority_profile if hasattr(request.user, 'authority_profile') else None
        super().save_model(request, obj, form, change)
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('created_by__user')


@admin.register(GatewayLog)
class GatewayLogAdmin(admin.ModelAdmin):
    list_display = ('id', 'gateway', 'endpoint', 'status_code', 'response_time_ms', 'created_at')
    list_filter = ('status_code', 'created_at')
    search_fields = ('gateway__name', 'gateway__code', 'endpoint', 'error_message')
    readonly_fields = ('created_at',)
    
    fieldsets = (
        ('Gateway Info', {
            'fields': ('gateway', 'endpoint')
        }),
        ('Request/Response', {
            'fields': ('request_data', 'response_data')
        }),
        ('Result', {
            'fields': ('status_code', 'response_time_ms', 'error_message')
        }),
        ('Metadata', {
            'fields': ('created_at',)
        })
    )
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False
    
    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('gateway')