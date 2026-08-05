# apps/core/models.py - COMPLETE CLEAN VERSION (No Declaration)

from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone


class User(AbstractUser):
    """Base User Model - All users inherit from this"""
    phone_number = models.CharField(max_length=20, unique=True, null=True, blank=True)
    full_name = models.CharField(max_length=100)
    user_type = models.CharField(max_length=20, choices=[
        ('trader', 'Trader - Small Trader'),
        ('authority', 'Authority - Government Staff'),
        ('admin', 'Admin - System Administrator')
    ], default='trader')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    photo = models.ImageField(upload_to='users/photos/', null=True, blank=True)
    force_password_change = models.BooleanField(default=False)
    
    class Meta:
        db_table = 'users'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.username} - {self.user_type}"


# apps/core/models.py - TraderProfile (COMPLETE FIXED VERSION)

class TraderProfile(models.Model):
    """Trader Profile - UPDATED: Fixed Levy Fields Added"""
    
    BUSINESS_TYPES = [
        ('machiga', 'Machiga (Mobile Vendor)'),
        ('market_stall', 'Market Stall'),
        ('food_vendor', 'Food Vendor'),
        ('other', 'Other')
    ]
    
    PHYSICAL_SETUP = [
        ('makeshift', 'Makeshift/Street'),
        ('market_stall', 'Market Stall'),
        ('permanent', 'Permanent Shop')
    ]
    
    CATEGORIES = [
        ('A', 'Category A (500 TZS/day)'),
        ('B', 'Category B (1000 TZS/day)'),
        ('C', 'Category C (2000 TZS/day)')
    ]
    
    PAYMENT_MODES = [
        ('daily', 'Daily Payment'),
        ('monthly', 'Monthly Payment')
    ]
    
    STATUS = [
        ('active', 'Active'),
        ('suspended', 'Suspended'),
        ('inactive', 'Inactive')
    ]
    
    REGISTRATION_METHODS = [
        ('self', 'Self Enter'),
        ('assisted', 'Assisted by Authority')
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='trader_profile')
    trader_id_code = models.CharField(max_length=20, unique=True)
    business_type = models.CharField(max_length=20, choices=BUSINESS_TYPES)
    physical_setup = models.CharField(max_length=20, choices=PHYSICAL_SETUP)
    
    # ============================================
    # ONE-TIME DECLARATION (Only during registration)
    # ============================================
    estimated_sales = models.DecimalField(max_digits=12, decimal_places=2)
    location = models.CharField(max_length=200)
    
    # ============================================
    # CATEGORY & FIXED LEVY
    # ============================================
    category = models.CharField(max_length=1, choices=CATEGORIES, default='A')
    
    fixed_daily_levy = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        default=0,
        help_text="Fixed daily levy based on category (500/1000/2000 TZS)"
    )
    fixed_monthly_levy = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        default=0,
        help_text="Fixed monthly levy = daily_levy × 30"
    )
    
    # ============================================
    # ✅ NEW: FIXED LEVY STATISTICS
    # ============================================
    total_days_paid = models.IntegerField(
        default=0,
        help_text="Total days trader has paid"
    )
    total_days_excused = models.IntegerField(
        default=0,
        help_text="Total days trader has been excused"
    )
    last_payment_date = models.DateField(
        null=True, 
        blank=True,
        help_text="Last date trader made a payment"
    )
    
    # Current month tracking
    current_month_days_paid = models.IntegerField(
        default=0,
        help_text="Days paid in current month"
    )
    current_month_days_excused = models.IntegerField(
        default=0,
        help_text="Days excused in current month"
    )
    current_month_year = models.IntegerField(
        null=True, 
        blank=True,
        help_text="Year of current month tracking"
    )
    current_month_month = models.IntegerField(
        null=True, 
        blank=True,
        help_text="Month of current month tracking"
    )
    
    # ============================================
    # DEPRECATED FIELDS (Keep for compatibility)
    # ============================================
    missed_days = models.IntegerField(default=0)
    excused_days = models.IntegerField(default=0)
    
    # ============================================
    # PAYMENT MODE
    # ============================================
    payment_mode = models.CharField(max_length=10, choices=PAYMENT_MODES, default='daily')
    
    # ============================================
    # STATUS & REGISTRATION
    # ============================================
    registration_date = models.DateField(auto_now_add=True)
    status = models.CharField(max_length=10, choices=STATUS, default='active')
    receive_reminders = models.BooleanField(default=True)
    registered_by = models.ForeignKey('AuthorityProfile', on_delete=models.SET_NULL, null=True, blank=True)
    registration_method = models.CharField(max_length=10, choices=REGISTRATION_METHODS, default='self')
    reminder_preferences = models.JSONField(default=dict)
    
    assigned_zone = models.CharField(
        max_length=100, 
        null=True, 
        blank=True,
        db_index=True,
        help_text="Zone assigned to this trader based on location"
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'trader_profiles'
        ordering = ['-registration_date']
    
    def __str__(self):
        return f"{self.trader_id_code} - {self.user.full_name}"
    
    def get_current_levy(self):
        """Get current levy based on payment mode"""
        if self.payment_mode == 'daily':
            return self.fixed_daily_levy
        return self.fixed_monthly_levy
    
    def get_levy_display(self):
        """Get formatted levy for display"""
        if self.payment_mode == 'daily':
            return f"{self.fixed_daily_levy:,.0f} TZS/day"
        return f"{self.fixed_monthly_levy:,.0f} TZS/month"
    
    def update_fixed_levy(self):
        """Update fixed levy based on category"""
        levy_map = {'A': 500, 'B': 1000, 'C': 2000}
        daily = levy_map.get(self.category, 500)
        self.fixed_daily_levy = daily
        self.fixed_monthly_levy = daily * 30
        self.save()
    
    def reset_monthly_counter(self):
        """Reset monthly counters if month has changed"""
        today = timezone.now().date()
        if (self.current_month_year != today.year or 
            self.current_month_month != today.month):
            self.current_month_days_paid = 0
            self.current_month_days_excused = 0
            self.current_month_year = today.year
            self.current_month_month = today.month
            self.save()
    
    def get_monthly_completion(self):
        """Get monthly completion percentage"""
        days_in_month = 30
        total_covered = self.current_month_days_paid + self.current_month_days_excused
        return round((total_covered / days_in_month) * 100, 2) if days_in_month > 0 else 0
    
    def get_monthly_status(self):
        """Get monthly payment status"""
        days_in_month = 30
        total_covered = self.current_month_days_paid + self.current_month_days_excused
        
        if self.current_month_days_paid >= days_in_month:
            return 'completed'
        elif total_covered >= days_in_month:
            return 'completed_with_excuses'
        elif self.current_month_days_paid > 0:
            return 'partial'
        else:
            return 'pending'

class AuthorityProfile(models.Model):
    """Authority Staff Profile - Fully Flexible Permissions"""
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='authority_profile')
    employee_id = models.CharField(max_length=50, unique=True)
    full_name = models.CharField(max_length=100)
    
    email = models.EmailField()
    phone_number = models.CharField(max_length=20)
    
    role_title = models.CharField(max_length=100, blank=True)
    department = models.CharField(max_length=100, blank=True)
    permissions = models.JSONField(default=list)
    
    assigned_zone = models.CharField(
        max_length=100, 
        null=True, 
        blank=True,
        db_index=True,
        help_text="Zone assigned to this authority staff"
    )
    
    supervisor_id = models.IntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    last_login_ip = models.GenericIPAddressField(null=True, blank=True)
    last_activity = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'authority_profiles'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.employee_id} - {self.full_name}"
    
    def has_permission(self, permission_id):
        return permission_id in self.permissions
    
    def has_any_permission(self, permission_list):
        return any(p in self.permissions for p in permission_list)
    
    def has_all_permissions(self, permission_list):
        return all(p in self.permissions for p in permission_list)
    
    def get_supervisor(self):
        if self.supervisor_id:
            try:
                return AuthorityProfile.objects.get(id=self.supervisor_id)
            except AuthorityProfile.DoesNotExist:
                return None
        return None


class AdminProfile(models.Model):
    """Admin Profile - System Administrator"""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='admin_profile')
    role = models.CharField(max_length=50, default='system_admin')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'admin_profiles'
    
    def __str__(self):
        return f"Admin: {self.user.username}"


class OTP(models.Model):
    """OTP Model - ONLY for LOGIN and RESET PIN"""
    OTP_TYPES = [
        ('login', 'Login OTP'),
        ('reset_pin', 'Reset PIN OTP')
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='otps')
    otp_code = models.CharField(max_length=6)
    otp_type = models.CharField(max_length=20, choices=OTP_TYPES)
    is_used = models.BooleanField(default=False)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'otps'
        ordering = ['-created_at']
    
    def is_valid(self):
        return not self.is_used and self.expires_at > timezone.now()
    
    def __str__(self):
        return f"OTP for {self.user.username}: {self.otp_code}"


class IDCard(models.Model):
    """ID Card Model - Trader identification card"""
    STATUS = [
        ('active', 'Active'),
        ('expired', 'Expired')
    ]
    
    trader = models.OneToOneField(TraderProfile, on_delete=models.CASCADE, related_name='id_card')
    card_number = models.CharField(max_length=50, unique=True)
    qr_code = models.ImageField(upload_to='id_cards/qr/', null=True, blank=True)
    card_pdf = models.FileField(upload_to='id_cards/pdfs/', null=True, blank=True)
    front_image = models.ImageField(upload_to='id_cards/front/', null=True, blank=True)
    back_image = models.ImageField(upload_to='id_cards/back/', null=True, blank=True)
    
    issue_date = models.DateField(auto_now_add=True)
    expiry_date = models.DateField()
    status = models.CharField(max_length=10, choices=STATUS, default='active')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'id_cards'
    
    def __str__(self):
        return f"ID Card: {self.card_number} - {self.trader.trader_id_code}"


# ============================================
# ZONE WITH LOCATION MAPPING - MAIN ZONE SYSTEM
# ============================================

class Zone(models.Model):
    """
    Zone with location boundaries for trader assignment.
    When a trader registers with a location (street/area), the system 
    automatically identifies which zone they belong to based on covered_areas.
    """
    
    name = models.CharField(
        max_length=100, 
        unique=True,
        help_text="Zone name (e.g., Zone A, Zone B)"
    )
    code = models.CharField(
        max_length=20, 
        unique=True,
        help_text="Zone code (e.g., ZN-A, ZN-B)"
    )
    description = models.TextField(blank=True)
    
    covered_areas = models.JSONField(
        default=list,
        blank=True,
        help_text="List of streets, markets, and areas in this zone for auto-assignment"
    )
    
    region = models.CharField(max_length=100, blank=True)
    district = models.CharField(max_length=100, blank=True)
    shehia_count = models.IntegerField(default=0)
    
    center_lat = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    center_lng = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    boundary_coordinates = models.JSONField(default=dict, blank=True)
    
    supervisor = models.ForeignKey(
        'AuthorityProfile', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='zones_supervised'
    )
    is_active = models.BooleanField(default=True)
    display_order = models.IntegerField(default=0)
    
    trader_count = models.IntegerField(default=0)
    staff_count = models.IntegerField(default=0)
    is_default = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'zones'
        ordering = ['display_order', 'name']
        verbose_name_plural = 'Zones'
    
    def __str__(self):
        return self.name
    
    def get_traders(self):
        return TraderProfile.objects.filter(assigned_zone=self.name)
    
    def get_staff(self):
        return AuthorityProfile.objects.filter(assigned_zone=self.name)
    
    def update_counts(self):
        self.trader_count = self.get_traders().count()
        self.staff_count = self.get_staff().count()
        self.shehia_count = len(self.covered_areas) if self.covered_areas else 0
        self.save(update_fields=['trader_count', 'staff_count', 'shehia_count'])
    
    def is_location_in_zone(self, location):
        if not location or not self.covered_areas:
            return False
        
        location_lower = location.lower().strip()
        for area in self.covered_areas:
            if not area:
                continue
            area_lower = area.lower().strip()
            if area_lower in location_lower or location_lower in area_lower:
                return True
        return False
    
    def save(self, *args, **kwargs):
        if self.is_default:
            Zone.objects.filter(is_default=True).exclude(pk=self.pk).update(is_default=False)
        super().save(*args, **kwargs)


