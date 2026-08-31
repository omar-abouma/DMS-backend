# apps/trading/models.py - COMPLETE CORRECTED VERSION
# PURE FIXED LEVY SYSTEM - NO DECLARATION
# FIXED: Payment methods now check BOTH business field AND covered_businesses

from django.db import models
from django.db.models import Q
from django.utils import timezone
from django.core.validators import MinValueValidator
from decimal import Decimal
from apps.core.models import TraderProfile, AuthorityProfile, TraderBusiness


# ============================================
# PAYMENT MODEL - WITH BUSINESS SUPPORT
# ============================================

class Payment(models.Model):
    """Payment Model - For fixed levy system with business support"""
    
    PAYMENT_STATUS = [
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('refunded', 'Refunded'),
    ]
    
    PAYMENT_METHODS = [
        ('levypesa', 'Levypesa'),
        ('cash', 'Cash'),
        ('other', 'Other')
    ]
    
    # ============================================
    # PAYMENT SCOPE
    # ============================================
    PAYMENT_SCOPES = [
        ('single', 'Single Business'),
        ('multiple', 'Multiple Businesses'),
        ('all', 'All Businesses')
    ]
    
    # ============================================
    # RELATIONSHIPS
    # ============================================
    trader = models.ForeignKey(
        TraderProfile, 
        on_delete=models.CASCADE, 
        related_name='payments'
    )
    
    # Link to specific business (for single payments)
    business = models.ForeignKey(
        TraderBusiness,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='payments',
        help_text="The specific business this payment is for (for single payments)"
    )
    
    # ============================================
    # PAYMENT DETAILS
    # ============================================
    amount = models.DecimalField(
        max_digits=12, 
        decimal_places=2,
        validators=[MinValueValidator(0)]
    )
    reference = models.CharField(max_length=100, unique=True)
    checkout_id = models.CharField(max_length=100, null=True, blank=True)
    receipt_number = models.CharField(max_length=100, null=True, blank=True)
    transaction_id = models.CharField(max_length=100, unique=True, null=True, blank=True)
    status = models.CharField(max_length=20, choices=PAYMENT_STATUS, default='pending')
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHODS, default='levypesa')
    payment_date = models.DateTimeField(auto_now_add=True)
    
    # ============================================
    # BUSINESS TRACKING
    # ============================================
    payment_scope = models.CharField(
        max_length=10,
        choices=PAYMENT_SCOPES,
        default='single',
        help_text="Whether this payment covers one or multiple businesses"
    )
    
    covered_businesses = models.JSONField(
        default=list,
        blank=True,
        help_text="List of business IDs covered by this payment"
    )
    
    payment_for_date = models.DateField(
        null=True,
        blank=True,
        help_text="Specific date this payment covers"
    )
    
    # ============================================
    # NOTIFICATION TRACKING
    # ============================================
    receipt_sent = models.BooleanField(default=False)
    sms_sent = models.BooleanField(default=False)
    email_sent = models.BooleanField(default=False)
    metadata = models.JSONField(null=True, blank=True)
    
    class Meta:
        db_table = 'payments'
        ordering = ['-payment_date']
        indexes = [
            models.Index(fields=['trader', 'payment_for_date']),
            models.Index(fields=['trader', 'status']),
            models.Index(fields=['business']),
            models.Index(fields=['payment_scope']),
            models.Index(fields=['payment_for_date']),
        ]
    
    def __str__(self):
        business_name = self.business.business_name if self.business else "Multiple"
        return f"Payment {self.reference} - {business_name} - {self.amount} TZS"
    
    # ============================================
    # PAYMENT COMPLETION - UPDATED
    # ============================================
    
    def complete(self):
        """Mark payment as completed and update business statistics"""
        self.status = 'completed'
        self.payment_date = timezone.now()
        self.save()
        
        # ============================================
        # UPDATE EACH BUSINESS'S STATISTICS
        # ============================================
        
        # 1. Update from covered_businesses
        for business_id in self.covered_businesses:
            try:
                business = TraderBusiness.objects.get(id=business_id)
                business.total_days_paid += 1
                business.current_month_days_paid += 1
                business.last_payment_date = self.payment_for_date
                business.save()
            except TraderBusiness.DoesNotExist:
                pass
        
        # 2. Update from business field (if set)
        if self.business:
            # Avoid double counting if business is also in covered_businesses
            if self.business.id not in self.covered_businesses:
                self.business.total_days_paid += 1
                self.business.current_month_days_paid += 1
                self.business.last_payment_date = self.payment_for_date
                self.business.save()
        
        # 3. Update legacy trader statistics (Backward Compatible)
        self.trader.total_days_paid += 1
        self.trader.current_month_days_paid += 1
        self.trader.last_payment_date = self.payment_for_date
        self.trader.save()
    
    # ============================================
    # ✅ PAYMENT CHECKS - FIXED
    # ============================================
    
    @classmethod
    def has_business_paid_on_date(cls, business, date):
        """
        Check if a business has been paid on a specific date.
        
        ✅ FIXED: Checks BOTH `business` field AND `covered_businesses`
        """
        return cls.objects.filter(
            Q(business=business) | Q(covered_businesses__contains=[business.id]),
            payment_for_date=date,
            status='completed'
        ).exists()
    
    @classmethod
    def has_trader_paid_all_businesses_on_date(cls, trader, date):
        """
        Check if a trader has paid ALL active businesses on a specific date.
        
        ✅ Uses the fixed has_business_paid_on_date method
        """
        businesses = trader.get_active_businesses()
        for business in businesses:
            if not cls.has_business_paid_on_date(business, date):
                return False
        return True
    
    @classmethod
    def get_business_payments_for_month(cls, business, year, month):
        """
        Get all payments for a business in a specific month.
        
        ✅ FIXED: Checks BOTH `business` field AND `covered_businesses`
        """
        return cls.objects.filter(
            Q(business=business) | Q(covered_businesses__contains=[business.id]),
            status='completed',
            payment_for_date__year=year,
            payment_for_date__month=month
        )
    
    @classmethod
    def get_trader_payments_for_date(cls, trader, date):
        """Get all payments for a trader on a specific date"""
        return cls.objects.filter(
            trader=trader,
            payment_for_date=date,
            status='completed'
        )
    
    @classmethod
    def get_covered_businesses_for_payment(cls, payment):
        """Get all businesses covered by a payment"""
        if payment.payment_scope == 'single' and payment.business:
            return [payment.business]
        return TraderBusiness.objects.filter(id__in=payment.covered_businesses)
    
    @classmethod
    def get_paid_businesses_for_date(cls, trader, date):
        """
        Get all businesses that have been paid on a specific date.
        
        ✅ FIXED: Includes BOTH `business` field AND `covered_businesses`
        """
        paid_payments = cls.objects.filter(
            trader=trader,
            payment_for_date=date,
            status='completed'
        )
        
        paid_business_ids = set()
        for payment in paid_payments:
            # Add from covered_businesses
            paid_business_ids.update(payment.covered_businesses)
            # Add from business field
            if payment.business:
                paid_business_ids.add(payment.business.id)
        
        return TraderBusiness.objects.filter(
            id__in=paid_business_ids,
            trader=trader,
            status='active'
        )
    
    @classmethod
    def get_unpaid_businesses_for_date(cls, trader, date):
        """
        Get all active businesses that have NOT been paid on a specific date.
        
        ✅ Uses the fixed get_paid_businesses_for_date method
        """
        all_businesses = trader.get_active_businesses()
        paid_businesses = cls.get_paid_businesses_for_date(trader, date)
        paid_ids = paid_businesses.values_list('id', flat=True)
        return all_businesses.exclude(id__in=paid_ids)
    
    @classmethod
    def get_today_payments(cls, trader):
        """Get today's payments for a trader (all businesses)"""
        today = timezone.now().date()
        return cls.objects.filter(
            trader=trader,
            payment_for_date=today,
            status='completed'
        )
    
    # ============================================
    # DISPLAY HELPERS
    # ============================================
    
    def get_payment_scope_display(self):
        scope_map = {
            'single': 'Single Business',
            'multiple': 'Multiple Businesses',
            'all': 'All Businesses'
        }
        return scope_map.get(self.payment_scope, self.payment_scope)
    
    def get_business_names(self):
        """Get names of all businesses covered by this payment"""
        if self.payment_scope == 'single' and self.business:
            return [self.business.business_name]
        businesses = TraderBusiness.objects.filter(id__in=self.covered_businesses)
        return [b.business_name for b in businesses]
    
    def get_business_breakdown(self):
        """Get breakdown of payment by business"""
        businesses = TraderBusiness.objects.filter(id__in=self.covered_businesses)
        return [
            {
                'id': b.id,
                'name': b.business_name,
                'business_type': b.get_business_type_display(),
                'category': b.category,
                'category_display': b.get_category_display(),
                'amount': float(b.fixed_daily_levy)
            }
            for b in businesses
        ]
    
    def get_status_display(self):
        status_map = {
            'pending': 'Inasubiri',
            'completed': 'Imekamilika',
            'failed': 'Imeshindwa',
            'refunded': 'Imerejeshwa'
        }
        return status_map.get(self.status, self.status)
    
    def get_formatted_amount(self):
        return f"{self.amount:,.0f} TZS"
    
    def get_formatted_date(self):
        if self.payment_for_date:
            return self.payment_for_date.strftime("%d %B %Y")
        return None


