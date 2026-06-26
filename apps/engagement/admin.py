from django.contrib import admin
from django.utils.html import format_html
from django.utils import timezone
from django.db import ProgrammingError, OperationalError
from django.core.exceptions import ImproperlyConfigured
import logging

from .models import (
    Appeal, NewsCategory, News, NewsReadStatus,
    LocationQR, QRScanLog, AutoResolveRule,
    AppealResponse, NotificationTemplate
)

logger = logging.getLogger(__name__)


# ============================================================================
# SAFE MODEL REGISTRATION HELPER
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


# ============================================================================
# APPEAL ADMIN
# ============================================================================

@admin.register(Appeal)
class AppealAdmin(admin.ModelAdmin):
    list_display = ('id', 'trader', 'appeal_type', 'status', 'priority', 'auto_resolved', 'submitted_date')
    list_filter = ('appeal_type', 'status', 'priority', 'auto_resolved', 'submitted_date')
    search_fields = ('trader__trader_id_code', 'trader__user__full_name', 'written_reason')
    readonly_fields = ('submitted_date', 'updated_date', 'resolved_date')
    
    fieldsets = (
        ('Appeal Information', {
            'fields': ('trader', 'appeal_type', 'written_reason', 'evidence')
        }),
        ('Status', {
            'fields': ('status', 'priority', 'escalation_level', 'auto_resolved', 'auto_resolve_reason')
        }),
        ('Resolution', {
            'fields': ('resolution', 'admin_notes', 'resolved_by', 'resolved_date')
        }),
        ('Notifications', {
            'fields': ('sms_sent', 'email_sent'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('submitted_date', 'updated_date'),
            'classes': ('collapse',)
        })
    )
    
    actions = ['mark_as_under_review', 'mark_as_resolved', 'mark_as_approved', 'mark_as_rejected']
    
    def mark_as_under_review(self, request, queryset):
        queryset.update(status='under_review')
        self.message_user(request, f"{queryset.count()} appeal(s) marked as Under Review")
    mark_as_under_review.short_description = 'Mark as Under Review'
    
    def mark_as_resolved(self, request, queryset):
        queryset.update(status='resolved', resolved_date=timezone.now())
        self.message_user(request, f"{queryset.count()} appeal(s) marked as Resolved")
    mark_as_resolved.short_description = 'Mark as Resolved'
    
    def mark_as_approved(self, request, queryset):
        queryset.update(status='approved', resolved_date=timezone.now())
        self.message_user(request, f"{queryset.count()} appeal(s) marked as Approved")
    mark_as_approved.short_description = 'Mark as Approved'
    
    def mark_as_rejected(self, request, queryset):
        queryset.update(status='rejected', resolved_date=timezone.now())
        self.message_user(request, f"{queryset.count()} appeal(s) marked as Rejected")
    mark_as_rejected.short_description = 'Mark as Rejected'
    
    def get_queryset(self, request):
        try:
            return super().get_queryset(request).select_related('trader', 'trader__user', 'resolved_by')
        except (ProgrammingError, OperationalError):
            return super().get_queryset(request)


# ============================================================================
# NEWS ADMIN
# ============================================================================

@admin.register(NewsCategory)
class NewsCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'display_order', 'is_active', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('name', 'description')
    ordering = ['display_order', 'name']
    
    fieldsets = (
        ('Category Information', {
            'fields': ('name', 'description', 'icon')
        }),
        ('Display Settings', {
            'fields': ('display_order', 'is_active')
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        })
    )
    readonly_fields = ('created_at',)


@admin.register(News)
class NewsAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'priority', 'is_published', 'published_at', 'view_count', 'image_preview')
    list_filter = ('is_published', 'priority', 'category', 'send_notification', 'created_at')
    search_fields = ('title', 'summary', 'content')
    readonly_fields = ('view_count', 'created_at', 'updated_at', 'notification_sent')
    
    fieldsets = (
        ('News Content', {
            'fields': ('title', 'summary', 'content', 'category', 'image')
        }),
        ('Publication', {
            'fields': ('is_published', 'published_at', 'author', 'priority')
        }),
        ('Scheduling', {
            'fields': ('schedule_publish', 'scheduled_publish_at', 'expiry_date'),
            'classes': ('collapse',)
        }),
        ('Notifications', {
            'fields': ('send_notification', 'notification_sent'),
            'classes': ('collapse',)
        }),
        ('Statistics', {
            'fields': ('view_count', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )
    
    def image_preview(self, obj):
        if obj.image:
            return format_html('<img src="{}" width="50" height="50" style="object-fit:cover;" />', obj.image.url)
        return '-'
    image_preview.short_description = 'Image'
    
    actions = ['publish_selected', 'unpublish_selected', 'send_notification_for_selected']
    
    def publish_selected(self, request, queryset):
        count = queryset.update(is_published=True, published_at=timezone.now())
        self.message_user(request, f"{count} news item(s) published")
    publish_selected.short_description = 'Publish selected news'
    
    def unpublish_selected(self, request, queryset):
        count = queryset.update(is_published=False)
        self.message_user(request, f"{count} news item(s) unpublished")
    unpublish_selected.short_description = 'Unpublish selected news'
    
    def send_notification_for_selected(self, request, queryset):
        from .services import NewsService
        count = 0
        for news in queryset:
            if news.is_published and news.send_notification and not news.notification_sent:
                NewsService.send_news_notifications(news)
                count += 1
        self.message_user(request, f"Notifications sent for {count} news item(s)")
    send_notification_for_selected.short_description = 'Send notifications for selected'
    
    def get_queryset(self, request):
        try:
            return super().get_queryset(request).select_related('category', 'author')
        except (ProgrammingError, OperationalError):
            return super().get_queryset(request)


@admin.register(NewsReadStatus)
class NewsReadStatusAdmin(admin.ModelAdmin):
    list_display = ('news', 'trader', 'read_at')
    list_filter = ('read_at',)
    search_fields = ('news__title', 'trader__trader_id_code')
    readonly_fields = ('read_at',)
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False
    
    def get_queryset(self, request):
        try:
            return super().get_queryset(request).select_related('news', 'trader')
        except (ProgrammingError, OperationalError):
            return super().get_queryset(request)


# ============================================================================
# LOCATION QR ADMIN
# ============================================================================

@admin.register(LocationQR)
class LocationQRAdmin(admin.ModelAdmin):
    list_display = ('location_code', 'location_name', 'levy_category', 'zone', 'is_active', 'scan_count', 'registration_count', 'qr_preview')
    list_filter = ('levy_category', 'is_active', 'zone', 'generated_date')
    search_fields = ('location_code', 'location_name', 'address', 'zone')
    readonly_fields = ('generated_date', 'scan_count', 'registration_count')
    
    fieldsets = (
        ('Location Information', {
            'fields': ('location_code', 'location_name', 'address', 'zone')
        }),
        ('Coordinates', {
            'fields': ('latitude', 'longitude'),
            'classes': ('collapse',)
        }),
        ('QR Settings', {
            'fields': ('levy_category', 'qr_code_image', 'is_active')
        }),
        ('Statistics', {
            'fields': ('scan_count', 'registration_count', 'generated_by', 'generated_date'),
            'classes': ('collapse',)
        })
    )
    
    def qr_preview(self, obj):
        if obj.qr_code_image:
            return format_html('<img src="{}" width="50" height="50" />', obj.qr_code_image.url)
        return '-'
    qr_preview.short_description = 'QR Code'
    
    actions = ['activate_selected', 'deactivate_selected']
    
    def activate_selected(self, request, queryset):
        count = queryset.update(is_active=True)
        self.message_user(request, f"{count} QR code(s) activated")
    activate_selected.short_description = 'Activate selected QR codes'
    
    def deactivate_selected(self, request, queryset):
        count = queryset.update(is_active=False)
        self.message_user(request, f"{count} QR code(s) deactivated")
    deactivate_selected.short_description = 'Deactivate selected QR codes'
    
    def get_queryset(self, request):
        try:
            return super().get_queryset(request).select_related('generated_by')
        except (ProgrammingError, OperationalError):
            return super().get_queryset(request)


@admin.register(QRScanLog)
class QRScanLogAdmin(admin.ModelAdmin):
    list_display = ('qr_code', 'phone_number', 'trader', 'action', 'created_at')
    list_filter = ('action', 'created_at')
    search_fields = ('phone_number', 'qr_code__location_code', 'device_info')
    readonly_fields = ('created_at',)
    
    fieldsets = (
        ('Scan Information', {
            'fields': ('qr_code', 'phone_number', 'trader', 'action')
        }),
        ('Location Data', {
            'fields': ('device_info', 'location_lat', 'location_lng', 'ip_address'),
            'classes': ('collapse',)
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
            return super().get_queryset(request).select_related('qr_code', 'trader')
        except (ProgrammingError, OperationalError):
            return super().get_queryset(request)


# ============================================================================
# AUTO RESOLVE RULES ADMIN (Admin only)
# ============================================================================

@admin.register(AutoResolveRule)
class AutoResolveRuleAdmin(admin.ModelAdmin):
    list_display = ('rule_type', 'description', 'is_active', 'created_at')
    list_filter = ('rule_type', 'is_active', 'created_at')
    search_fields = ('description', 'action_taken')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('Rule Information', {
            'fields': ('rule_type', 'description', 'conditions', 'action_taken')
        }),
        ('Status', {
            'fields': ('is_active', 'created_by')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )


# ============================================================================
# APPEAL RESPONSE ADMIN
# ============================================================================

@admin.register(AppealResponse)
class AppealResponseAdmin(admin.ModelAdmin):
    list_display = ('name', 'appeal_types_display', 'is_active', 'created_at')
    list_filter = ('is_active', 'appeal_types', 'created_at')
    search_fields = ('name', 'content')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('Response Information', {
            'fields': ('name', 'content', 'appeal_types')
        }),
        ('Status', {
            'fields': ('is_active', 'created_by')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )
    
    def appeal_types_display(self, obj):
        type_map = dict(Appeal.APPEAL_TYPES)
        types = [type_map.get(t, t) for t in obj.appeal_types]
        return ", ".join(types)
    appeal_types_display.short_description = 'Appeal Types'


# ============================================================================
# NOTIFICATION TEMPLATE ADMIN
# ============================================================================

@admin.register(NotificationTemplate)
class NotificationTemplateAdmin(admin.ModelAdmin):
    list_display = ('name', 'template_type', 'is_active', 'created_at')
    list_filter = ('template_type', 'is_active', 'created_at')
    search_fields = ('name', 'sms_template', 'email_template')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('Template Information', {
            'fields': ('name', 'template_type')
        }),
        ('SMS Template', {
            'fields': ('sms_template',)
        }),
        ('Email Template', {
            'fields': ('email_subject', 'email_template')
        }),
        ('Status', {
            'fields': ('is_active',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )