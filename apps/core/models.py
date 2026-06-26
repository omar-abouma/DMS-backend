# apps/core/models.py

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


class TraderProfile(models.Model):
    """Trader Profile - No wallet fields"""
    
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
        ('A', 'Category A (1% / 500 TZS)'),
        ('B', 'Category B (2% / 1000 TZS)'),
        ('C', 'Category C (3% / 2000 TZS)')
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
        ('qr', 'QR Code Scan'),
        ('self', 'Self Enter'),
        ('assisted', 'Assisted by Authority')
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='trader_profile')
    trader_id_code = models.CharField(max_length=20, unique=True)
    business_type = models.CharField(max_length=20, choices=BUSINESS_TYPES)
    physical_setup = models.CharField(max_length=20, choices=PHYSICAL_SETUP)
    estimated_sales = models.DecimalField(max_digits=12, decimal_places=2)
    location = models.CharField(max_length=200)
    category = models.CharField(max_length=1, choices=CATEGORIES, default='A')
    payment_mode = models.CharField(max_length=10, choices=PAYMENT_MODES, default='daily')
    registration_date = models.DateField(auto_now_add=True)
    status = models.CharField(max_length=10, choices=STATUS, default='active')
    receive_reminders = models.BooleanField(default=True)
    registered_by = models.ForeignKey('AuthorityProfile', on_delete=models.SET_NULL, null=True, blank=True)
    registration_method = models.CharField(max_length=10, choices=REGISTRATION_METHODS, default='self')
    reminder_preferences = models.JSONField(default=dict)
    
    # ==== ZONE FIELD ====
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


class AuthorityProfile(models.Model):
    """Authority Staff Profile - Fully Flexible Permissions"""
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='authority_profile')
    employee_id = models.CharField(max_length=50, unique=True)
    full_name = models.CharField(max_length=100)
    email = models.EmailField()
    phone_number = models.CharField(max_length=20, null=True, blank=True)
    role_title = models.CharField(max_length=100, blank=True)
    department = models.CharField(max_length=100, blank=True)
    permissions = models.JSONField(default=list)
    
    # ==== ZONE FIELD ====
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
    
    # ADD THESE TWO NEW FIELDS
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


class InAppNotification(models.Model):
    """In-App Notification Model"""
    NOTIFICATION_TYPES = [
        ('info', 'Information'),
        ('success', 'Success'),
        ('warning', 'Warning'),
        ('error', 'Error')
    ]
    
    RECIPIENT_TYPES = [
        ('trader', 'Trader'),
        ('authority', 'Authority')
    ]
    
    recipient_type = models.CharField(max_length=20, choices=RECIPIENT_TYPES)
    recipient_id = models.IntegerField()
    title = models.CharField(max_length=200)
    message = models.TextField()
    notification_type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES, default='info')
    is_read = models.BooleanField(default=False)
    action_url = models.CharField(max_length=500, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'in_app_notifications'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.title} - {self.recipient_type}:{self.recipient_id}"


