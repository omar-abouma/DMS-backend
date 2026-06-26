# apps/core/serializers.py

from rest_framework import serializers
from django.contrib.auth.hashers import make_password
from .models import (
    User, TraderProfile, AuthorityProfile, AdminProfile,
    IDCard, InAppNotification, SystemConfig, OTP,
    StaffTask, StaffMessage, StaffActivityLog, StaffZone,
    LevyCategory, PenaltyConfig, PaymentMode, DeclarationSettings,
    Zone, ZoneAssignmentLog  # ← ADDED Zone and ZoneAssignmentLog
)


# =========================
# USER SERIALIZERS
# =========================

class UserSerializer(serializers.ModelSerializer):
    """User Serializer - Basic user info"""
    class Meta:
        model = User
        fields = ['id', 'username', 'phone_number', 'email', 'full_name', 'user_type', 'is_active', 'photo', 'created_at']
        read_only_fields = ['id', 'created_at']


# =========================
# TRADER SERIALIZERS
# =========================

class TraderRegisterSerializer(serializers.Serializer):
    """Serializer for trader registration (self registration)"""
    full_name = serializers.CharField(max_length=100)
    phone_number = serializers.CharField(max_length=20)
    email = serializers.EmailField(required=False, allow_blank=True)
    business_type = serializers.ChoiceField(choices=TraderProfile.BUSINESS_TYPES)
    physical_setup = serializers.ChoiceField(choices=TraderProfile.PHYSICAL_SETUP)
    estimated_sales = serializers.DecimalField(max_digits=12, decimal_places=2)
    location = serializers.CharField(max_length=200)
    pin = serializers.CharField(max_length=4, write_only=True)
    confirm_pin = serializers.CharField(max_length=4, write_only=True)
    
    def validate(self, data):
        if User.objects.filter(phone_number=data['phone_number']).exists():
            raise serializers.ValidationError({"phone_number": "Phone number already registered"})
        if data.get('email') and User.objects.filter(email=data['email']).exists():
            raise serializers.ValidationError({"email": "Email already registered"})
        if data['pin'] != data['confirm_pin']:
            raise serializers.ValidationError({"pin": "PINs do not match"})
        if len(data['pin']) != 4:
            raise serializers.ValidationError({"pin": "PIN must be 4 digits"})
        return data


class TraderAssistedRegisterSerializer(serializers.Serializer):
    """Serializer for assisted registration (by Authority)"""
    full_name = serializers.CharField(max_length=100)
    phone_number = serializers.CharField(max_length=20)
    email = serializers.EmailField(required=False, allow_blank=True)
    business_type = serializers.ChoiceField(choices=TraderProfile.BUSINESS_TYPES)
    physical_setup = serializers.ChoiceField(choices=TraderProfile.PHYSICAL_SETUP)
    estimated_sales = serializers.DecimalField(max_digits=12, decimal_places=2)
    location = serializers.CharField(max_length=200)
    photo = serializers.ImageField(required=False, allow_null=True)
    category = serializers.ChoiceField(choices=TraderProfile.CATEGORIES, required=False)
    pin = serializers.CharField(max_length=4, write_only=True)
    assigned_zone = serializers.CharField(max_length=100, required=False, allow_blank=True)
    
    def validate_phone_number(self, value):
        if User.objects.filter(phone_number=value).exists():
            raise serializers.ValidationError("Phone number already registered")
        return value
    
    def validate_pin(self, value):
        if len(value) != 4:
            raise serializers.ValidationError("PIN must be 4 digits")
        if not value.isdigit():
            raise serializers.ValidationError("PIN must contain only digits")
        return value