class ZoneAssignmentLog(models.Model):
    """Log of zone assignments for audit and debugging"""
    
    ASSIGNMENT_METHODS = [
        ('auto', 'Automatic - System assigned'),
        ('manual', 'Manual - User assigned'),
        ('bulk', 'Bulk Update - Batch assignment'),
        ('default', 'Default Zone - No match found'),
        ('correction', 'Zone Correction - Supervisor fixed'),
        ('registration', 'Registration - Assigned during signup'),
    ]
    
    trader = models.ForeignKey(TraderProfile, on_delete=models.CASCADE, related_name='zone_assignments')
    old_zone = models.CharField(max_length=100, null=True, blank=True)
    new_zone = models.CharField(max_length=100)
    assigned_by = models.ForeignKey(AuthorityProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='zone_assignments_made')
    assignment_method = models.CharField(max_length=20, choices=ASSIGNMENT_METHODS, default='auto')
    reason = models.TextField(blank=True)
    location_used = models.CharField(max_length=200, null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'zone_assignment_logs'
        ordering = ['-created_at']
        verbose_name_plural = 'Zone Assignment Logs'
    
    def __str__(self):
        trader_info = self.trader.trader_id_code if self.trader else 'Unknown'
        return f"{trader_info} → {self.new_zone} ({self.get_assignment_method_display()})"


# ============================================
# AUTHORITY SETTINGS MODELS - Dynamic Configuration
# ============================================

class LevyCategory(models.Model):
    """Dynamic Levy Categories - Authority can create/edit/delete"""
    code = models.CharField(max_length=1, unique=True)
    name = models.CharField(max_length=50)
    percentage = models.DecimalField(max_digits=5, decimal_places=2, help_text="0.5% to 10%")
    daily_minimum = models.DecimalField(max_digits=10, decimal_places=2, help_text="Minimum daily levy in TZS")
    monthly_minimum = models.DecimalField(max_digits=10, decimal_places=2, editable=False, default=0)
    min_daily_sales = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    max_daily_sales = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    display_order = models.IntegerField(default=0)
    color = models.CharField(max_length=20, default='#1A5F7A')
    created_by = models.ForeignKey(AuthorityProfile, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'levy_categories'
        ordering = ['display_order', 'code']
        verbose_name_plural = 'Levy Categories'
    
    def save(self, *args, **kwargs):
        self.monthly_minimum = self.daily_minimum * 30
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.code} - {self.name} ({self.percentage}%)"


class PenaltyConfig(models.Model):
    """Category-based penalty configuration"""
    PENALTY_TYPES = [('percentage', 'Percentage of Levy'), ('fixed', 'Fixed Amount')]
    
    category = models.OneToOneField(LevyCategory, on_delete=models.CASCADE, related_name='penalty_config')
    penalty_type = models.CharField(max_length=10, choices=PENALTY_TYPES, default='percentage')
    penalty_value = models.DecimalField(max_digits=5, decimal_places=2)
    min_penalty = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    max_penalty = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    updated_by = models.ForeignKey(AuthorityProfile, on_delete=models.SET_NULL, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'penalty_configs'
        verbose_name_plural = 'Penalty Configurations'
    
    def calculate_penalty(self, levy_amount):
        if self.penalty_type == 'percentage':
            penalty = levy_amount * (self.penalty_value / 100)
        else:
            penalty = self.penalty_value
        if self.min_penalty and penalty < self.min_penalty:
            penalty = self.min_penalty
        if self.max_penalty and penalty > self.max_penalty:
            penalty = self.max_penalty
        return round(penalty, 2)
    
    def __str__(self):
        return f"Penalty for Category {self.category.code}: {self.penalty_value}%"


class PaymentMode(models.Model):
    """Dynamic Payment Modes - Authority can create/edit/delete"""
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=50)
    description = models.TextField(blank=True)
    interval_days = models.IntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_default = models.BooleanField(default=False)
    allow_switch = models.BooleanField(default=True)
    display_order = models.IntegerField(default=0)
    created_by = models.ForeignKey(AuthorityProfile, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'payment_modes'
        ordering = ['display_order', 'code']
    
    def calculate_period_amount(self, monthly_levy):
        if self.code == 'daily':
            return monthly_levy / 30
        elif self.code == 'monthly':
            return monthly_levy
        elif self.interval_days:
            return monthly_levy * self.interval_days / 30
        return monthly_levy
    
    def __str__(self):
        return self.name

