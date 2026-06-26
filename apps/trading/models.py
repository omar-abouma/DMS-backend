from django.db import models
from django.utils import timezone
from apps.core.models import TraderProfile, AuthorityProfile, PaymentMode, LevyCategory


class Payment(models.Model):
    """Payment Model - 100% to authority, NO wallet split"""
    
    PAYMENT_STATUS = [
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('failed', 'Failed')
    ]
    
    PAYMENT_METHODS = [
        ('levypesa', 'Levypesa'),
        ('cash', 'Cash'),
        ('other', 'Other')
    ]
    
    trader = models.ForeignKey(TraderProfile, on_delete=models.CASCADE, related_name='payments')
    amount = models.DecimalField(max_digits=12, decimal_places=2)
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
    
    # NEW: Link to specific day for daily payments
    declaration = models.ForeignKey('Declaration', on_delete=models.SET_NULL, null=True, blank=True, related_name='payments')
    payment_for_date = models.DateField(null=True, blank=True, help_text="Specific date this payment covers (for daily mode)")
    
    class Meta:
        db_table = 'payments'
        ordering = ['-payment_date']
    
    def __str__(self):
        return f"Payment {self.reference} - {self.trader.trader_id_code} - {self.amount} TZS"


class DailyPaymentRecord(models.Model):
    """Track each day's payment status for daily payment mode"""
    
    declaration = models.ForeignKey('Declaration', on_delete=models.CASCADE, related_name='daily_payments')
    payment_date = models.DateField()  # The day this payment is for
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=[
        ('paid', 'Paid'),
        ('pending', 'Pending'),
        ('waived', 'Waived'),
        ('overdue', 'Overdue'),
    ], default='pending')
    payment = models.ForeignKey(Payment, on_delete=models.SET_NULL, null=True, blank=True, related_name='daily_records')
    paid_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'daily_payment_records'
        unique_together = ['declaration', 'payment_date']
        ordering = ['payment_date']
    
    def __str__(self):
        return f"Day {self.payment_date} - {self.declaration.trader.trader_id_code} - {self.status}"