class TraderProfileSerializer(serializers.ModelSerializer):
    """Trader Profile Serializer"""
    user = UserSerializer(read_only=True)
    full_name = serializers.CharField(source='user.full_name', read_only=True)
    phone_number = serializers.CharField(source='user.phone_number', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    photo = serializers.ImageField(source='user.photo', read_only=True)
    
    class Meta:
        model = TraderProfile
        fields = [
            'id', 'trader_id_code', 'user', 'full_name', 'phone_number', 'email', 'photo',
            'business_type', 'physical_setup', 'estimated_sales', 'location',
            'category', 'payment_mode', 'registration_date', 'status',
            'registration_method', 'assigned_zone', 'created_at', 'updated_at'
        ]
        read_only_fields = ['trader_id_code', 'registration_date', 'created_at', 'updated_at']


class TraderProfileUpdateSerializer(serializers.ModelSerializer):
    """Update Trader Profile"""
    class Meta:
        model = TraderProfile
        fields = ['business_type', 'physical_setup', 'estimated_sales', 'location', 
                  'receive_reminders', 'payment_mode', 'category']


# =========================
# AUTHORITY STAFF SERIALIZERS
# =========================

class AuthorityProfileSerializer(serializers.ModelSerializer):
    """Authority Profile Serializer - For viewing staff details"""
    user_id = serializers.IntegerField(source='user.id', read_only=True)
    username = serializers.CharField(source='user.username', read_only=True)
    
    class Meta:
        model = AuthorityProfile
        fields = [
            'id', 'employee_id', 'user_id', 'username', 'full_name', 'email',
            'phone_number', 'role_title', 'department', 'permissions',
            'assigned_zone', 'supervisor_id', 'is_active', 'last_login_ip',
            'last_activity', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'last_login_ip', 'last_activity']


class AuthorityProfileCreateSerializer(serializers.Serializer):
    """Serializer for creating new authority staff (Admin only)"""
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=128, write_only=True)
    email = serializers.EmailField()
    full_name = serializers.CharField(max_length=100)
    employee_id = serializers.CharField(max_length=50)
    phone_number = serializers.CharField(max_length=20, required=False, allow_blank=True)
    role_title = serializers.CharField(max_length=100, required=False, allow_blank=True)
    department = serializers.CharField(max_length=100, required=False, allow_blank=True)
    permissions = serializers.ListField(child=serializers.CharField(), required=False, default=list)
    assigned_zone = serializers.CharField(max_length=100, required=False, allow_blank=True)
    supervisor_id = serializers.IntegerField(required=False, allow_null=True)
    
    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("Username already exists")
        return value
    
    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("Email already exists")
        return value
    
    def validate_employee_id(self, value):
        if AuthorityProfile.objects.filter(employee_id=value).exists():
            raise serializers.ValidationError("Employee ID already exists")
        return value


# =========================
# STAFF TASK SERIALIZERS
# =========================

