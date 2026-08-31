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


# apps/core/models.py - COMPLETE UPDATED TraderProfile

class TraderProfile(models.Model):
    """
    Trader Profile - UPDATED: Now supports multiple businesses.
    
    BACKWARD COMPATIBLE: Traders with one business work exactly as before.
    NEW FEATURE: Traders can register multiple businesses under one account.
    
    BUSINESS TYPES: Focused on REAL small/micro traders in the market.
    """
    
    # ============================================
    # BUSINESS TYPES - REAL SMALL TRADERS
    # ============================================
    BUSINESS_TYPES = [
        # FOOD & PRODUCE
        ('vegetable_vendor', 'Vegetable Seller (Nyanya, Vitunguu, Pilipili)'),
        ('fruit_vendor', 'Fruit Seller (Matunda)'),
        ('food_vendor', 'Small Food Seller (Maandazi, Vitumbua, Chips)'),
        ('snack_vendor', 'Snacks Seller (Karanga, Biskuti, Pipi)'),
        ('egg_vendor', 'Egg Seller (Mayai)'),
        ('fish_vendor', 'Small Fish Seller'),
        
        # STREET & MOBILE
        ('machiga', 'Machiga / Mobile Street Seller'),
        
        # CLOTHING & ACCESSORIES
        ('second_hand_clothes', 'Second-Hand Clothes Seller (Mitumba)'),
        ('shoes_vendor', 'Shoes / Sandals Seller'),
        
        # BEVERAGES & ENERGY
        ('drinks_vendor', 'Drinks / Juice / Water Seller'),
        ('charcoal_vendor', 'Charcoal / Firewood Seller'),
        
        # OTHER SMALL BUSINESSES
        ('other', 'Other Small Business'),
    ]
    
    # ============================================
    # PHYSICAL SETUP - Small Trader Focused
    # ============================================
    PHYSICAL_SETUP = [
        ('makeshift', 'Makeshift / Street Side'),
        ('market_stall', 'Market Stall (Shared)'),
        ('permanent', 'Permanent Small Shop'),
        ('home_based', 'Home Based Business'),
        ('mobile', 'Mobile / Moving Vendor'),
        ('tent', 'Tent / Canopy (Open Air)')
    ]
    
    # ============================================
    # CATEGORIES - Small Trader Levies
    # ============================================
    CATEGORIES = [
        ('A', 'Category A (500 TZS/day) - Very Small Traders'),
        ('B', 'Category B (1000 TZS/day) - Small Traders'),
        ('C', 'Category C (2000 TZS/day) - Medium Small Traders')
    ]
    
    # ============================================
    # PAYMENT MODES
    # ============================================
    PAYMENT_MODES = [
        ('daily', 'Daily Payment'),
        ('monthly', 'Monthly Payment')
    ]
    
    # ============================================
    # STATUS
    # ============================================
    STATUS = [
        ('active', 'Active'),
        ('suspended', 'Suspended'),
        ('inactive', 'Inactive')
    ]
    
    # ============================================
    # REGISTRATION METHODS
    # ============================================
    REGISTRATION_METHODS = [
        ('self', 'Self Enter'),
        ('assisted', 'Assisted by Authority')
    ]
    
    # ============================================
    # USER RELATIONSHIP
    # ============================================
    user = models.OneToOneField(
        User, 
        on_delete=models.CASCADE, 
        related_name='trader_profile'
    )
    trader_id_code = models.CharField(
        max_length=20, 
        unique=True,
        help_text="Unique identifier for the trader"
    )
    
    # ============================================
    # LEGACY BUSINESS FIELDS (Keep for backward compatibility)
    # These are used when trader has only ONE business
    # For multiple businesses, these are routed to the primary business
    # ============================================
    business_type = models.CharField(
        max_length=30, 
        choices=BUSINESS_TYPES, 
        default='other',
        help_text="Primary business type (legacy - kept for backward compatibility)"
    )
    physical_setup = models.CharField(
        max_length=20, 
        choices=PHYSICAL_SETUP, 
        default='makeshift',
        help_text="Primary physical setup (legacy - kept for backward compatibility)"
    )
    
    # ============================================
    # ONE-TIME DECLARATION (Only during registration)
    # ============================================
    estimated_sales = models.DecimalField(
        max_digits=12, 
        decimal_places=2, 
        default=0,
        help_text="Estimated monthly sales for the primary business"
    )
    location = models.CharField(
        max_length=200, 
        blank=True, 
        default='',
        help_text="Primary business location"
    )
    
    # ============================================
    # CATEGORY & FIXED LEVY (Legacy - Single Business Mode)
    # ============================================
    category = models.CharField(
        max_length=1, 
        choices=CATEGORIES, 
        default='A',
        help_text="Primary business category (legacy - kept for backward compatibility)"
    )
    
    fixed_daily_levy = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        default=0,
        help_text="Fixed daily levy for primary business (legacy - kept for backward compatibility)"
    )
    fixed_monthly_levy = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        default=0,
        help_text="Fixed monthly levy for primary business (legacy - kept for backward compatibility)"
    )
    
    # ============================================
    # LEGACY STATISTICS (Keep for backward compatibility)
    # These represent TOTAL across all businesses
    # ============================================
    total_days_paid = models.IntegerField(
        default=0,
        help_text="Total days trader has paid (across all businesses - legacy)"
    )
    total_days_excused = models.IntegerField(
        default=0,
        help_text="Total days trader has been excused (across all businesses - legacy)"
    )
    last_payment_date = models.DateField(
        null=True, 
        blank=True,
        help_text="Last date trader made a payment (most recent across all businesses)"
    )
    
    # Current month tracking (aggregated across all businesses - legacy)
    current_month_days_paid = models.IntegerField(
        default=0,
        help_text="Days paid in current month (total across all businesses - legacy)"
    )
    current_month_days_excused = models.IntegerField(
        default=0,
        help_text="Days excused in current month (total across all businesses - legacy)"
    )
    current_month_year = models.IntegerField(
        null=True, 
        blank=True,
        help_text="Year of current month tracking (legacy)"
    )
    current_month_month = models.IntegerField(
        null=True, 
        blank=True,
        help_text="Month of current month tracking (legacy)"
    )
    
    # ============================================
    # DEPRECATED FIELDS (Keep for compatibility)
    # ============================================
    missed_days = models.IntegerField(
        default=0,
        help_text="DEPRECATED: Days missed (kept for backward compatibility)"
    )
    excused_days = models.IntegerField(
        default=0,
        help_text="DEPRECATED: Days excused (kept for backward compatibility)"
    )
    
    # ============================================
    # PAYMENT MODE (Global Preference)
    # ============================================
    payment_mode = models.CharField(
        max_length=10, 
        choices=PAYMENT_MODES, 
        default='daily',
        help_text="Global payment preference for the trader"
    )
    
    # ============================================
    # STATUS & REGISTRATION
    # ============================================
    registration_date = models.DateField(
        auto_now_add=True,
        help_text="Date the trader registered"
    )
    status = models.CharField(
        max_length=10, 
        choices=STATUS, 
        default='active',
        help_text="Trader account status"
    )
    receive_reminders = models.BooleanField(
        default=True,
        help_text="Whether the trader receives SMS/email reminders"
    )
    registered_by = models.ForeignKey(
        'AuthorityProfile', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        help_text="Authority staff who registered this trader (if assisted)"
    )
    registration_method = models.CharField(
        max_length=10, 
        choices=REGISTRATION_METHODS, 
        default='self',
        help_text="How the trader registered (self or assisted)"
    )
    reminder_preferences = models.JSONField(
        default=dict,
        help_text="Reminder preferences for the trader"
    )
    
    assigned_zone = models.CharField(
        max_length=100, 
        null=True, 
        blank=True,
        db_index=True,
        help_text="Primary zone assigned to this trader based on location"
    )
    
    photo = models.ImageField(
        upload_to='users/photos/', 
        null=True, 
        blank=True,
        help_text="Trader's profile photo"
    )
    force_password_change = models.BooleanField(
        default=False,
        help_text="Whether the trader must change their password on next login"
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'trader_profiles'
        ordering = ['-registration_date']
    
    def __str__(self):
        return f"{self.trader_id_code} - {self.user.full_name}"
    
    # ============================================
    # BUSINESS TYPE HELPERS - Small Trader Focused
    # ============================================
    
    def get_business_type_display(self):
        """Get human-readable business type name"""
        type_map = {
            'vegetable_vendor': 'Vegetable Seller (Nyanya, Vitunguu, Pilipili)',
            'fruit_vendor': 'Fruit Seller (Matunda)',
            'food_vendor': 'Small Food Seller (Maandazi, Vitumbua, Chips)',
            'snack_vendor': 'Snacks Seller (Karanga, Biskuti, Pipi)',
            'egg_vendor': 'Egg Seller (Mayai)',
            'fish_vendor': 'Small Fish Seller',
            'machiga': 'Machiga / Mobile Street Seller',
            'second_hand_clothes': 'Second-Hand Clothes Seller (Mitumba)',
            'shoes_vendor': 'Shoes / Sandals Seller',
            'drinks_vendor': 'Drinks / Juice / Water Seller',
            'charcoal_vendor': 'Charcoal / Firewood Seller',
            'other': 'Other Small Business'
        }
        return type_map.get(self.business_type, self.business_type)
    
    def get_physical_setup_display(self):
        """Get human-readable physical setup name"""
        setup_map = {
            'makeshift': 'Makeshift / Street Side',
            'market_stall': 'Market Stall (Shared)',
            'permanent': 'Permanent Small Shop',
            'home_based': 'Home Based Business',
            'mobile': 'Mobile / Moving Vendor',
            'tent': 'Tent / Canopy (Open Air)'
        }
        return setup_map.get(self.physical_setup, self.physical_setup)
    
    def get_category_display(self):
        """Get human-readable category name"""
        cat_map = {
            'A': 'Category A (500 TZS/day) - Very Small Traders',
            'B': 'Category B (1000 TZS/day) - Small Traders',
            'C': 'Category C (2000 TZS/day) - Medium Small Traders'
        }
        return cat_map.get(self.category, self.category)
    
    def get_status_display(self):
        """Get human-readable status name"""
        status_map = {
            'active': 'Active - Operating',
            'suspended': 'Suspended - Temporarily Closed',
            'inactive': 'Inactive - Permanently Closed'
        }
        return status_map.get(self.status, self.status)
    
    # ============================================
    # BUSINESS METHODS
    # ============================================
    
    def get_primary_business(self):
        """Get the primary business (or first active business)"""
        primary = self.businesses.filter(is_primary=True, status='active').first()
        if primary:
            return primary
        return self.businesses.filter(status='active').first()
    
    def get_active_businesses(self):
        """Get all active businesses"""
        return self.businesses.filter(status='active')
    
    def has_multiple_businesses(self):
        """Check if trader has more than one active business"""
        return self.get_active_businesses().count() > 1
    
    def get_business_count(self):
        """Get total number of active businesses"""
        return self.get_active_businesses().count()
    
    # ============================================
    # LEVY METHODS (Smart - handles single/multiple)
    # ============================================
    
    def get_current_levy(self):
        """
        Get current levy based on payment mode.
        - Single business: Returns fixed_daily_levy or fixed_monthly_levy
        - Multiple businesses: Returns TOTAL of all business levies
        """
        if self.has_multiple_businesses():
            total_daily = sum(b.fixed_daily_levy for b in self.get_active_businesses())
            if self.payment_mode == 'daily':
                return total_daily
            return total_daily * 30
        else:
            # Single business - use legacy fields
            if self.payment_mode == 'daily':
                return self.fixed_daily_levy
            return self.fixed_monthly_levy
    
    def get_levy_display(self):
        """Get formatted levy for display"""
        amount = self.get_current_levy()
        if self.payment_mode == 'daily':
            return f"{amount:,.0f} TZS/day"
        return f"{amount:,.0f} TZS/month"
    
    def update_fixed_levy(self):
        """
        Update fixed levy based on category.
        For single business: Updates the main fields
        For multiple businesses: Updates the primary business
        """
        if self.has_multiple_businesses():
            primary = self.get_primary_business()
            if primary:
                primary.update_fixed_levy()
        else:
            # Single business - use legacy fields
            levy_map = {'A': 500, 'B': 1000, 'C': 2000}
            daily = levy_map.get(self.category, 500)
            self.fixed_daily_levy = daily
            self.fixed_monthly_levy = daily * 30
            self.save()
    
    def get_total_daily_levy(self):
        """Get total daily levy across all active businesses"""
        if self.has_multiple_businesses():
            return sum(b.fixed_daily_levy for b in self.get_active_businesses())
        return self.fixed_daily_levy
    
    def get_total_monthly_levy(self):
        """Get total monthly levy across all active businesses"""
        if self.has_multiple_businesses():
            return sum(b.fixed_monthly_levy for b in self.get_active_businesses())
        return self.fixed_monthly_levy
    
    # ============================================
    # STATISTICS METHODS (Aggregated across all businesses)
    # ============================================
    
    def get_total_days_paid(self):
        """Get total days paid across all businesses"""
        if self.has_multiple_businesses():
            return sum(b.total_days_paid for b in self.get_active_businesses())
        return self.total_days_paid
    
    def get_total_days_excused(self):
        """Get total days excused across all businesses"""
        if self.has_multiple_businesses():
            return sum(b.total_days_excused for b in self.get_active_businesses())
        return self.total_days_excused
    
    def get_last_payment_date(self):
        """Get most recent payment date across all businesses"""
        if self.has_multiple_businesses():
            dates = [b.last_payment_date for b in self.get_active_businesses() if b.last_payment_date]
            return max(dates) if dates else None
        return self.last_payment_date
    
    # ============================================
    # MONTHLY TRACKING METHODS (Aggregated)
    # ============================================
    
    def reset_monthly_counter(self):
        """
        Reset monthly counters if month has changed.
        For single business: Updates main fields
        For multiple businesses: Updates each business individually
        """
        if self.has_multiple_businesses():
            for business in self.get_active_businesses():
                business.reset_monthly_counter()
        else:
            today = timezone.now().date()
            if (self.current_month_year != today.year or 
                self.current_month_month != today.month):
                self.current_month_days_paid = 0
                self.current_month_days_excused = 0
                self.current_month_year = today.year
                self.current_month_month = today.month
                self.save()
    
    def get_monthly_completion(self):
        """
        Get monthly completion percentage.
        For single business: Same as before
        For multiple businesses: Average of all businesses
        """
        if self.has_multiple_businesses():
            businesses = self.get_active_businesses()
            if not businesses:
                return 0
            total_completion = sum(b.get_monthly_completion() for b in businesses)
            return round(total_completion / len(businesses), 2)
        else:
            days_in_month = 30
            total_covered = self.current_month_days_paid + self.current_month_days_excused
            return round((total_covered / days_in_month) * 100, 2) if days_in_month > 0 else 0
    
    def get_monthly_status(self):
        """
        Get monthly payment status.
        For single business: Same as before
        For multiple businesses: Most restrictive status
        """
        if self.has_multiple_businesses():
            statuses = [b.get_monthly_status() for b in self.get_active_businesses()]
            if 'pending' in statuses:
                return 'pending'
            elif 'partial' in statuses:
                return 'partial'
            elif 'completed_with_excuses' in statuses:
                return 'completed_with_excuses'
            else:
                return 'completed'
        else:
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
    
    # ============================================
    # PAYMENT METHODS (Check per date)
    # ============================================
    
    def has_paid_on_date(self, date):
        """
        Check if trader has paid on a specific date.
        For single business: Uses Payment model
        For multiple businesses: Checks if ALL businesses are paid
        """
        from apps.trading.models import Payment
        
        if self.has_multiple_businesses():
            # Check if ALL businesses are paid
            businesses = self.get_active_businesses()
            for business in businesses:
                if not Payment.objects.filter(
                    business=business,
                    payment_for_date=date,
                    status='completed'
                ).exists():
                    return False
            return True
        else:
            # Single business - use existing logic
            return Payment.objects.filter(
                trader=self,
                payment_for_date=date,
                status='completed'
            ).exists()
    
    def get_payment_status_for_date(self, date):
        """
        Get detailed payment status for a specific date.
        Returns dict with status per business.
        """
        from apps.trading.models import Payment
        
        if self.has_multiple_businesses():
            businesses = self.get_active_businesses()
            statuses = []
            all_paid = True
            any_paid = False
            
            for business in businesses:
                has_paid = Payment.objects.filter(
                    business=business,
                    payment_for_date=date,
                    status='completed'
                ).exists()
                has_excuse = business.has_excuse_on_date(date)
                
                statuses.append({
                    'business_id': business.id,
                    'business_name': business.business_name,
                    'business_type': business.business_type,
                    'business_type_display': business.get_business_type_display(),
                    'category': business.category,
                    'category_display': business.get_category_display(),
                    'daily_levy': float(business.fixed_daily_levy),
                    'has_paid': has_paid,
                    'has_excuse': has_excuse,
                    'is_compliant': has_paid or has_excuse,
                    'status': 'paid' if has_paid else 'excused' if has_excuse else 'pending'
                })
                
                if not has_paid and not has_excuse:
                    all_paid = False
                if has_paid:
                    any_paid = True
            
            return {
                'date': date.isoformat(),
                'business_count': len(statuses),
                'all_compliant': all_paid,
                'any_paid': any_paid,
                'businesses': statuses,
                'total_daily_levy': sum(float(b.fixed_daily_levy) for b in businesses),
                'total_paid_today': sum(float(b.fixed_daily_levy) for b in businesses if b.has_paid_on_date(date)),
                'total_due_today': sum(float(b.fixed_daily_levy) for b in businesses if not b.has_paid_on_date(date) and not b.has_excuse_on_date(date))
            }
        else:
            # Single business
            has_paid = Payment.objects.filter(
                trader=self,
                payment_for_date=date,
                status='completed'
            ).exists()
            
            return {
                'date': date.isoformat(),
                'business_count': 1,
                'all_compliant': has_paid,
                'any_paid': has_paid,
                'businesses': [{
                    'business_id': None,
                    'business_name': f"{self.user.full_name}'s Business",
                    'business_type': self.business_type,
                    'business_type_display': self.get_business_type_display(),
                    'category': self.category,
                    'category_display': self.get_category_display(),
                    'daily_levy': float(self.fixed_daily_levy),
                    'has_paid': has_paid,
                    'has_excuse': False,
                    'is_compliant': has_paid,
                    'status': 'paid' if has_paid else 'pending'
                }],
                'total_daily_levy': float(self.fixed_daily_levy),
                'total_paid_today': float(self.fixed_daily_levy) if has_paid else 0,
                'total_due_today': float(self.fixed_daily_levy) if not has_paid else 0
            }
    
    # ============================================
    # BUSINESS SUMMARY METHODS (For Dashboard)
    # ============================================
    
    def get_business_summary(self):
        """Get summary of all businesses for dashboard display"""
        if self.has_multiple_businesses():
            return [
                {
                    'id': b.id,
                    'name': b.business_name,
                    'business_type': b.business_type,
                    'business_type_display': b.get_business_type_display(),
                    'physical_setup': b.physical_setup,
                    'physical_setup_display': b.get_physical_setup_display(),
                    'category': b.category,
                    'category_display': b.get_category_display(),
                    'daily_levy': float(b.fixed_daily_levy),
                    'monthly_levy': float(b.fixed_monthly_levy),
                    'status': b.status,
                    'status_display': b.get_status_display(),
                    'is_primary': b.is_primary,
                    'days_paid_this_month': b.current_month_days_paid,
                    'days_excused_this_month': b.current_month_days_excused,
                    'completion_rate': b.get_monthly_completion(),
                    'monthly_status': b.get_monthly_status(),
                    'has_paid_today': b.has_paid_on_date(timezone.now().date()),
                    'has_excuse_today': b.has_excuse_on_date(timezone.now().date()),
                    'is_compliant_today': b.is_compliant_on_date(timezone.now().date()),
                    'location': b.location,
                    'assigned_zone': b.assigned_zone,
                    'estimated_sales': float(b.estimated_sales) if b.estimated_sales else 0,
                    'total_days_paid': b.total_days_paid,
                    'total_days_excused': b.total_days_excused,
                    'last_payment_date': b.last_payment_date,
                    'registration_date': b.registration_date,
                    'created_at': b.created_at,
                }
                for b in self.get_active_businesses()
            ]
        else:
            # Single business - use legacy fields
            return [
                {
                    'id': None,
                    'name': f"{self.user.full_name}'s Business",
                    'business_type': self.business_type,
                    'business_type_display': self.get_business_type_display(),
                    'physical_setup': self.physical_setup,
                    'physical_setup_display': self.get_physical_setup_display(),
                    'category': self.category,
                    'category_display': self.get_category_display(),
                    'daily_levy': float(self.fixed_daily_levy),
                    'monthly_levy': float(self.fixed_monthly_levy),
                    'status': self.status,
                    'status_display': self.get_status_display(),
                    'is_primary': True,
                    'days_paid_this_month': self.current_month_days_paid,
                    'days_excused_this_month': self.current_month_days_excused,
                    'completion_rate': self.get_monthly_completion(),
                    'monthly_status': self.get_monthly_status(),
                    'has_paid_today': self.has_paid_on_date(timezone.now().date()),
                    'has_excuse_today': False,  # Not tracked in legacy
                    'is_compliant_today': self.has_paid_on_date(timezone.now().date()),
                    'location': self.location,
                    'assigned_zone': self.assigned_zone,
                    'estimated_sales': float(self.estimated_sales) if self.estimated_sales else 0,
                    'total_days_paid': self.total_days_paid,
                    'total_days_excused': self.total_days_excused,
                    'last_payment_date': self.last_payment_date,
                    'registration_date': self.registration_date,
                    'created_at': self.created_at,
                }
            ]
    
    def get_category_summary(self):
        """Get summary of categories across all businesses"""
        if self.has_multiple_businesses():
            categories = {}
            for business in self.get_active_businesses():
                cat_name = business.get_category_display()
                categories[cat_name] = categories.get(cat_name, 0) + 1
            return categories
        else:
            return {self.get_category_display(): 1}
    
    # ============================================
    # BUSINESS MANAGEMENT METHODS
    # ============================================
    
    def add_business(self, data):
        """
        Add a new business to this trader.
        
        Args:
            data (dict): Business data with keys:
                - business_name: str
                - business_type: str
                - physical_setup: str
                - location: str (optional)
                - category: str (optional)
                - estimated_sales: Decimal (optional)
                - payment_mode: str (optional)
                - is_primary: bool (optional)
                - registered_by: AuthorityProfile (optional)
                - assigned_zone: str (optional)
        
        Returns:
            TraderBusiness: The created business
        """
        from .models import TraderBusiness
        
        # Check if this is the first business
        is_first = not self.get_active_businesses().exists()
        
        # Auto-assign category if not provided
        category = data.get('category')
        if not category:
            from .services import AuthService
            category = AuthService.calculate_category(
                sales_amount=data.get('estimated_sales', self.estimated_sales),
                location=data.get('location', self.location),
                business_type=data.get('business_type', self.business_type),
                physical_setup=data.get('physical_setup', self.physical_setup)
            )
        
        business = TraderBusiness.objects.create(
            trader=self,
            business_name=data['business_name'],
            business_type=data['business_type'],
            physical_setup=data['physical_setup'],
            location=data.get('location', self.location),
            category=category,
            estimated_sales=data.get('estimated_sales', self.estimated_sales),
            payment_mode=data.get('payment_mode', self.payment_mode),
            is_primary=is_first or data.get('is_primary', False),
            registered_by=data.get('registered_by', self.registered_by),
            assigned_zone=data.get('assigned_zone', self.assigned_zone)
        )
        
        # Update levy
        business.update_fixed_levy()
        
        # If this is the first business, set as primary and update legacy fields
        if is_first:
            business.is_primary = True
            business.save()
            
            # Update legacy fields to match
            self.business_type = business.business_type
            self.physical_setup = business.physical_setup
            self.category = business.category
            self.fixed_daily_levy = business.fixed_daily_levy
            self.fixed_monthly_levy = business.fixed_monthly_levy
            self.estimated_sales = business.estimated_sales
            self.location = business.location
            self.assigned_zone = business.assigned_zone
            self.save()
        
        return business
    
    def remove_business(self, business_id):
        """
        Remove (deactivate) a business.
        
        Args:
            business_id (int): ID of the business to remove
        
        Returns:
            TraderBusiness: The deactivated business
        
        Raises:
            ValueError: If trying to remove the last active business
        """
        business = self.businesses.get(id=business_id)
        
        # Don't allow removing the last active business
        if self.get_active_businesses().count() <= 1:
            raise ValueError(
                "Cannot remove the last active business. "
                "Trader must have at least one active business."
            )
        
        business.status = 'inactive'
        business.save()
        
        # If this was the primary business, set another as primary
        if business.is_primary:
            next_business = self.get_active_businesses().first()
            if next_business:
                next_business.is_primary = True
                next_business.save()
        
        return business
    
    def suspend_business(self, business_id):
        """Suspend a business (temporarily closed)"""
        business = self.businesses.get(id=business_id)
        business.suspend()
        
        # If this was the primary business, set another as primary
        if business.is_primary:
            next_business = self.get_active_businesses().first()
            if next_business:
                next_business.is_primary = True
                next_business.save()
        
        return business
    
    def activate_business(self, business_id):
        """Activate a business (reopen)"""
        business = self.businesses.get(id=business_id)
        business.activate()
        return business
    
    # ============================================
    # VALIDATION METHODS
    # ============================================
    
    def validate_business_count(self):
        """Validate that trader has at least one active business"""
        if not self.get_active_businesses().exists():
            raise ValueError(
                f"Trader {self.trader_id_code} must have at least one active business"
            )
        return True
    
    def has_at_least_one_business(self):
        """Check if trader has at least one active business"""
        return self.get_active_businesses().exists()
    
    # ============================================
    # MIGRATION HELPERS
    # ============================================
    
    def migrate_to_business(self):
        """
        Migrate legacy trader data to TraderBusiness model.
        This is used during data migration for existing traders.
        """
        from .models import TraderBusiness
        
        # Skip if business already exists
        if self.businesses.exists():
            return
        
        # Create business from legacy data
        business = TraderBusiness.objects.create(
            trader=self,
            business_name=f"{self.user.full_name}'s Business",
            business_type=self.business_type,
            physical_setup=self.physical_setup,
            location=self.location,
            category=self.category,
            fixed_daily_levy=self.fixed_daily_levy,
            fixed_monthly_levy=self.fixed_monthly_levy,
            payment_mode=self.payment_mode,
            estimated_sales=self.estimated_sales,
            assigned_zone=self.assigned_zone,
            registered_by=self.registered_by,
            is_primary=True,
            status=self.status,
            total_days_paid=self.total_days_paid,
            total_days_excused=self.total_days_excused,
            last_payment_date=self.last_payment_date,
            current_month_days_paid=self.current_month_days_paid,
            current_month_days_excused=self.current_month_days_excused,
            current_month_year=self.current_month_year,
            current_month_month=self.current_month_month,
            created_at=self.created_at,
            updated_at=self.updated_at
        )
        
        return business


class TraderBusiness(models.Model):
    """
    A business owned by a trader. Each trader can have multiple businesses.
    Each business has its own category and levy.
    
    BUSINESS TYPES: Focused on REAL small/micro traders in the market.
    """
    
    # ============================================
    # BUSINESS TYPES - REAL SMALL TRADERS (FINAL)
    # ============================================
    BUSINESS_TYPES = [
        # FOOD & PRODUCE
        ('vegetable_vendor', 'Vegetable Seller (Nyanya, Vitunguu, Pilipili)'),
        ('fruit_vendor', 'Fruit Seller (Matunda)'),
        ('food_vendor', 'Small Food Seller (Maandazi, Vitumbua, Chips)'),
        ('snack_vendor', 'Snacks Seller (Karanga, Biskuti, Pipi)'),
        ('egg_vendor', 'Egg Seller (Mayai)'),
        ('fish_vendor', 'Small Fish Seller'),
        
        # STREET & MOBILE
        ('machiga', 'Machiga / Mobile Street Seller'),
        
        # CLOTHING & ACCESSORIES
        ('second_hand_clothes', 'Second-Hand Clothes Seller (Mitumba)'),
        ('shoes_vendor', 'Shoes / Sandals Seller'),
        
        # BEVERAGES & ENERGY
        ('drinks_vendor', 'Drinks / Juice / Water Seller'),
        ('charcoal_vendor', 'Charcoal / Firewood Seller'),
        
        # OTHER SMALL BUSINESSES
        ('other', 'Other Small Business'),
    ]
    
    # ============================================
    # PHYSICAL SETUP - Small Trader Focused
    # ============================================
    PHYSICAL_SETUP = [
        ('makeshift', 'Makeshift / Street Side'),
        ('market_stall', 'Market Stall (Shared)'),
        ('permanent', 'Permanent Small Shop'),
        ('home_based', 'Home Based Business'),
        ('mobile', 'Mobile / Moving Vendor'),
        ('tent', 'Tent / Canopy (Open Air)')
    ]
    
    # ============================================
    # CATEGORIES - Small Trader Levies
    # ============================================
    CATEGORIES = [
        ('A', 'Category A (500 TZS/day) - Very Small Traders'),
        ('B', 'Category B (1000 TZS/day) - Small Traders'),
        ('C', 'Category C (2000 TZS/day) - Medium Small Traders')
    ]
    
    STATUS = [
        ('active', 'Active'),
        ('suspended', 'Suspended'),
        ('inactive', 'Inactive')
    ]
    
    PAYMENT_MODES = [
        ('daily', 'Daily Payment'),
        ('monthly', 'Monthly Payment')
    ]
    
    # ============================================
    # RELATIONSHIPS
    # ============================================
    trader = models.ForeignKey(
        'TraderProfile',
        on_delete=models.CASCADE,
        related_name='businesses'
    )
    
    # ============================================
    # BUSINESS DETAILS
    # ============================================
    business_name = models.CharField(
        max_length=200,
        help_text="Name of the business (e.g., 'John's Vegetable Stall')"
    )
    business_type = models.CharField(max_length=30, choices=BUSINESS_TYPES)
    physical_setup = models.CharField(max_length=20, choices=PHYSICAL_SETUP)
    
    # ============================================
    # LOCATION
    # ============================================
    location = models.CharField(
        max_length=200,
        help_text="Specific location of the business (street, market name, area)"
    )
    assigned_zone = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        db_index=True,
        help_text="Zone assigned to this business based on location"
    )
    
    # ============================================
    # CATEGORY & FIXED LEVY
    # ============================================
    category = models.CharField(max_length=1, choices=CATEGORIES, default='A')
    
    fixed_daily_levy = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        help_text="Fixed daily levy: A=500, B=1000, C=2000 TZS"
    )
    fixed_monthly_levy = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0,
        help_text="Fixed monthly levy = daily_levy × 30"
    )
    
    # ============================================
    # PAYMENT MODE
    # ============================================
    payment_mode = models.CharField(
        max_length=10, 
        choices=PAYMENT_MODES, 
        default='daily',
        help_text="Daily or Monthly payment preference"
    )
    
    # ============================================
    # STATUS
    # ============================================
    status = models.CharField(
        max_length=10, 
        choices=STATUS, 
        default='active',
        help_text="Active = operating, Suspended = temporarily closed, Inactive = permanently closed"
    )
    is_primary = models.BooleanField(
        default=False,
        help_text="Primary business (main source of income) - shown on ID Card"
    )
    
    # ============================================
    # REGISTRATION
    # ============================================
    registration_date = models.DateField(auto_now_add=True)
    registered_by = models.ForeignKey(
        'AuthorityProfile',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text="Authority staff who registered this business"
    )
    estimated_sales = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        help_text="Estimated monthly sales for this business (used for category assignment)"
    )
    
    # ============================================
    # STATISTICS - PER BUSINESS
    # ============================================
    total_days_paid = models.IntegerField(
        default=0,
        help_text="Total days this business has been paid"
    )
    total_days_excused = models.IntegerField(
        default=0,
        help_text="Total days this business has been excused (closed for valid reason)"
    )
    last_payment_date = models.DateField(
        null=True,
        blank=True,
        help_text="Last date this business received a payment"
    )
    
    # Current month tracking - Per Business
    current_month_days_paid = models.IntegerField(
        default=0,
        help_text="Days paid in current month for this business"
    )
    current_month_days_excused = models.IntegerField(
        default=0,
        help_text="Days excused in current month for this business"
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
    # TIMESTAMPS
    # ============================================
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'trader_businesses'
        ordering = ['-is_primary', 'business_name']
        unique_together = ['trader', 'business_name']
        indexes = [
            models.Index(fields=['trader', 'status']),
            models.Index(fields=['assigned_zone']),
            models.Index(fields=['category']),
            models.Index(fields=['business_type']),
        ]
    
    def __str__(self):
        return f"{self.business_name} - {self.trader.trader_id_code}"
    
    # ============================================
    # LEVY METHODS
    # ============================================
    
    def update_fixed_levy(self):
        """Update fixed levy based on category"""
        levy_map = {'A': 500, 'B': 1000, 'C': 2000}
        daily = levy_map.get(self.category, 500)
        self.fixed_daily_levy = daily
        self.fixed_monthly_levy = daily * 30
        self.save()
    
    def get_daily_levy(self):
        """Get daily levy for this business"""
        return self.fixed_daily_levy
    
    def get_monthly_levy(self):
        """Get monthly levy for this business"""
        return self.fixed_monthly_levy
    
    def get_levy_display(self):
        """Get formatted levy for display"""
        if self.payment_mode == 'daily':
            return f"{self.fixed_daily_levy:,.0f} TZS/day"
        return f"{self.fixed_monthly_levy:,.0f} TZS/month"
    
    # ============================================
    # MONTHLY TRACKING METHODS
    # ============================================
    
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
        """Get monthly completion percentage for this business"""
        days_in_month = 30
        total_covered = self.current_month_days_paid + self.current_month_days_excused
        return round((total_covered / days_in_month) * 100, 2) if days_in_month > 0 else 0
    
    def get_monthly_status(self):
        """Get monthly payment status for this business"""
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
    
    # ============================================
    # PAYMENT METHODS
    # ============================================
    
    def has_paid_on_date(self, date):
        """Check if this business has been paid on a specific date"""
        from apps.trading.models import Payment
        return Payment.objects.filter(
            business=self,
            payment_for_date=date,
            status='completed'
        ).exists()
    
    def get_payments_for_month(self, year, month):
        """Get all payments for this business in a specific month"""
        from apps.trading.models import Payment
        return Payment.objects.filter(
            business=self,
            status='completed',
            payment_for_date__year=year,
            payment_for_date__month=month
        )
    
    def get_total_paid_for_month(self, year, month):
        """Get total amount paid for this business in a specific month"""
        payments = self.get_payments_for_month(year, month)
        return payments.aggregate(total=models.Sum('amount'))['total'] or 0
    
    # ============================================
    # EXCUSE METHODS
    # ============================================
    
    def has_excuse_on_date(self, date):
        """Check if this business has an excuse on a specific date"""
        from apps.trading.models import Excuse
        return Excuse.objects.filter(
            business=self,
            excuse_date=date,
            status__in=['approved', 'auto_approved']
        ).exists()
    
    def is_compliant_on_date(self, date):
        """Check if this business is compliant (paid OR excused) on a date"""
        return self.has_paid_on_date(date) or self.has_excuse_on_date(date)
    
    # ============================================
    # STATUS METHODS
    # ============================================
    
    def is_active_business(self):
        """Check if this business is active"""
        return self.status == 'active'
    
    def activate(self):
        """Activate this business (reopen)"""
        self.status = 'active'
        self.save()
    
    def suspend(self):
        """Suspend this business (temporarily closed)"""
        self.status = 'suspended'
        self.save()
    
    def deactivate(self):
        """Deactivate this business (permanently closed)"""
        self.status = 'inactive'
        self.save()
    
    # ============================================
    # PRIMARY BUSINESS METHODS
    # ============================================
    
    def set_as_primary(self):
        """Set this business as the primary business"""
        self.trader.businesses.filter(is_primary=True).exclude(id=self.id).update(is_primary=False)
        self.is_primary = True
        self.save()
    
    @classmethod
    def get_primary_business(cls, trader):
        """Get the primary business for a trader"""
        return trader.businesses.filter(is_primary=True, status='active').first()
    
    @classmethod
    def get_active_businesses(cls, trader):
        """Get all active businesses for a trader"""
        return trader.businesses.filter(status='active')
    
    @classmethod
    def get_total_daily_levy(cls, trader):
        """Get total daily levy for all active businesses"""
        return sum(b.fixed_daily_levy for b in cls.get_active_businesses(trader))
    
    @classmethod
    def get_total_monthly_levy(cls, trader):
        """Get total monthly levy for all active businesses"""
        return sum(b.fixed_monthly_levy for b in cls.get_active_businesses(trader))
    
    # ============================================
    # BUSINESS TYPE HELPERS
    # ============================================
    
    def is_food_business(self):
        """Check if this is a food-related business"""
        food_types = ['vegetable_vendor', 'fruit_vendor', 'food_vendor', 
                      'snack_vendor', 'egg_vendor', 'fish_vendor']
        return self.business_type in food_types
    
    def is_mobile_business(self):
        """Check if this is a mobile business (Machiga, Mobile)"""
        return self.business_type in ['machiga'] or self.physical_setup == 'mobile'
    
    def is_street_business(self):
        """Check if this is a street-based business"""
        return self.physical_setup in ['makeshift', 'tent', 'mobile']
    
    def is_market_business(self):
        """Check if this is a market-based business"""
        return self.physical_setup == 'market_stall'
    
    def get_business_description(self):
        """Get a human-readable description of the business"""
        type_display = self.get_business_type_display()
        setup_display = self.get_physical_setup_display()
        return f"{type_display} ({setup_display})"
    
    # ============================================
    # CATEGORY SUGGESTION BASED ON BUSINESS TYPE
    # ============================================
    
    def suggest_category(self):
        """
        Suggest a category based on business type.
        This helps authority staff when registering.
        """
        category_map = {
            # Very Small (Category A - 500 TZS)
            'vegetable_vendor': 'A',
            'fruit_vendor': 'A',
            'snack_vendor': 'A',
            'egg_vendor': 'A',
            'machiga': 'A',
            
            # Small (Category B - 1000 TZS)
            'food_vendor': 'B',
            'fish_vendor': 'B',
            'second_hand_clothes': 'B',
            'shoes_vendor': 'B',
            'drinks_vendor': 'B',
            
            # Medium Small (Category C - 2000 TZS)
            'charcoal_vendor': 'C',
            'other': 'B',  # Default to B for unknown
        }
        return category_map.get(self.business_type, 'B')
    
    # ============================================
    # DISPLAY HELPERS
    # ============================================
    
    def get_category_display(self):
        cat_map = {
            'A': 'Category A (500 TZS/day) - Very Small Traders',
            'B': 'Category B (1000 TZS/day) - Small Traders',
            'C': 'Category C (2000 TZS/day) - Medium Small Traders'
        }
        return cat_map.get(self.category, self.category)
    
    def get_business_type_display(self):
        """Get human-readable business type name"""
        type_map = {
            'vegetable_vendor': 'Vegetable Seller (Nyanya, Vitunguu, Pilipili)',
            'fruit_vendor': 'Fruit Seller (Matunda)',
            'food_vendor': 'Small Food Seller (Maandazi, Vitumbua, Chips)',
            'snack_vendor': 'Snacks Seller (Karanga, Biskuti, Pipi)',
            'egg_vendor': 'Egg Seller (Mayai)',
            'fish_vendor': 'Small Fish Seller',
            'machiga': 'Machiga / Mobile Street Seller',
            'second_hand_clothes': 'Second-Hand Clothes Seller (Mitumba)',
            'shoes_vendor': 'Shoes / Sandals Seller',
            'drinks_vendor': 'Drinks / Juice / Water Seller',
            'charcoal_vendor': 'Charcoal / Firewood Seller',
            'other': 'Other Small Business'
        }
        return type_map.get(self.business_type, self.business_type)
    
    def get_physical_setup_display(self):
        setup_map = {
            'makeshift': 'Makeshift / Street Side',
            'market_stall': 'Market Stall (Shared)',
            'permanent': 'Permanent Small Shop',
            'home_based': 'Home Based Business',
            'mobile': 'Mobile / Moving Vendor',
            'tent': 'Tent / Canopy (Open Air)'
        }
        return setup_map.get(self.physical_setup, self.physical_setup)
    
    def get_status_display(self):
        status_map = {
            'active': 'Active - Operating',
            'suspended': 'Suspended - Temporarily Closed',
            'inactive': 'Inactive - Permanently Closed'
        }
        return status_map.get(self.status, self.status)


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