class Declaration(models.Model):
    """Monthly Declaration Model - Golden Rule applied automatically"""
    
    MONTHS = [
        (1, 'January'), (2, 'February'), (3, 'March'), (4, 'April'),
        (5, 'May'), (6, 'June'), (7, 'July'), (8, 'August'),
        (9, 'September'), (10, 'October'), (11, 'November'), (12, 'December')
    ]
    
    # UPDATED: More granular payment status for daily mode
    PAYMENT_STATUS = [
        ('pending', 'Pending - No payment made'),
        ('partial', 'Partial - Some days paid (daily mode only)'),
        ('completed', 'Completed - Fully paid'),
        ('overdue', 'Overdue - Past deadline without full payment'),
        ('exempted', 'Exempted - Overridden by authority'),
    ]
    
    RULE_APPLIED = [
        ('percentage', 'Percentage Rule'),
        ('minimum', 'Minimum Rule')
    ]
    
    trader = models.ForeignKey(TraderProfile, on_delete=models.CASCADE, related_name='declarations')
    month = models.IntegerField(choices=MONTHS)
    year = models.IntegerField()
    days_in_month = models.IntegerField(default=30)
    declared_sales = models.DecimalField(max_digits=12, decimal_places=2)
    calculated_percentage = models.DecimalField(max_digits=12, decimal_places=2)
    calculated_minimum = models.DecimalField(max_digits=12, decimal_places=2)
    calculated_levy = models.DecimalField(max_digits=12, decimal_places=2)
    rule_applied = models.CharField(max_length=10, choices=RULE_APPLIED, blank=True)
    declared_date = models.DateField(auto_now_add=True)
    payment_status = models.CharField(max_length=10, choices=PAYMENT_STATUS, default='pending')
    penalty = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    penalty_reason = models.CharField(max_length=200, null=True, blank=True)
    
    # NEW: Daily payment tracking fields
    daily_levy = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True, help_text="Daily amount = monthly_levy ÷ days_in_month")
    days_paid = models.IntegerField(default=0, help_text="Number of days paid so far (for daily mode)")
    total_paid_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, help_text="Total amount paid so far")
    
    # Override fields
    is_overridden = models.BooleanField(default=False)
    override_reason = models.CharField(max_length=200, null=True, blank=True)
    override_by = models.ForeignKey(AuthorityProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='overridden_declarations')
    override_until = models.DateField(null=True, blank=True)
    
    class Meta:
        db_table = 'declarations'
        ordering = ['-year', '-month']
        unique_together = ['trader', 'month', 'year']
    
    def __str__(self):
        return f"Declaration {self.trader.trader_id_code} - {self.month}/{self.year} - {self.calculated_levy} TZS"
    
    def get_month_display(self):
        return dict(self.MONTHS).get(self.month, str(self.month))
    
    def calculate_daily_levy(self):
        """Calculate daily levy amount"""
        if self.days_in_month > 0:
            return self.calculated_levy / self.days_in_month
        return 0
    
    def get_days_remaining(self):
        """Get number of days remaining to pay"""
        if self.trader.payment_mode == 'daily':
            return self.days_in_month - self.days_paid
        return 1 if self.payment_status == 'pending' else 0
    
    def get_amount_remaining(self):
        """Get amount remaining to pay"""
        if self.trader.payment_mode == 'daily':
            daily = self.calculate_daily_levy()
            return daily * (self.days_in_month - self.days_paid)
        return self.calculated_levy - self.total_paid_amount
    
    def get_completion_percentage(self):
        """Get completion percentage for progress bar"""
        if self.trader.payment_mode == 'daily':
            return (self.days_paid / self.days_in_month) * 100
        return 100 if self.payment_status == 'completed' else 0
    
    def update_payment_status(self):
        """Update payment status based on paid amount/days"""
        if self.trader.payment_mode == 'daily':
            if self.days_paid == 0:
                self.payment_status = 'pending'
            elif self.days_paid >= self.days_in_month:
                self.payment_status = 'completed'
            else:
                self.payment_status = 'partial'
        else:  # monthly mode
            if self.total_paid_amount >= self.calculated_levy:
                self.payment_status = 'completed'
            elif self.total_paid_amount > 0:
                self.payment_status = 'partial'
            else:
                self.payment_status = 'pending'
        self.save(update_fields=['payment_status'])
    
    def mark_day_paid(self, day_number, payment_amount, payment_obj=None):
        """Mark a specific day as paid (for daily mode)"""
        if self.trader.payment_mode != 'daily':
            return False, "Not in daily payment mode"
        
        # Calculate the date for this day
        from datetime import date
        payment_date = date(self.year, self.month, day_number)
        
        # Check if already paid
        existing = DailyPaymentRecord.objects.filter(
            declaration=self,
            payment_date=payment_date
        ).first()
        
        if existing and existing.status == 'paid':
            return False, f"Day {day_number} already paid"
        
        # Create or update daily record
        daily_record, created = DailyPaymentRecord.objects.update_or_create(
            declaration=self,
            payment_date=payment_date,
            defaults={
                'amount': payment_amount,
                'status': 'paid',
                'payment': payment_obj,
                'paid_at': timezone.now()
            }
        )
        
        # Update days_paid count
        self.days_paid = DailyPaymentRecord.objects.filter(
            declaration=self,
            status='paid'
        ).count()
        
        # Update total paid amount
        self.total_paid_amount += payment_amount
        self.update_payment_status()
        
        return True, f"Day {day_number} marked as paid"
    
    def get_daily_payment_summary(self):
        """Get summary of daily payments"""
        if self.trader.payment_mode != 'daily':
            return None
        
        daily_records = self.daily_payments.all().order_by('payment_date')
        summary = []
        for day in range(1, self.days_in_month + 1):
            record = daily_records.filter(payment_date__day=day).first()
            summary.append({
                'day': day,
                'date': f"{self.year}-{self.month:02d}-{day:02d}",
                'amount': float(self.calculate_daily_levy()),
                'status': record.status if record else 'pending',
                'paid_at': record.paid_at if record else None,
                'receipt_number': record.payment.receipt_number if record and record.payment else None
            })
        return summary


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
        ('monthly', 'Monthly Levy'),
        ('penalty', 'Penalty'),
        ('overdue', 'Overdue Payment')
    ]
    
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('failed', 'Failed')
    ]
    
    receipt_number = models.CharField(max_length=50, unique=True, db_index=True)
    trader = models.ForeignKey(TraderProfile, on_delete=models.CASCADE, related_name='receipts')
    payment = models.OneToOneField(Payment, on_delete=models.CASCADE, related_name='receipt', null=True, blank=True)
    daily_payment_record = models.OneToOneField(DailyPaymentRecord, on_delete=models.SET_NULL, null=True, blank=True, related_name='receipt')
    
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
    
    # NEW: For daily receipts - which day this receipt covers
    payment_date = models.DateField(null=True, blank=True, help_text="Date this payment covers (for daily mode)")
    day_number = models.IntegerField(null=True, blank=True, help_text="Day of month (1-31)")
    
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
    
    def __str__(self):
        return f"Log {self.transaction_id} - {self.transaction_type} - {self.status}"


class PaymentSchedule(models.Model):
    """Payment schedule for traders based on their payment mode"""
    
    trader = models.OneToOneField(TraderProfile, on_delete=models.CASCADE, related_name='payment_schedule')
    payment_mode = models.ForeignKey('core.PaymentMode', on_delete=models.PROTECT, related_name='schedules')
    next_payment_due = models.DateField()
    current_period_start = models.DateField()
    current_period_end = models.DateField()
    current_period_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'payment_schedules'
    
    def __str__(self):
        return f"Schedule for {self.trader.trader_id_code} - {self.payment_mode.name}"


class DeclarationHistory(models.Model):
    """Track changes to declarations for audit purposes"""
    
    declaration = models.ForeignKey(Declaration, on_delete=models.CASCADE, related_name='history')
    changed_by = models.ForeignKey(AuthorityProfile, on_delete=models.SET_NULL, null=True, related_name='declaration_changes')
    field_name = models.CharField(max_length=50)
    old_value = models.TextField(null=True, blank=True)
    new_value = models.TextField(null=True, blank=True)
    change_reason = models.TextField(blank=True)
    changed_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'declaration_history'
        ordering = ['-changed_at']
    
    def __str__(self):
        return f"Change on {self.declaration.id} - {self.field_name} by {self.changed_by}"