class StaffTaskSerializer(serializers.ModelSerializer):
    """Staff Task Serializer"""
    assigned_to_name = serializers.CharField(source='assigned_to.full_name', read_only=True)
    assigned_by_name = serializers.CharField(source='assigned_by.full_name', read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = StaffTask
        fields = [
            'id', 'title', 'description', 'assigned_to', 'assigned_to_name',
            'assigned_by', 'assigned_by_name', 'priority', 'priority_display',
            'status', 'status_display', 'due_date', 'completed_at', 'notes',
            'attachment', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'completed_at']


class StaffTaskCreateSerializer(serializers.Serializer):
    """Create new task"""
    title = serializers.CharField(max_length=200)
    description = serializers.CharField()
    assigned_to = serializers.IntegerField()
    priority = serializers.ChoiceField(choices=['low', 'medium', 'high', 'urgent'], required=False, default='medium')
    due_date = serializers.DateTimeField()
    notes = serializers.CharField(required=False, allow_blank=True)
    
    def validate_assigned_to(self, value):
        try:
            AuthorityProfile.objects.get(id=value)
        except AuthorityProfile.DoesNotExist:
            raise serializers.ValidationError("Assigned staff not found")
        return value


# =========================
# STAFF MESSAGE SERIALIZERS
# =========================

class StaffMessageSerializer(serializers.ModelSerializer):
    """Staff Message Serializer"""
    sender_name = serializers.CharField(source='sender.full_name', read_only=True)
    receiver_name = serializers.CharField(source='receiver.full_name', read_only=True, allow_null=True)
    message_type_display = serializers.CharField(source='get_message_type_display', read_only=True)
    
    class Meta:
        model = StaffMessage
        fields = [
            'id', 'sender', 'sender_name', 'receiver', 'receiver_name',
            'receiver_role', 'receiver_zone', 'message_type', 'message_type_display',
            'subject', 'message', 'is_read', 'read_at', 'is_urgent', 'created_at'
        ]
        read_only_fields = ['id', 'created_at', 'read_at']


class StaffMessageCreateSerializer(serializers.Serializer):
    """Send new message"""
    receiver_id = serializers.IntegerField(required=False, allow_null=True)
    receiver_role = serializers.CharField(max_length=100, required=False, allow_blank=True)
    receiver_zone = serializers.CharField(max_length=100, required=False, allow_blank=True)
    message_type = serializers.ChoiceField(choices=['direct', 'group', 'broadcast', 'alert'], required=False, default='direct')
    subject = serializers.CharField(max_length=200)
    message = serializers.CharField()
    is_urgent = serializers.BooleanField(required=False, default=False)
    
    def validate(self, data):
        if not data.get('receiver_id') and not data.get('receiver_role') and not data.get('receiver_zone'):
            raise serializers.ValidationError("Must specify at least one receiver")
        return data


# =========================
# STAFF ACTIVITY LOG SERIALIZER
# =========================

class StaffActivityLogSerializer(serializers.ModelSerializer):
    """Staff Activity Log Serializer"""
    staff_name = serializers.CharField(source='staff.full_name', read_only=True)
    staff_role = serializers.CharField(source='staff.role_title', read_only=True)
    staff_zone = serializers.CharField(source='staff.assigned_zone', read_only=True)
    action_type_display = serializers.CharField(source='get_action_type_display', read_only=True)
    
    class Meta:
        model = StaffActivityLog
        fields = [
            'id', 'staff', 'staff_name', 'staff_role', 'staff_zone',
            'action_type', 'action_type_display', 'action_description',
            'affected_entity', 'affected_id', 'ip_address', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


# =========================
# STAFF ZONE SERIALIZER (Legacy)
# =========================

class StaffZoneSerializer(serializers.ModelSerializer):
    """Staff Zone Serializer"""
    supervisor_name = serializers.CharField(source='supervisor.full_name', read_only=True, allow_null=True)
    
    class Meta:
        model = StaffZone
        fields = ['id', 'name', 'code', 'description', 'supervisor', 'supervisor_name', 'is_active', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


# =========================
# ZONE SERIALIZER (NEW - Main Zone System)
# =========================

class ZoneSerializer(serializers.ModelSerializer):
    """Zone Serializer - Main zone system with location mapping"""
    traders_count = serializers.SerializerMethodField()
    staff_count = serializers.SerializerMethodField()
    supervisor_name = serializers.CharField(source='supervisor.full_name', read_only=True, allow_null=True)
    
    class Meta:
        model = Zone
        fields = [
            'id', 'name', 'code', 'description', 'covered_areas',
            'region', 'district', 'shehia_count',
            'center_lat', 'center_lng', 'boundary_coordinates',
            'supervisor', 'supervisor_name',
            'is_active', 'display_order', 'is_default',
            'trader_count', 'staff_count', 'traders_count', 'staff_count',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'trader_count', 'staff_count', 'shehia_count']
    
    def get_traders_count(self, obj):
        return TraderProfile.objects.filter(assigned_zone=obj.name).count()
    
    def get_staff_count(self, obj):
        return AuthorityProfile.objects.filter(assigned_zone=obj.name).count()
    
    def validate_covered_areas(self, value):
        if not value or len(value) == 0:
            raise serializers.ValidationError("At least one covered area is required")
        return value
    
    def validate_name(self, value):
        if Zone.objects.filter(name=value).exclude(pk=self.instance.pk if self.instance else None).exists():
            raise serializers.ValidationError(f"Zone with name '{value}' already exists")
        return value
    
    def validate_code(self, value):
        if Zone.objects.filter(code=value).exclude(pk=self.instance.pk if self.instance else None).exists():
            raise serializers.ValidationError(f"Zone with code '{value}' already exists")
        return value.upper()


# =========================
# ZONE ASSIGNMENT LOG SERIALIZER
# =========================

class ZoneAssignmentLogSerializer(serializers.ModelSerializer):
    """Zone Assignment Log Serializer"""
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    trader_id_code = serializers.CharField(source='trader.trader_id_code', read_only=True)
    assigned_by_name = serializers.CharField(source='assigned_by.full_name', read_only=True, allow_null=True)
    assignment_method_display = serializers.CharField(source='get_assignment_method_display', read_only=True)
    
    class Meta:
        model = ZoneAssignmentLog
        fields = [
            'id', 'trader', 'trader_name', 'trader_id_code',
            'old_zone', 'new_zone', 'assigned_by', 'assigned_by_name',
            'assignment_method', 'assignment_method_display',
            'reason', 'location_used', 'ip_address', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


# =========================
# LEVY CATEGORY SERIALIZERS
# =========================

class LevyCategorySerializer(serializers.ModelSerializer):
    """Levy Category Serializer"""
    monthly_minimum_display = serializers.SerializerMethodField()
    created_by_name = serializers.CharField(source='created_by.full_name', read_only=True, allow_null=True)
    
    class Meta:
        model = LevyCategory
        fields = [
            'id', 'code', 'name', 'percentage', 'daily_minimum', 'monthly_minimum',
            'monthly_minimum_display', 'min_daily_sales', 'max_daily_sales',
            'description', 'is_active', 'display_order', 'color',
            'created_by', 'created_by_name', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'monthly_minimum', 'created_at', 'updated_at']
    
    def get_monthly_minimum_display(self, obj):
        return f"{int(obj.monthly_minimum):,} TZS"
    
    def validate_code(self, value):
        if len(value) != 1:
            raise serializers.ValidationError("Category code must be a single character")
        return value.upper()
    
    def validate_percentage(self, value):
        if value < 0 or value > 100:
            raise serializers.ValidationError("Percentage must be between 0 and 100")
        return value


class LevyCategoryCreateSerializer(serializers.Serializer):
    """Create new levy category"""
    code = serializers.CharField(max_length=1)
    name = serializers.CharField(max_length=50)
    percentage = serializers.DecimalField(max_digits=5, decimal_places=2)
    daily_minimum = serializers.DecimalField(max_digits=10, decimal_places=2)
    min_daily_sales = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True)
    max_daily_sales = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, allow_null=True)
    description = serializers.CharField(required=False, allow_blank=True)
    display_order = serializers.IntegerField(required=False, default=0)
    color = serializers.CharField(max_length=20, required=False, default='#1A5F7A')
    
    def validate_code(self, value):
        if LevyCategory.objects.filter(code=value.upper()).exists():
            raise serializers.ValidationError(f"Category code '{value}' already exists")
        return value.upper()


# =========================
# PENALTY CONFIG SERIALIZERS
# =========================

class PenaltyConfigSerializer(serializers.ModelSerializer):
    """Penalty Configuration Serializer"""
    category_code = serializers.CharField(source='category.code', read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)
    penalty_type_display = serializers.CharField(source='get_penalty_type_display', read_only=True)
    
    class Meta:
        model = PenaltyConfig
        fields = [
            'id', 'category', 'category_code', 'category_name',
            'penalty_type', 'penalty_type_display', 'penalty_value',
            'min_penalty', 'max_penalty', 'is_active', 'updated_at'
        ]
        read_only_fields = ['id', 'updated_at']


class PenaltyConfigUpdateSerializer(serializers.Serializer):
    """Update penalty configuration"""
    penalty_type = serializers.ChoiceField(choices=['percentage', 'fixed'])
    penalty_value = serializers.DecimalField(max_digits=5, decimal_places=2)
    min_penalty = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, default=0)
    max_penalty = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, allow_null=True)
    
    def validate_penalty_value(self, value):
        if value < 0:
            raise serializers.ValidationError("Penalty value cannot be negative")
        return value