# ============================================
# EXCUSE MODEL - WITH BUSINESS SUPPORT
# ============================================

class Excuse(models.Model):
    """
    Excuse Model - For businesses that are excused from paying on specific days.
    UPDATED: Now tracks excuses per business, not just per trader.
    """
    
    EXCUSE_TYPES = [
        ('appeal_approved', 'Appeal Approved'),
        ('appeal_auto_approved', 'Appeal Auto-Approved'),
        ('system_override', 'System Override'),
        ('sickness', 'Sickness'),
        ('family_emergency', 'Family Emergency'),
        ('travel', 'Travel'),
        ('holiday', 'Holiday'),
        ('bereavement', 'Bereavement'),
        ('other', 'Other'),
    ]
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('auto_approved', 'Auto-Approved'),
        ('rejected', 'Rejected'),
    ]
    
    # ============================================
    # RELATIONSHIPS
    # ============================================
    trader = models.ForeignKey(
        TraderProfile,
        on_delete=models.CASCADE,
        related_name='excuses'
    )
    
    # Link to specific business
    business = models.ForeignKey(
        TraderBusiness,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='excuses',
        help_text="The specific business this excuse is for"
    )
    
    # Link back to Appeal if created from an appeal
    appeal = models.ForeignKey(
        'engagement.Appeal',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='generated_excuses'
    )
    
    # ============================================
    # EXCUSE DETAILS
    # ============================================
    excuse_date = models.DateField(help_text="Date for which the business is excused")
    excuse_type = models.CharField(max_length=30, choices=EXCUSE_TYPES, default='other')
    reason = models.TextField(max_length=500, help_text="Reason for the excuse")
    evidence = models.FileField(
        upload_to='excuses/evidence/%Y/%m/%d/',
        null=True,
        blank=True
    )
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    # Auto-approval tracking
    auto_approved = models.BooleanField(default=False)
    auto_approval_reason = models.CharField(max_length=200, null=True, blank=True)
    auto_approval_confidence = models.FloatField(null=True, blank=True)
    
    # Review tracking
    requested_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        AuthorityProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_excuses'
    )
    rejection_reason = models.TextField(blank=True, null=True)
    
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'trading_excuses'
        ordering = ['-excuse_date']
        unique_together = ['trader', 'business', 'excuse_date']
        indexes = [
            models.Index(fields=['trader', 'business', 'excuse_date']),
            models.Index(fields=['business', 'status']),
            models.Index(fields=['excuse_date']),
            models.Index(fields=['status']),
        ]
    
    def __str__(self):
        business_name = self.business.business_name if self.business else "All Businesses"
        return f"Excuse {self.id} - {business_name} - {self.excuse_date}"
    
    # ============================================
    # APPROVAL METHODS - UPDATED
    # ============================================
    
    def approve(self, reviewed_by=None):
        """Approve the excuse and update business statistics"""
        self.status = 'approved'
        self.reviewed_at = timezone.now()
        self.reviewed_by = reviewed_by
        self.save()
        
        # Update business statistics
        if self.business:
            self.business.total_days_excused += 1
            self.business.current_month_days_excused += 1
            self.business.save()
        
        # Update legacy trader statistics (backward compatible)
        self.trader.total_days_excused += 1
        self.trader.current_month_days_excused += 1
        self.trader.save()
        
        # Delete any pending payments for this business on this date
        Payment.objects.filter(
            trader=self.trader,
            business=self.business,
            payment_for_date=self.excuse_date,
            status__in=['pending', 'failed']
        ).delete()
    
    def auto_approve(self, reason, confidence=0.0):
        """Auto-approve the excuse and update business statistics"""
        self.status = 'auto_approved'
        self.auto_approved = True
        self.auto_approval_reason = reason
        self.auto_approval_confidence = confidence
        self.reviewed_at = timezone.now()
        self.save()
        
        # Update business statistics
        if self.business:
            self.business.total_days_excused += 1
            self.business.current_month_days_excused += 1
            self.business.save()
        
        # Update legacy trader statistics (backward compatible)
        self.trader.total_days_excused += 1
        self.trader.current_month_days_excused += 1
        self.trader.save()
        
        # Delete any pending payments for this business on this date
        Payment.objects.filter(
            trader=self.trader,
            business=self.business,
            payment_for_date=self.excuse_date,
            status__in=['pending', 'failed']
        ).delete()
    
    def reject(self, reviewed_by=None, rejection_reason=None):
        """Reject the excuse"""
        self.status = 'rejected'
        self.reviewed_at = timezone.now()
        self.reviewed_by = reviewed_by
        self.rejection_reason = rejection_reason
        self.save()
    
    # ============================================
    # CHECK METHODS
    # ============================================
    
    @classmethod
    def has_business_excuse_on_date(cls, business, date):
        """Check if a business has an excuse on a specific date"""
        return cls.objects.filter(
            business=business,
            excuse_date=date,
            status__in=['approved', 'auto_approved']
        ).exists()
    
    @classmethod
    def get_business_excuses_for_month(cls, business, year, month):
        """Get all excuses for a business in a specific month"""
        return cls.objects.filter(
            business=business,
            excuse_date__year=year,
            excuse_date__month=month,
            status__in=['approved', 'auto_approved']
        )
    
    @classmethod
    def get_excused_businesses_for_date(cls, trader, date):
        """Get all businesses that have an excuse on a specific date"""
        excuses = cls.objects.filter(
            trader=trader,
            excuse_date=date,
            status__in=['approved', 'auto_approved']
        )
        business_ids = excuses.values_list('business_id', flat=True)
        return TraderBusiness.objects.filter(id__in=business_ids, trader=trader)
    
    @classmethod
    def get_pending_excuses_for_business(cls, business):
        """Get all pending excuses for a business"""
        return cls.objects.filter(
            business=business,
            status='pending'
        ).order_by('-requested_at')
    
    # ============================================
    # DISPLAY HELPERS
    # ============================================
    
    def get_status_display(self):
        status_map = {
            'pending': 'Inasubiri',
            'approved': 'Imeidhinishwa',
            'auto_approved': 'Imeidhinishwa Kiotomatiki',
            'rejected': 'Imekataliwa'
        }
        return status_map.get(self.status, self.status)
    
    def get_excuse_type_display(self):
        type_map = {
            'appeal_approved': 'Rufaa Imekubaliwa',
            'appeal_auto_approved': 'Rufaa Imekubaliwa Kiotomatiki',
            'system_override': 'Mfumo Umesamehe',
            'sickness': 'Ugonjwa',
            'family_emergency': 'Dharura ya Familia',
            'travel': 'Safari',
            'holiday': 'Sikukuu',
            'bereavement': 'Msiba',
            'other': 'Nyingine'
        }
        return type_map.get(self.excuse_type, self.excuse_type)
    
    def get_business_name(self):
        """Get the business name or 'All Businesses' if none"""
        if self.business:
            return self.business.business_name
        return "All Businesses"
    
    def get_business_type(self):
        """Get the business type or None if none"""
        if self.business:
            return self.business.get_business_type_display()
        return None
    
    def is_active(self):
        return self.status in ['approved', 'auto_approved']
    
    def is_pending(self):
        return self.status == 'pending'