class SystemConfig(models.Model):
    """System Configuration - For flexibility"""
    config_key = models.CharField(max_length=100, unique=True)
    config_value = models.JSONField()
    description = models.TextField()
    is_active = models.BooleanField(default=True)
    updated_by = models.ForeignKey(AuthorityProfile, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'system_configs'
    
    def __str__(self):
        return f"{self.config_key}: {self.config_value}"


# ============================================================================
# STAFF COMMUNICATION MODELS
# ============================================================================

class StaffTask(models.Model):
    """Task assigned to authority staff"""
    PRIORITY = [('low', 'Low'), ('medium', 'Medium'), ('high', 'High'), ('urgent', 'Urgent')]
    STATUS = [('pending', 'Pending'), ('in_progress', 'In Progress'), ('completed', 'Completed'), ('cancelled', 'Cancelled'), ('overdue', 'Overdue')]
    
    title = models.CharField(max_length=200)
    description = models.TextField()
    assigned_to = models.ForeignKey(AuthorityProfile, on_delete=models.CASCADE, related_name='assigned_tasks')
    assigned_by = models.ForeignKey(AuthorityProfile, on_delete=models.CASCADE, related_name='created_tasks')
    priority = models.CharField(max_length=10, choices=PRIORITY, default='medium')
    status = models.CharField(max_length=20, choices=STATUS, default='pending')
    due_date = models.DateTimeField()
    completed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    attachment = models.FileField(upload_to='tasks/attachments/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'staff_tasks'
        ordering = ['-priority', 'due_date']
    
    def __str__(self):
        return f"Task: {self.title} - Assigned to {self.assigned_to.full_name}"


class StaffMessage(models.Model):
    """Internal message between authority staff"""
    MESSAGE_TYPES = [('direct', 'Direct Message'), ('group', 'Group Message'), ('broadcast', 'Broadcast'), ('alert', 'Alert')]
    
    sender = models.ForeignKey(AuthorityProfile, on_delete=models.CASCADE, related_name='sent_messages')
    receiver = models.ForeignKey(AuthorityProfile, on_delete=models.CASCADE, null=True, blank=True, related_name='received_messages')
    receiver_role = models.CharField(max_length=50, null=True, blank=True)
    receiver_zone = models.CharField(max_length=100, null=True, blank=True)
    message_type = models.CharField(max_length=20, choices=MESSAGE_TYPES, default='direct')
    subject = models.CharField(max_length=200)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    is_urgent = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'staff_messages'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Message from {self.sender.full_name}: {self.subject}"


class StaffActivityLog(models.Model):
    """Log of all staff activities"""
    ACTION_TYPES = [('login', 'Login'), ('logout', 'Logout'), ('view', 'View'), ('create', 'Create'), ('edit', 'Edit'), ('delete', 'Delete'), ('verify', 'Verify'), ('approve', 'Approve'), ('reject', 'Reject'), ('override', 'Override')]
    
    staff = models.ForeignKey(AuthorityProfile, on_delete=models.CASCADE, related_name='activities')
    action_type = models.CharField(max_length=20, choices=ACTION_TYPES)
    action_description = models.TextField()
    affected_entity = models.CharField(max_length=100, blank=True)
    affected_id = models.IntegerField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'staff_activity_logs'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.staff.full_name} - {self.action_type} - {self.created_at}"


# apps/core/models.py - Replace StaffZone and Zone models

class StaffZone(models.Model):
    """Zones for assigning authority staff and traders (Legacy)"""
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=20, unique=True)
    description = models.TextField(blank=True)
    supervisor = models.ForeignKey(
        AuthorityProfile, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='staff_zones_supervised'  # ← FIXED: Unique related_name
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'staff_zones'
        ordering = ['name']
    
    def __str__(self):
        return self.name


# ============================================================================
# ZONE WITH LOCATION MAPPING - MAIN ZONE SYSTEM
# ============================================================================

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
    description = models.TextField(
        blank=True,
        help_text="Description of the zone area"
    )
    
    # Location coverage - list of streets/areas in this zone
    covered_areas = models.JSONField(
        default=list,
        blank=True,
        help_text="List of streets, markets, and areas in this zone for auto-assignment"
    )
    
    # Region and District mapping (for Unguja)
    region = models.CharField(
        max_length=100, 
        blank=True,
        help_text="Region name (e.g., Mjini Magharibi, Kaskazini Ungunja, Kusini Ungunja)"
    )
    district = models.CharField(
        max_length=100, 
        blank=True,
        help_text="District name (e.g., Magharibi A, Kaskazini A, Kati)"
    )
    shehia_count = models.IntegerField(
        default=0,
        help_text="Number of shehias/areas in this zone"
    )
    
    # Geo-location data (optional - for map visualization)
    center_lat = models.DecimalField(
        max_digits=10, 
        decimal_places=7, 
        null=True, 
        blank=True,
        help_text="Center latitude for map display"
    )
    center_lng = models.DecimalField(
        max_digits=10, 
        decimal_places=7, 
        null=True, 
        blank=True,
        help_text="Center longitude for map display"
    )
    boundary_coordinates = models.JSONField(
        default=dict, 
        blank=True,
        help_text="Polygon coordinates for zone boundary on map"
    )
    
    # Assignment
    supervisor = models.ForeignKey(
        'AuthorityProfile', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='zones_supervised',  # ← FIXED: Unique related_name
        help_text="Supervisor responsible for this zone"
    )
    is_active = models.BooleanField(
        default=True,
        help_text="Whether this zone is active for trader assignment"
    )
    display_order = models.IntegerField(
        default=0,
        help_text="Order for display in dropdowns"
    )
    
    # Statistics (cached for performance)
    trader_count = models.IntegerField(
        default=0,
        help_text="Number of traders in this zone"
    )
    staff_count = models.IntegerField(
        default=0,
        help_text="Number of staff assigned to this zone"
    )
    
    # Is this the default zone for unknown locations?
    is_default = models.BooleanField(
        default=False,
        help_text="If True, this zone is used as default when location doesn't match any zone"
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'zones'
        ordering = ['display_order', 'name']
        verbose_name_plural = 'Zones'
    
    def __str__(self):
        return self.name
    
    def get_traders(self):
        """Get all traders in this zone"""
        return TraderProfile.objects.filter(assigned_zone=self.name)
    
    def get_staff(self):
        """Get all staff assigned to this zone"""
        return AuthorityProfile.objects.filter(assigned_zone=self.name)
    
    def update_counts(self):
        """Update cached counts"""
        self.trader_count = self.get_traders().count()
        self.staff_count = self.get_staff().count()
        self.shehia_count = len(self.covered_areas) if self.covered_areas else 0
        self.save(update_fields=['trader_count', 'staff_count', 'shehia_count'])
    
    def is_location_in_zone(self, location):
        """
        Check if a location belongs to this zone.
        
        Args:
            location (str): The location/street name to check
            
        Returns:
            bool: True if the location matches this zone's covered areas
        """
        if not location or not self.covered_areas:
            return False
        
        location_lower = location.lower().strip()
        for area in self.covered_areas:
            if not area:
                continue
            area_lower = area.lower().strip()
            # Check if area is in location OR location is in area
            if area_lower in location_lower or location_lower in area_lower:
                return True
        return False
    
    def save(self, *args, **kwargs):
        """Override save to ensure only one default zone exists"""
        if self.is_default:
            # If this zone is set as default, remove default from all other zones
            Zone.objects.filter(is_default=True).exclude(pk=self.pk).update(is_default=False)
        super().save(*args, **kwargs)


# ============================================================================
# ZONE ASSIGNMENT LOG
# ============================================================================

# apps/core/models.py - ZoneAssignmentLog (unchanged, but included for completeness)

class ZoneAssignmentLog(models.Model):
    """
    Log of zone assignments for audit and debugging.
    Tracks who changed what zone and when.
    """
    
    ASSIGNMENT_METHODS = [
        ('auto', 'Automatic - System assigned'),
        ('manual', 'Manual - User assigned'),
        ('bulk', 'Bulk Update - Batch assignment'),
        ('default', 'Default Zone - No match found'),
        ('correction', 'Zone Correction - Supervisor fixed'),
        ('registration', 'Registration - Assigned during signup'),
    ]
    
    trader = models.ForeignKey(
        'TraderProfile', 
        on_delete=models.CASCADE, 
        related_name='zone_assignments',
        help_text="Trader whose zone was assigned/changed"
    )
    old_zone = models.CharField(
        max_length=100, 
        null=True, 
        blank=True,
        help_text="Previous zone name"
    )
    new_zone = models.CharField(
        max_length=100,
        help_text="New zone name"
    )
    assigned_by = models.ForeignKey(
        'AuthorityProfile', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='zone_assignments_made',
        help_text="Who performed the assignment (Authority staff)"
    )
    assignment_method = models.CharField(
        max_length=20, 
        choices=ASSIGNMENT_METHODS, 
        default='auto',
        help_text="How the assignment was made"
    )
    reason = models.TextField(
        blank=True,
        help_text="Reason for the assignment/change"
    )
    location_used = models.CharField(
        max_length=200, 
        null=True, 
        blank=True,
        help_text="Location that was used for auto-assignment"
    )
    ip_address = models.GenericIPAddressField(
        null=True, 
        blank=True,
        help_text="IP address of the user who made the change"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'zone_assignment_logs'
        ordering = ['-created_at']
        verbose_name_plural = 'Zone Assignment Logs'
    
    def __str__(self):
        trader_info = self.trader.trader_id_code if self.trader else 'Unknown'
        return f"{trader_info} → {self.new_zone} ({self.get_assignment_method_display()})"


# ============================================================================
# AUTHORITY SETTINGS MODELS - Dynamic Configuration
# ============================================================================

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
    penalty_value = models.DecimalField(max_digits=5, decimal_places=2, help_text="10 for 10% or fixed amount")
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
    interval_days = models.IntegerField(null=True, blank=True, help_text="For custom modes, days between payments")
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
        elif self.code == 'weekly':
            return monthly_levy * 12 / 52
        elif self.code == 'monthly':
            return monthly_levy
        elif self.code == 'quarterly':
            return monthly_levy * 3
        elif self.code == 'yearly':
            return monthly_levy * 12
        elif self.interval_days:
            return monthly_levy * self.interval_days / 30
        return monthly_levy
    
    def __str__(self):
        return self.name


class DeclarationSettings(models.Model):
    """Global declaration settings - Only one instance"""
    start_day = models.IntegerField(default=25)
    end_day = models.IntegerField(default=30)
    grace_days = models.IntegerField(default=5)
    allow_late_declaration = models.BooleanField(default=True)
    updated_by = models.ForeignKey(AuthorityProfile, on_delete=models.SET_NULL, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'declaration_settings'
        verbose_name_plural = 'Declaration Settings'
    
    def save(self, *args, **kwargs):
        if not self.pk and DeclarationSettings.objects.exists():
            raise ValueError("Only one DeclarationSettings instance can exist")
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"Declaration: {self.start_day}-{self.end_day} of month"