# =========================
# PAYMENT MODE SERIALIZERS
# =========================

class PaymentModeSerializer(serializers.ModelSerializer):
    """Payment Mode Serializer"""
    created_by_name = serializers.CharField(source='created_by.full_name', read_only=True, allow_null=True)
    
    class Meta:
        model = PaymentMode
        fields = [
            'id', 'code', 'name', 'description', 'interval_days',
            'is_active', 'is_default', 'allow_switch', 'display_order',
            'created_by', 'created_by_name', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class PaymentModeCreateSerializer(serializers.Serializer):
    """Create new payment mode"""
    code = serializers.CharField(max_length=20)
    name = serializers.CharField(max_length=50)
    description = serializers.CharField(required=False, allow_blank=True)
    interval_days = serializers.IntegerField(required=False, allow_null=True)
    is_default = serializers.BooleanField(required=False, default=False)
    allow_switch = serializers.BooleanField(required=False, default=True)
    display_order = serializers.IntegerField(required=False, default=0)
    
    def validate_code(self, value):
        if PaymentMode.objects.filter(code=value).exists():
            raise serializers.ValidationError(f"Payment mode code '{value}' already exists")
        return value
    
    def validate_interval_days(self, value):
        if value and value <= 0:
            raise serializers.ValidationError("Interval days must be greater than 0")
        return value


# =========================
# DECLARATION SETTINGS SERIALIZER
# =========================

class DeclarationSettingsSerializer(serializers.ModelSerializer):
    """Declaration Settings Serializer"""
    updated_by_name = serializers.CharField(source='updated_by.full_name', read_only=True, allow_null=True)
    
    class Meta:
        model = DeclarationSettings
        fields = [
            'id', 'start_day', 'end_day', 'grace_days',
            'allow_late_declaration', 'updated_by', 'updated_by_name', 'updated_at'
        ]
        read_only_fields = ['id', 'updated_at']
    
    def validate_start_day(self, value):
        if value < 1 or value > 31:
            raise serializers.ValidationError("Start day must be between 1 and 31")
        return value
    
    def validate_end_day(self, value):
        if value < 1 or value > 31:
            raise serializers.ValidationError("End day must be between 1 and 31")
        return value


# =========================
# AUTHENTICATION SERIALIZERS
# =========================

class LoginSerializer(serializers.Serializer):
    """Login Serializer"""
    identifier = serializers.CharField(help_text="Phone number or email")
    pin = serializers.CharField(max_length=4, write_only=True)


class VerifyOTPSerializer(serializers.Serializer):
    """Verify OTP Serializer"""
    user_id = serializers.IntegerField()
    otp_code = serializers.CharField(max_length=6)
    otp_type = serializers.ChoiceField(choices=['login', 'reset_pin'])


class ResendOTPSerializer(serializers.Serializer):
    """Resend OTP Serializer"""
    user_id = serializers.IntegerField()
    otp_type = serializers.ChoiceField(choices=['login', 'reset_pin'])


class ForgotPinSerializer(serializers.Serializer):
    """Forgot PIN Serializer"""
    identifier = serializers.CharField(help_text="Phone number or email")


class ResetPinSerializer(serializers.Serializer):
    """Reset PIN Serializer"""
    user_id = serializers.IntegerField()
    new_pin = serializers.CharField(max_length=4, write_only=True)
    confirm_pin = serializers.CharField(max_length=4, write_only=True)
    
    def validate(self, data):
        if data['new_pin'] != data['confirm_pin']:
            raise serializers.ValidationError({"new_pin": "PINs do not match"})
        if len(data['new_pin']) != 4:
            raise serializers.ValidationError({"new_pin": "PIN must be 4 digits"})
        if not data['new_pin'].isdigit():
            raise serializers.ValidationError({"new_pin": "PIN must contain only digits"})
        return data


class ChangePasswordSerializer(serializers.Serializer):
    """Change PIN/Password Serializer"""
    current_pin = serializers.CharField(max_length=4, write_only=True)
    new_pin = serializers.CharField(max_length=4, write_only=True)
    confirm_pin = serializers.CharField(max_length=4, write_only=True)
    
    def validate(self, data):
        if data['new_pin'] != data['confirm_pin']:
            raise serializers.ValidationError({"new_pin": "PINs do not match"})
        if len(data['new_pin']) != 4:
            raise serializers.ValidationError({"new_pin": "PIN must be 4 digits"})
        return data


# =========================
# ID CARD SERIALIZER
# =========================

class IDCardSerializer(serializers.ModelSerializer):
    """ID Card Serializer"""
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    category = serializers.CharField(source='trader.category', read_only=True)
    phone_number = serializers.CharField(source='trader.user.phone_number', read_only=True)
    location = serializers.CharField(source='trader.location', read_only=True)
    
    class Meta:
        model = IDCard
        fields = [
            'card_number', 'trader_id', 'trader_name', 'phone_number',
            'location', 'category', 'qr_code', 'card_pdf',
            'issue_date', 'expiry_date', 'status'
        ]


# =========================
# NOTIFICATION SERIALIZERS
# =========================

class InAppNotificationSerializer(serializers.ModelSerializer):
    """In-App Notification Serializer"""
    notification_type_display = serializers.CharField(source='get_notification_type_display', read_only=True)
    
    class Meta:
        model = InAppNotification
        fields = [
            'id', 'title', 'message', 'notification_type', 'notification_type_display',
            'is_read', 'action_url', 'created_at', 'read_at'
        ]
        read_only_fields = ['id', 'created_at', 'read_at']


class MarkNotificationReadSerializer(serializers.Serializer):
    """Mark notification as read"""
    notification_id = serializers.IntegerField()


# =========================
# SYSTEM CONFIG SERIALIZER
# =========================

class SystemConfigSerializer(serializers.ModelSerializer):
    """System Configuration Serializer"""
    class Meta:
        model = SystemConfig
        fields = ['config_key', 'config_value', 'description', 'is_active', 'updated_at']
        read_only_fields = ['updated_at']


# =========================
# ADMIN PROFILE SERIALIZER
# =========================

class AdminProfileSerializer(serializers.ModelSerializer):
    """Admin Profile Serializer"""
    user = UserSerializer(read_only=True)
    
    class Meta:
        model = AdminProfile
        fields = ['id', 'user', 'role', 'created_at']
        read_only_fields = ['id', 'created_at']


# =========================
# PERMISSIONS LIST SERIALIZER
# =========================

class PermissionsListSerializer(serializers.Serializer):
    """List of all available permissions"""
    permissions = serializers.ListField(child=serializers.DictField())