# ============================================
# DIGITAL RECEIPT MODEL - FIXED
# ============================================

class DigitalReceipt(models.Model):
    """Digital Receipt Model - Generated after successful payment"""
    
    PAYMENT_METHODS = [
        ('levypesa', 'Levypesa'),
        ('airtel', 'Airtel Money'),
        ('mpesa', 'M-Pesa'),
        ('cash', 'Cash'),
        ('other', 'Other')
    ]
    
    PAYMENT_TYPES = [
        ('daily', 'Daily Levy'),
        ('penalty', 'Penalty'),
        ('overdue', 'Overdue Payment')
    ]
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('failed', 'Failed')
    ]
    
    receipt_number = models.CharField(max_length=50, unique=True, db_index=True)
    trader = models.ForeignKey(
        TraderProfile, 
        on_delete=models.CASCADE, 
        related_name='receipts'
    )
    payment = models.OneToOneField(
        Payment, 
        on_delete=models.CASCADE, 
        related_name='receipt',
        null=True,
        blank=True
    )
    
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHODS, default='levypesa')
    payment_type = models.CharField(max_length=20, choices=PAYMENT_TYPES, default='daily')
    transaction_id = models.CharField(max_length=100, null=True, blank=True)
    checkout_id = models.CharField(max_length=100, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='completed')
    
    qr_code = models.ImageField(upload_to='receipts/qr/', null=True, blank=True)
    pdf_file = models.FileField(upload_to='receipts/pdfs/', null=True, blank=True)
    html_template = models.TextField(null=True, blank=True)
    
    generated_at = models.DateTimeField(auto_now_add=True)
    emailed = models.BooleanField(default=False)
    sms_sent = models.BooleanField(default=False)
    
    payment_date = models.DateField(
        null=True,
        blank=True,
        help_text="Date this receipt covers"
    )
    day_number = models.IntegerField(null=True, blank=True)
    
    class Meta:
        db_table = 'digital_receipts'
        ordering = ['-generated_at']
        indexes = [
            models.Index(fields=['receipt_number']),
            models.Index(fields=['trader', '-generated_at']),
        ]
    
    def __str__(self):
        return f"Receipt {self.receipt_number} - {self.trader.trader_id_code} - {self.amount} TZS"
    
    def get_payment_method_display(self):
        return dict(self.PAYMENT_METHODS).get(self.payment_method, self.payment_method)
    
    def get_payment_type_display(self):
        return dict(self.PAYMENT_TYPES).get(self.payment_type, self.payment_type)
    
    def get_formatted_amount(self):
        return f"{int(self.amount):,} TZS"
    
    def get_formatted_date(self):
        return self.generated_at.strftime('%d %B %Y, %H:%M')


# ============================================
# TRANSACTION LOG MODEL
# ============================================

class TransactionLog(models.Model):
    """Transaction Log for Levypesa API calls"""
    
    TRANSACTION_TYPES = [
        ('initiate', 'Initiate Payment'),
        ('confirm', 'Confirm Payment'),
        ('callback', 'Callback'),
        ('status', 'Status Check')
    ]
    
    transaction_id = models.CharField(max_length=100)
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPES, default='initiate')
    request_data = models.JSONField()
    response_data = models.JSONField()
    status = models.CharField(max_length=20)
    error_message = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'transaction_logs'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['transaction_id']),
            models.Index(fields=['transaction_type']),
        ]
    
    def __str__(self):
        return f"Log {self.transaction_id} - {self.transaction_type} - {self.status}"