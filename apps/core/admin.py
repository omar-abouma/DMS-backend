# apps/core/admin.py - UPDATED (Remove DeclarationSettings)

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils.html import format_html
from .models import (
    User, TraderProfile, AuthorityProfile, AdminProfile,
    OTP, IDCard,
    LevyCategory, PenaltyConfig, PaymentMode,
    Zone, ZoneAssignmentLog
)

# ============================================
# ❌ REMOVED: DeclarationSettings
# ============================================


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    """User Admin - Customized for DMS"""
    list_display = ('username', 'phone_number', 'full_name', 'user_type', 'is_active', 'created_at')
    list_filter = ('user_type', 'is_active', 'created_at')
    search_fields = ('username', 'phone_number', 'email', 'full_name')
    ordering = ('-created_at',)
    
    fieldsets = UserAdmin.fieldsets + (
        ('DMS Custom Fields', {
            'fields': ('phone_number', 'full_name', 'user_type', 'photo', 'force_password_change'),
        }),
    )


@admin.register(TraderProfile)
class TraderProfileAdmin(admin.ModelAdmin):
    """Trader Profile Admin"""
    list_display = ('trader_id_code', 'user', 'category', 'payment_mode', 'status', 'assigned_zone')
    list_filter = ('category', 'payment_mode', 'status', 'registration_method', 'assigned_zone')
    search_fields = ('trader_id_code', 'user__full_name', 'user__phone_number', 'location')
    readonly_fields = ('trader_id_code', 'registration_date', 'created_at', 'updated_at')
    raw_id_fields = ('user', 'registered_by')
    
    fieldsets = (
        ('Trader Information', {
            'fields': ('user', 'trader_id_code', 'business_type', 'physical_setup')
        }),
        ('Sales & Location', {
            'fields': ('estimated_sales', 'location', 'assigned_zone')
        }),
        ('Category & Levy', {
            'fields': ('category', 'fixed_daily_levy', 'fixed_monthly_levy')
        }),
        ('Payment & Status', {
            'fields': ('payment_mode', 'status', 'registration_method', 'registered_by')
        }),
        ('Tracking', {
            'fields': ('missed_days', 'excused_days', 'last_payment_date')
        }),
        ('System', {
            'fields': ('registration_date', 'created_at', 'updated_at')
        }),
    )


@admin.register(AuthorityProfile)
class AuthorityProfileAdmin(admin.ModelAdmin):
    """Authority Profile Admin"""
    list_display = ('employee_id', 'full_name', 'email', 'role_title', 'assigned_zone', 'is_active')
    list_filter = ('is_active', 'role_title', 'department', 'assigned_zone')
    search_fields = ('employee_id', 'full_name', 'email', 'phone_number')
    raw_id_fields = ('user',)
    
    fieldsets = (
        ('Staff Information', {
            'fields': ('user', 'employee_id', 'full_name', 'email', 'phone_number')
        }),
        ('Role & Zone', {
            'fields': ('role_title', 'department', 'assigned_zone', 'supervisor_id')
        }),
        ('Permissions', {
            'fields': ('permissions',)
        }),
        ('Status', {
            'fields': ('is_active', 'last_login_ip', 'last_activity')
        }),
        ('System', {
            'fields': ('created_at', 'updated_at')
        }),
    )


@admin.register(AdminProfile)
class AdminProfileAdmin(admin.ModelAdmin):
    """Admin Profile Admin"""
    list_display = ('user', 'role', 'created_at')
    search_fields = ('user__username', 'user__full_name')
    raw_id_fields = ('user',)


@admin.register(OTP)
class OTPAdmin(admin.ModelAdmin):
    """OTP Admin"""
    list_display = ('user', 'otp_code', 'otp_type', 'is_used', 'expires_at', 'created_at')
    list_filter = ('otp_type', 'is_used')
    search_fields = ('user__username', 'user__phone_number', 'otp_code')
    raw_id_fields = ('user',)


