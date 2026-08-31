# apps/core/serializers.py - COMPLETE WITH BUSINESS SUPPORT

from rest_framework import serializers
from django.contrib.auth.hashers import make_password
from .models import (
    User, TraderProfile, AuthorityProfile, AdminProfile,
    IDCard, OTP,
    LevyCategory, PenaltyConfig, PaymentMode, 
    Zone, ZoneAssignmentLog, TraderBusiness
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
# TRADER BUSINESS SERIALIZERS (NEW)
# =========================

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
    suggested_category = serializers.SerializerMethodField()
    business_description = serializers.SerializerMethodField()
    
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
            # Monthly tracking
            'current_month_days_paid', 'current_month_days_excused',
            'monthly_completion', 'monthly_status',
            # Today's status
            'has_paid_today', 'has_excuse_today', 'is_compliant_today',
            # Helpers
            'suggested_category', 'business_description'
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
    
    def get_suggested_category(self, obj):
        return obj.suggest_category()
    
    def get_business_description(self, obj):
        return obj.get_business_description()


class TraderBusinessCreateSerializer(serializers.Serializer):
    """Serializer for creating a business"""
    business_name = serializers.CharField(max_length=200)
    business_type = serializers.ChoiceField(choices=TraderBusiness.BUSINESS_TYPES)
    physical_setup = serializers.ChoiceField(choices=TraderBusiness.PHYSICAL_SETUP)
    location = serializers.CharField(max_length=200, required=False, allow_blank=True)
    category = serializers.ChoiceField(choices=TraderBusiness.CATEGORIES, required=False)
    estimated_sales = serializers.DecimalField(max_digits=12, decimal_places=2, required=False, default=0)
    payment_mode = serializers.ChoiceField(choices=TraderBusiness.PAYMENT_MODES, required=False, default='daily')
    is_primary = serializers.BooleanField(required=False, default=False)
    
    def validate_business_name(self, value):
        # Check if business name is unique for this trader
        trader_id = self.context.get('trader_id')
        if trader_id and TraderBusiness.objects.filter(
            trader_id=trader_id, 
            business_name__iexact=value
        ).exists():
            raise serializers.ValidationError("You already have a business with this name")
        return value.strip()


class TraderBusinessUpdateSerializer(serializers.Serializer):
    """Serializer for updating a business"""
    business_name = serializers.CharField(max_length=200, required=False)
    business_type = serializers.ChoiceField(choices=TraderBusiness.BUSINESS_TYPES, required=False)
    physical_setup = serializers.ChoiceField(choices=TraderBusiness.PHYSICAL_SETUP, required=False)
    location = serializers.CharField(max_length=200, required=False, allow_blank=True)
    category = serializers.ChoiceField(choices=TraderBusiness.CATEGORIES, required=False)
    estimated_sales = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    payment_mode = serializers.ChoiceField(choices=TraderBusiness.PAYMENT_MODES, required=False)
    status = serializers.ChoiceField(choices=TraderBusiness.STATUS, required=False)
    
    def validate_business_name(self, value):
        if value:
            business_id = self.context.get('business_id')
            trader_id = self.context.get('trader_id')
            if business_id and trader_id:
                existing = TraderBusiness.objects.filter(
                    trader_id=trader_id,
                    business_name__iexact=value
                ).exclude(id=business_id).exists()
                if existing:
                    raise serializers.ValidationError("You already have a business with this name")
        return value


class SetPrimaryBusinessSerializer(serializers.Serializer):
    """Serializer for setting a business as primary"""
    business_id = serializers.IntegerField()


class BusinessPaymentSelectionSerializer(serializers.Serializer):
    """Serializer for selecting businesses to pay"""
    business_ids = serializers.ListField(
        child=serializers.IntegerField(),
        required=False,
        help_text="List of business IDs to pay for. If empty, pay for all active businesses."
    )
    
    def validate_business_ids(self, value):
        if value and len(value) == 0:
            raise serializers.ValidationError("At least one business ID is required")
        return value


# =========================
# TRADER SERIALIZERS - UPDATED
# =========================

class TraderRegisterSerializer(serializers.Serializer):
    """Serializer for trader registration (self registration)
    
    NOTE: PIN is generated by the system, not provided by user
    UPDATED: Now supports business creation during registration
    """
    full_name = serializers.CharField(max_length=100)
    phone_number = serializers.CharField(max_length=20)
    email = serializers.EmailField(required=False, allow_blank=True)
    business_type = serializers.ChoiceField(choices=TraderBusiness.BUSINESS_TYPES)
    physical_setup = serializers.ChoiceField(choices=TraderBusiness.PHYSICAL_SETUP)
    estimated_sales = serializers.DecimalField(max_digits=12, decimal_places=2)
    location = serializers.CharField(max_length=200)
    business_name = serializers.CharField(max_length=200, required=False, allow_blank=True)
    
    def validate_phone_number(self, value):
        if User.objects.filter(phone_number=value).exists():
            raise serializers.ValidationError("Phone number already registered")
        return value
    
    def validate_email(self, value):
        if value and User.objects.filter(email=value).exists():
            raise serializers.ValidationError("Email already registered")
        return value


class TraderAssistedRegisterSerializer(serializers.Serializer):
    """Serializer for assisted registration (by Authority)
    
    NOTE: PIN is generated by the system, not provided by user
    UPDATED: Now supports business creation during registration
    """
    full_name = serializers.CharField(max_length=100)
    phone_number = serializers.CharField(max_length=20)
    email = serializers.EmailField(required=False, allow_blank=True)
    business_type = serializers.ChoiceField(choices=TraderBusiness.BUSINESS_TYPES)
    physical_setup = serializers.ChoiceField(choices=TraderBusiness.PHYSICAL_SETUP)
    estimated_sales = serializers.DecimalField(max_digits=12, decimal_places=2)
    location = serializers.CharField(max_length=200)
    photo = serializers.ImageField(required=False, allow_null=True)
    category = serializers.ChoiceField(choices=TraderBusiness.CATEGORIES, required=False)
    assigned_zone = serializers.CharField(max_length=100, required=False, allow_blank=True)
    business_name = serializers.CharField(max_length=200, required=False, allow_blank=True)
    
    def validate_phone_number(self, value):
        if User.objects.filter(phone_number=value).exists():
            raise serializers.ValidationError("Phone number already registered")
        return value


class TraderProfileSerializer(serializers.ModelSerializer):
    """Trader Profile Serializer - UPDATED with business support"""
    user = UserSerializer(read_only=True)
    full_name = serializers.CharField(source='user.full_name', read_only=True)
    phone_number = serializers.CharField(source='user.phone_number', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    photo = serializers.ImageField(source='user.photo', read_only=True)
    
    # Current levy (smart - handles single or multiple businesses)
    current_levy = serializers.SerializerMethodField()
    levy_display = serializers.SerializerMethodField()
    
    # Business summary
    businesses = serializers.SerializerMethodField()
    business_count = serializers.SerializerMethodField()
    has_multiple_businesses = serializers.SerializerMethodField()
    total_daily_levy = serializers.SerializerMethodField()
    total_monthly_levy = serializers.SerializerMethodField()
    
    class Meta:
        model = TraderProfile
        fields = [
            'id', 'trader_id_code', 'user', 'full_name', 'phone_number', 'email', 'photo',
            'business_type', 'physical_setup', 'estimated_sales', 'location',
            'category', 'payment_mode', 'registration_date', 'status',
            'registration_method', 'assigned_zone', 'created_at', 'updated_at',
            'fixed_daily_levy', 'fixed_monthly_levy',
            'missed_days', 'excused_days', 'last_payment_date',
            'current_levy', 'levy_display',
            # NEW BUSINESS FIELDS
            'businesses', 'business_count', 'has_multiple_businesses',
            'total_daily_levy', 'total_monthly_levy'
        ]
        read_only_fields = [
            'trader_id_code', 'registration_date', 'created_at', 'updated_at',
            'fixed_daily_levy', 'fixed_monthly_levy',
            'missed_days', 'excused_days', 'last_payment_date',
            'businesses', 'business_count', 'has_multiple_businesses',
            'total_daily_levy', 'total_monthly_levy'
        ]
    
    def get_current_levy(self, obj):
        return float(obj.get_current_levy())
    
    def get_levy_display(self, obj):
        return obj.get_levy_display()
    
    def get_businesses(self, obj):
        return TraderBusinessSerializer(obj.get_active_businesses(), many=True).data
    
    def get_business_count(self, obj):
        return obj.get_business_count()
    
    def get_has_multiple_businesses(self, obj):
        return obj.has_multiple_businesses()
    
    def get_total_daily_levy(self, obj):
        return float(obj.get_total_daily_levy())
    
    def get_total_monthly_levy(self, obj):
        return float(obj.get_total_monthly_levy())


class TraderProfileUpdateSerializer(serializers.ModelSerializer):
    """Update Trader Profile - UPDATED with business support"""
    class Meta:
        model = TraderProfile
        fields = [
            'business_type', 'physical_setup', 'estimated_sales', 'location', 
            'receive_reminders', 'payment_mode', 'category'
        ]


class TraderBusinessSummarySerializer(serializers.Serializer):
    """Serializer for trader business summary"""
    total_businesses = serializers.IntegerField()
    active_businesses = serializers.IntegerField()
    total_daily_levy = serializers.DecimalField(max_digits=12, decimal_places=2)
    total_monthly_levy = serializers.DecimalField(max_digits=12, decimal_places=2)
    businesses = TraderBusinessSerializer(many=True)
    has_multiple = serializers.BooleanField()


# =========================
# AUTHORITY STAFF SERIALIZERS
# =========================

class AuthorityProfileSerializer(serializers.ModelSerializer):
    """Authority Profile Serializer - For viewing staff details"""
    user_id = serializers.IntegerField(source='user.id', read_only=True)
    username = serializers.CharField(source='user.username', read_only=True)
    photo_url = serializers.SerializerMethodField()
    
    class Meta:
        model = AuthorityProfile
        fields = [
            'id', 'employee_id', 'user_id', 'username', 'full_name', 'email',
            'phone_number', 'role_title', 'department', 'permissions',
            'assigned_zone', 'supervisor_id', 'is_active', 'last_login_ip',
            'last_activity', 'created_at', 'updated_at', 'photo_url'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'last_login_ip', 'last_activity']
    
    def get_photo_url(self, obj):
        """Get the photo URL from the associated user"""
        if obj.user and obj.user.photo:
            try:
                return obj.user.photo.url
            except Exception:
                return None
        return None


class AuthorityProfileCreateSerializer(serializers.Serializer):
    """Serializer for creating new authority staff (Admin only)
    
    NOTE: Password is generated by the system with "DMS"
    Phone number is now REQUIRED
    """
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    full_name = serializers.CharField(max_length=100)
    employee_id = serializers.CharField(max_length=50)
    phone_number = serializers.CharField(max_length=20)
    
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
    
    def validate_phone_number(self, value):
        if not value:
            raise serializers.ValidationError("Phone number is required")
        if User.objects.filter(phone_number=value).exists():
            raise serializers.ValidationError("Phone number already exists")
        return value


# =========================
# ZONE SERIALIZER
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
            'trader_count', 'staff_count', 'traders_count',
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
# ID CARD SERIALIZER - UPDATED WITH BUSINESS
# =========================

class IDCardSerializer(serializers.ModelSerializer):
    """ID Card Serializer - UPDATED with business info"""
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    phone_number = serializers.CharField(source='trader.user.phone_number', read_only=True)
    location = serializers.CharField(source='trader.location', read_only=True)
    
    # Business info
    businesses = serializers.SerializerMethodField()
    business_count = serializers.SerializerMethodField()
    primary_business = serializers.SerializerMethodField()
    
    class Meta:
        model = IDCard
        fields = [
            'card_number', 'trader_id', 'trader_name', 'phone_number',
            'location', 'category', 'qr_code', 'card_pdf',
            'issue_date', 'expiry_date', 'status',
            # NEW BUSINESS FIELDS
            'businesses', 'business_count', 'primary_business'
        ]
    
    def get_businesses(self, obj):
        from .serializers import TraderBusinessSerializer
        businesses = obj.trader.get_active_businesses()
        return TraderBusinessSerializer(businesses, many=True).data
    
    def get_business_count(self, obj):
        return obj.trader.get_business_count()
    
    def get_primary_business(self, obj):
        primary = obj.trader.get_primary_business()
        if primary:
            from .serializers import TraderBusinessSerializer
            return TraderBusinessSerializer(primary).data
        return None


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


# =========================
# SUMMARY OF NEW SERIALIZERS
# =========================
"""
NEW BUSINESS SERIALIZERS:
- TraderBusinessSerializer - Full business details
- TraderBusinessCreateSerializer - Create new business
- TraderBusinessUpdateSerializer - Update business
- SetPrimaryBusinessSerializer - Set primary business
- BusinessPaymentSelectionSerializer - Select businesses to pay

UPDATED SERIALIZERS:
- TraderRegisterSerializer - Added business_name field
- TraderAssistedRegisterSerializer - Added business_name field
- TraderProfileSerializer - Added businesses, business_count, has_multiple_businesses, total_daily_levy, total_monthly_levy
- IDCardSerializer - Added businesses, business_count, primary_business
"""