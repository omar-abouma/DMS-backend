from django.contrib import admin
from django.utils.html import format_html
from .models import (
    User, TraderProfile, AuthorityProfile, AdminProfile,
    OTP, IDCard, InAppNotification, SystemConfig,
    StaffTask, StaffMessage, StaffActivityLog, StaffZone,
    LevyCategory, PenaltyConfig, PaymentMode, DeclarationSettings
)


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('id', 'username', 'full_name', 'phone_number', 'user_type', 'is_active', 'created_at')
    list_filter = ('user_type', 'is_active', 'created_at')
    search_fields = ('username', 'full_name', 'phone_number', 'email')
    readonly_fields = ('created_at',)
    
    fieldsets = (
        ('Account Information', {
            'fields': ('username', 'password', 'user_type', 'is_active')
        }),
        ('Personal Information', {
            'fields': ('full_name', 'phone_number', 'email', 'photo')
        }),
        ('Security', {
            'fields': ('force_password_change',),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        })
    )


@admin.register(TraderProfile)
class TraderProfileAdmin(admin.ModelAdmin):
    list_display = ('trader_id_code', 'user', 'category', 'payment_mode', 'status', 'registration_date')
    list_filter = ('category', 'payment_mode', 'status', 'registration_method', 'registration_date')
    search_fields = ('trader_id_code', 'user__full_name', 'user__phone_number', 'location')
    readonly_fields = ('trader_id_code', 'registration_date', 'created_at', 'updated_at')
    
    fieldsets = (
        ('Trader Information', {
            'fields': ('user', 'trader_id_code', 'status')
        }),
        ('Business Details', {
            'fields': ('business_type', 'physical_setup', 'estimated_sales', 'location', 'assigned_zone')
        }),
        ('System Configuration', {
            'fields': ('category', 'payment_mode', 'receive_reminders', 'reminder_preferences')
        }),
        ('Registration Details', {
            'fields': ('registration_method', 'registered_by', 'registration_date'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )


@admin.register(AuthorityProfile)
class AuthorityProfileAdmin(admin.ModelAdmin):
    list_display = ('employee_id', 'full_name', 'role_title', 'department', 'assigned_zone', 'is_active', 'created_at')
    list_filter = ('is_active', 'assigned_zone', 'department', 'created_at')
    search_fields = ('employee_id', 'full_name', 'email', 'phone_number')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('user', 'employee_id', 'full_name', 'email', 'phone_number')
        }),
        ('Job Information', {
            'fields': ('role_title', 'department', 'assigned_zone', 'supervisor_id')
        }),
        ('Permissions', {
            'fields': ('permissions',),
            'description': 'Assign permissions from P001 to P020. Hold Ctrl to select multiple.'
        }),
        ('Status', {
            'fields': ('is_active', 'last_login_ip', 'last_activity')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )
    
    filter_horizontal = ()
    
    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        form.base_fields['permissions'].help_text = """
        Available Permissions:<br>
        <strong>Enforcement:</strong> P001 - Verify Payments, P002 - View Enforcement List<br>
        <strong>Configuration:</strong> P003 - Set Levy Rules, P004 - Generate Reports, P005 - Manage Location QR Codes<br>
        <strong>General:</strong> P006 - View Dashboard<br>
        <strong>Customer Service:</strong> P007 - Manage Appeals<br>
        <strong>Trader Management:</strong> P008 - Set Payment Mode, P009 - Override System, P010 - View Audit Logs<br>
        <strong>Registration:</strong> P011 - Manage Traders, P012 - Register Traders, P013 - Print ID Cards<br>
        <strong>Communication:</strong> P014 - Manage News<br>
        <strong>Supervision:</strong> P015 - View Staff Activities, P016 - Assign Tasks<br>
        <strong>Administration:</strong> P017 - Manage Staff, P018 - View All Data, P019 - Export Data, P020 - System Configuration
        """
        return form


@admin.register(AdminProfile)
class AdminProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'created_at')
    search_fields = ('user__username', 'user__full_name')
    readonly_fields = ('created_at',)


@admin.register(OTP)
class OTPAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'otp_code', 'otp_type', 'is_used', 'expires_at', 'created_at')
    list_filter = ('otp_type', 'is_used', 'created_at')
    search_fields = ('user__username', 'user__full_name', 'otp_code')
    readonly_fields = ('created_at',)
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False


@admin.register(IDCard)
class IDCardAdmin(admin.ModelAdmin):
    list_display = ('card_number', 'trader', 'issue_date', 'expiry_date', 'status', 'qr_preview')
    list_filter = ('status', 'issue_date', 'expiry_date')
    search_fields = ('card_number', 'trader__trader_id_code', 'trader__user__full_name')
    readonly_fields = ('card_number', 'issue_date', 'created_at', 'updated_at')
    
    def qr_preview(self, obj):
        if obj.qr_code:
            return format_html('<img src="{}" width="50" height="50" />', obj.qr_code.url)
        return '-'
    qr_preview.short_description = 'QR Code'


@admin.register(InAppNotification)
class InAppNotificationAdmin(admin.ModelAdmin):
    list_display = ('title', 'recipient_type', 'recipient_id', 'notification_type', 'is_read', 'created_at')
    list_filter = ('recipient_type', 'notification_type', 'is_read', 'created_at')
    search_fields = ('title', 'message')
    readonly_fields = ('created_at', 'read_at')
    
    def has_add_permission(self, request):
        return True
    
    def has_change_permission(self, request, obj=None):
        return False