@admin.register(IDCard)
class IDCardAdmin(admin.ModelAdmin):
    """ID Card Admin"""
    list_display = ('card_number', 'trader', 'status', 'issue_date', 'expiry_date')
    list_filter = ('status',)
    search_fields = ('card_number', 'trader__trader_id_code', 'trader__user__full_name')
    raw_id_fields = ('trader',)
    
    def get_photo_url(self, obj):
        if obj.trader.user.photo:
            return format_html('<img src="{}" width="50" height="50" />', obj.trader.user.photo.url)
        return "-"
    get_photo_url.short_description = "Photo"


# ============================================
# ZONE ADMIN
# ============================================

@admin.register(Zone)
class ZoneAdmin(admin.ModelAdmin):
    """Zone Admin"""
    list_display = ('name', 'code', 'region', 'district', 'trader_count', 'staff_count', 'is_active', 'is_default')
    list_filter = ('is_active', 'is_default', 'region', 'district')
    search_fields = ('name', 'code', 'description', 'covered_areas')
    raw_id_fields = ('supervisor',)
    
    fieldsets = (
        ('Zone Information', {
            'fields': ('name', 'code', 'description', 'covered_areas')
        }),
        ('Location', {
            'fields': ('region', 'district', 'shehia_count')
        }),
        ('Geo Data', {
            'fields': ('center_lat', 'center_lng', 'boundary_coordinates')
        }),
        ('Assignment', {
            'fields': ('supervisor', 'is_active', 'display_order', 'is_default')
        }),
        ('Statistics', {
            'fields': ('trader_count', 'staff_count')
        }),
        ('System', {
            'fields': ('created_at', 'updated_at')
        }),
    )
    
    def get_readonly_fields(self, request, obj=None):
        if obj:
            return ('trader_count', 'staff_count', 'created_at', 'updated_at')
        return ()


@admin.register(ZoneAssignmentLog)
class ZoneAssignmentLogAdmin(admin.ModelAdmin):
    """Zone Assignment Log Admin"""
    list_display = ('trader', 'new_zone', 'assignment_method', 'created_at')
    list_filter = ('assignment_method', 'created_at')
    search_fields = ('trader__trader_id_code', 'trader__user__full_name', 'new_zone', 'old_zone')
    raw_id_fields = ('trader', 'assigned_by')
    readonly_fields = ('created_at',)


# ============================================
# LEVY CATEGORY ADMIN
# ============================================

@admin.register(LevyCategory)
class LevyCategoryAdmin(admin.ModelAdmin):
    """Levy Category Admin"""
    list_display = ('code', 'name', 'percentage', 'daily_minimum', 'monthly_minimum', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('code', 'name', 'description')
    raw_id_fields = ('created_by',)


# ============================================
# PENALTY CONFIG ADMIN
# ============================================

@admin.register(PenaltyConfig)
class PenaltyConfigAdmin(admin.ModelAdmin):
    """Penalty Config Admin"""
    list_display = ('category', 'penalty_type', 'penalty_value', 'min_penalty', 'max_penalty', 'is_active')
    list_filter = ('penalty_type', 'is_active')
    search_fields = ('category__code', 'category__name')
    raw_id_fields = ('category', 'updated_by')


# ============================================
# PAYMENT MODE ADMIN
# ============================================

@admin.register(PaymentMode)
class PaymentModeAdmin(admin.ModelAdmin):
    """Payment Mode Admin"""
    list_display = ('code', 'name', 'is_active', 'is_default', 'allow_switch', 'display_order')
    list_filter = ('is_active', 'is_default', 'allow_switch')
    search_fields = ('code', 'name', 'description')
    raw_id_fields = ('created_by',)


# ============================================
# ❌ REMOVED: DeclarationSettings Admin
# ============================================
# @admin.register(DeclarationSettings)  # REMOVED
# class DeclarationSettingsAdmin(admin.ModelAdmin):
#     pass