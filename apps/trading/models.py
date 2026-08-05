# apps/trading/models.py - COMPLETE FIXED VERSION
# PURE FIXED LEVY SYSTEM - NO DECLARATION

from django.db import models
from django.utils import timezone
from django.core.validators import MinValueValidator
from apps.core.models import TraderProfile, AuthorityProfile


# ============================================
# PAYMENT MODEL
# ============================================

class Payment(models.Model):
    """Payment Model - For fixed levy system"""
    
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
    
    trader = models.ForeignKey(
        TraderProfile, 
        on_delete=models.CASCADE, 
        related_name='payments'
    )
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
    receipt_sent = models.BooleanField(default=False)
    sms_sent = models.BooleanField(default=False)
    email_sent = models.BooleanField(default=False)
    metadata = models.JSONField(null=True, blank=True)
    
    # Track specific date for daily payments
    # ✅ FIXED: Added null=True, blank=True for migration compatibility
    payment_for_date = models.DateField(
        null=True,          # ✅ ADDED
        blank=True,         # ✅ ADDED
        help_text="Specific date this payment covers"
    )
    
    class Meta:
        db_table = 'payments'
        ordering = ['-payment_date']
        indexes = [
            models.Index(fields=['trader', 'payment_for_date']),
            models.Index(fields=['trader', 'status']),
            models.Index(fields=['payment_for_date']),
        ]
        unique_together = ['trader', 'payment_for_date']
    
    def __str__(self):
        return f"Payment {self.reference} - {self.trader.trader_id_code} - {self.amount} TZS"
    
    def complete(self):
        """Mark payment as completed and update trader statistics"""
        self.status = 'completed'
        self.payment_date = timezone.now()
        self.save()
        
        # Update trader statistics
        self.trader.total_days_paid += 1
        self.trader.current_month_days_paid += 1
        self.trader.last_payment_date = self.payment_for_date
        self.trader.save()
    
    @classmethod
    def has_paid_on_date(cls, trader, date):
        """Check if trader has paid on a specific date"""
        return cls.objects.filter(
            trader=trader,
            payment_for_date=date,
            status='completed'
        ).exists()
    
    @classmethod
    def get_monthly_payments(cls, trader, year, month):
        """Get all payments for a specific month"""
        return cls.objects.filter(
            trader=trader,
            payment_for_date__year=year,
            payment_for_date__month=month,
            status='completed'
        )
    
    @classmethod
    def get_today_payments(cls, trader):
        """Get today's payment for a trader"""
        today = timezone.now().date()
        return cls.objects.filter(
            trader=trader,
            payment_for_date=today,
            status='completed'
        ).first()
    
    def get_status_display(self):
        status_map = {
            'pending': 'Inasubiri',
            'completed': 'Imekamilika',
            'failed': 'Imeshindwa',
            'refunded': 'Imerejeshwa'
        }
        return status_map.get(self.status, self.status)


# ============================================
# EXCUSE MODEL
# ============================================

class Excuse(models.Model):
    """
    Excuse Model - For traders who are excused from paying on specific days.
    Used when trader has a valid reason for not paying.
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
    
    trader = models.ForeignKey(
        TraderProfile,
        on_delete=models.CASCADE,
        related_name='excuses'
    )
    
    # Link back to Appeal if created from an appeal
    appeal = models.ForeignKey(
        'engagement.Appeal',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='generated_excuses'
    )
    
    excuse_date = models.DateField(help_text="Date for which the trader is excused")
    excuse_type = models.CharField(max_length=30, choices=EXCUSE_TYPES, default='other')
    reason = models.TextField(max_length=500, help_text="Reason for the excuse")
    evidence = models.FileField(
        upload_to='excuses/evidence/%Y/%m/%d/',
        null=True,
        blank=True
    )
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    
    auto_approved = models.BooleanField(default=False)
    auto_approval_reason = models.CharField(max_length=200, null=True, blank=True)
    auto_approval_confidence = models.FloatField(null=True, blank=True)
    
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
        unique_together = ['trader', 'excuse_date']
        indexes = [
            models.Index(fields=['trader', 'excuse_date']),
            models.Index(fields=['trader', 'status']),
            models.Index(fields=['excuse_date']),
            models.Index(fields=['status']),
        ]
    
    def __str__(self):
        return f"Excuse {self.id} - {self.trader.trader_id_code} - {self.excuse_date}"
    
    def approve(self, reviewed_by=None):
        """Approve the excuse"""
        self.status = 'approved'
        self.reviewed_at = timezone.now()
        self.reviewed_by = reviewed_by
        self.save()
        
        self.trader.total_days_excused += 1
        self.trader.current_month_days_excused += 1
        self.trader.save()
        
        Payment.objects.filter(
            trader=self.trader,
            payment_for_date=self.excuse_date,
            status__in=['pending', 'failed']
        ).delete()
    
    def auto_approve(self, reason, confidence=0.0):
        """Auto-approve the excuse"""
        self.status = 'auto_approved'
        self.auto_approved = True
        self.auto_approval_reason = reason
        self.auto_approval_confidence = confidence
        self.reviewed_at = timezone.now()
        self.save()
        
        self.trader.total_days_excused += 1
        self.trader.current_month_days_excused += 1
        self.trader.save()
        
        Payment.objects.filter(
            trader=self.trader,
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
    
    def is_active(self):
        return self.status in ['approved', 'auto_approved']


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
    # ✅ FIXED: Added null=True, blank=True
    payment = models.OneToOneField(
        Payment, 
        on_delete=models.CASCADE, 
        related_name='receipt',
        null=True,          # ✅ ADDED
        blank=True          # ✅ ADDED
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
    
    # ✅ FIXED: Added null=True, blank=True
    payment_date = models.DateField(
        null=True,          # ✅ ADDED
        blank=True,         # ✅ ADDED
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
    