@admin.register(SystemConfig)
class SystemConfigAdmin(admin.ModelAdmin):
    list_display = ('config_key', 'is_active', 'updated_at')
    search_fields = ('config_key', 'description')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('Configuration', {
            'fields': ('config_key', 'config_value', 'description')
        }),
        ('Status', {
            'fields': ('is_active', 'updated_by')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )


@admin.register(StaffTask)
class StaffTaskAdmin(admin.ModelAdmin):
    list_display = ('title', 'assigned_to', 'assigned_by', 'priority', 'status', 'due_date', 'created_at')
    list_filter = ('priority', 'status', 'due_date', 'created_at')
    search_fields = ('title', 'description', 'assigned_to__full_name', 'assigned_by__full_name')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('Task Details', {
            'fields': ('title', 'description', 'attachment')
        }),
        ('Assignment', {
            'fields': ('assigned_to', 'assigned_by')
        }),
        ('Priority & Status', {
            'fields': ('priority', 'status', 'due_date', 'completed_at')
        }),
        ('Notes', {
            'fields': ('notes',),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )


@admin.register(StaffMessage)
class StaffMessageAdmin(admin.ModelAdmin):
    list_display = ('subject', 'sender', 'receiver', 'message_type', 'is_read', 'is_urgent', 'created_at')
    list_filter = ('message_type', 'is_read', 'is_urgent', 'created_at')
    search_fields = ('subject', 'message', 'sender__full_name', 'receiver__full_name')
    readonly_fields = ('created_at',)
    
    fieldsets = (
        ('Message Details', {
            'fields': ('subject', 'message')
        }),
        ('Sender & Receiver', {
            'fields': ('sender', 'receiver', 'receiver_role', 'receiver_zone')
        }),
        ('Type & Status', {
            'fields': ('message_type', 'is_read', 'read_at', 'is_urgent')
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        })
    )


@admin.register(StaffActivityLog)
class StaffActivityLogAdmin(admin.ModelAdmin):
    list_display = ('staff', 'action_type', 'action_description', 'affected_entity', 'created_at')
    list_filter = ('action_type', 'created_at')
    search_fields = ('staff__full_name', 'action_description', 'affected_entity')
    readonly_fields = ('created_at',)
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False
    
    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(StaffZone)
class StaffZoneAdmin(admin.ModelAdmin):
    list_display = ('name', 'code', 'supervisor', 'is_active', 'created_at')
    list_filter = ('is_active', 'created_at')
    search_fields = ('name', 'code', 'description')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('Zone Information', {
            'fields': ('name', 'code', 'description')
        }),
        ('Assignment', {
            'fields': ('supervisor',)
        }),
        ('Status', {
            'fields': ('is_active',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )


# ============================================================================
# AUTHORITY SETTINGS ADMIN REGISTRATIONS
# ============================================================================

@admin.register(LevyCategory)
class LevyCategoryAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'percentage', 'daily_minimum', 'monthly_minimum', 'is_active', 'display_order')
    list_filter = ('is_active', 'display_order')
    search_fields = ('code', 'name', 'description')
    readonly_fields = ('monthly_minimum', 'created_at', 'updated_at')
    
    fieldsets = (
        ('Category Information', {
            'fields': ('code', 'name', 'description', 'color')
        }),
        ('Levy Calculation', {
            'fields': ('percentage', 'daily_minimum', 'monthly_minimum')
        }),
        ('Sales Range', {
            'fields': ('min_daily_sales', 'max_daily_sales')
        }),
        ('Settings', {
            'fields': ('is_active', 'display_order', 'created_by')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )


@admin.register(PenaltyConfig)
class PenaltyConfigAdmin(admin.ModelAdmin):
    list_display = ('category', 'penalty_type', 'penalty_value', 'min_penalty', 'max_penalty', 'is_active')
    list_filter = ('penalty_type', 'is_active')
    search_fields = ('category__code', 'category__name')
    readonly_fields = ('updated_at',)
    
    fieldsets = (
        ('Penalty Configuration', {
            'fields': ('category', 'penalty_type', 'penalty_value')
        }),
        ('Limits', {
            'fields': ('min_penalty', 'max_penalty')
        }),
        ('Status', {
            'fields': ('is_active', 'updated_by')
        }),
        ('Timestamps', {
            'fields': ('updated_at',),
            'classes': ('collapse',)
        })
    )


@admin.register(PaymentMode)
class PaymentModeAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'is_default', 'allow_switch', 'is_active', 'display_order')
    list_filter = ('is_default', 'allow_switch', 'is_active')
    search_fields = ('code', 'name', 'description')
    readonly_fields = ('created_at', 'updated_at')
    
    fieldsets = (
        ('Mode Information', {
            'fields': ('code', 'name', 'description')
        }),
        ('Settings', {
            'fields': ('interval_days', 'is_default', 'allow_switch', 'display_order')
        }),
        ('Status', {
            'fields': ('is_active', 'created_by')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )


@admin.register(DeclarationSettings)
class DeclarationSettingsAdmin(admin.ModelAdmin):
    list_display = ('start_day', 'end_day', 'grace_days', 'allow_late_declaration', 'updated_at')
    readonly_fields = ('updated_at',)
    
    fieldsets = (
        ('Declaration Period', {
            'fields': ('start_day', 'end_day')
        }),
        ('Penalty Rules', {
            'fields': ('grace_days', 'allow_late_declaration')
        }),
        ('Timestamps', {
            'fields': ('updated_by', 'updated_at'),
            'classes': ('collapse',)
        })
    )
    
    def has_add_permission(self, request):
        # Only allow one instance
        if DeclarationSettings.objects.exists():
            return False
        return True