from django.db import models
from apps.core.models import TraderProfile, AuthorityProfile


class Appeal(models.Model):
    """Appeal Model - Trader disputes and complaints"""
    
    APPEAL_TYPES = [
        ('wrong_levy', 'Wrong Levy Amount'),
        ('wrong_penalty', 'Wrong Penalty'),
        ('payment_not_recorded', 'Payment Not Recorded'),
        ('duplicate_payment', 'Duplicate Payment'),
        ('wrong_category', 'Wrong Category'),
        ('harassment', 'Harassment Complaint'),
        ('other', 'Other')
    ]
    
    APPEAL_STATUS = [
        ('pending', 'Pending'),
        ('under_review', 'Under Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('resolved', 'Resolved'),
        ('auto_resolved', 'Auto-Resolved')  # NEW: For system auto-resolved appeals
    ]
    
    trader = models.ForeignKey(TraderProfile, on_delete=models.CASCADE, related_name='appeals')
    appeal_type = models.CharField(max_length=30, choices=APPEAL_TYPES)
    written_reason = models.TextField()
    evidence = models.FileField(upload_to='appeals/evidence/', null=True, blank=True)
    status = models.CharField(max_length=20, choices=APPEAL_STATUS, default='pending')
    admin_notes = models.TextField(blank=True, null=True)
    resolution = models.TextField(blank=True, null=True)
    resolved_by = models.ForeignKey(AuthorityProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='resolved_appeals')
    submitted_date = models.DateTimeField(auto_now_add=True)
    updated_date = models.DateTimeField(auto_now=True)
    resolved_date = models.DateTimeField(null=True, blank=True)
    
    # NEW: Auto-resolution tracking
    auto_resolved = models.BooleanField(default=False)
    auto_resolve_reason = models.CharField(max_length=200, null=True, blank=True)
    
    # Notification tracking
    sms_sent = models.BooleanField(default=False)
    email_sent = models.BooleanField(default=False)
    
    # NEW: Priority and escalation
    priority = models.CharField(max_length=10, choices=[
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('urgent', 'Urgent')
    ], default='medium')
    escalation_level = models.IntegerField(default=0)  # 0=normal, 1=escalated, 2=supervisor
    escalated_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'appeals'
        ordering = ['-submitted_date']
    
    def __str__(self):
        return f"Appeal {self.id} - {self.trader.trader_id_code} - {self.appeal_type}"


class NewsCategory(models.Model):
    """News Category Model"""
    
    name = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, blank=True, help_text="Icon name for frontend")
    display_order = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'news_categories'
        ordering = ['display_order', 'name']
        verbose_name_plural = 'News Categories'
    
    def __str__(self):
        return self.name


class News(models.Model):
    """News and Announcements Model"""
    
    NEWS_PRIORITY = [
        ('normal', 'Normal'),
        ('important', 'Important'),
        ('urgent', 'Urgent')
    ]
    
    title = models.CharField(max_length=200)
    summary = models.CharField(max_length=500, blank=True)
    content = models.TextField()
    category = models.ForeignKey(NewsCategory, on_delete=models.SET_NULL, null=True, blank=True, related_name='news')
    image = models.ImageField(upload_to='news/images/', null=True, blank=True)
    author = models.ForeignKey(AuthorityProfile, on_delete=models.SET_NULL, null=True, related_name='authored_news')
    is_published = models.BooleanField(default=False)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    view_count = models.IntegerField(default=0)
    
    # NEW: Priority for news
    priority = models.CharField(max_length=10, choices=NEWS_PRIORITY, default='normal')
    
    # For important announcements that need SMS/Email
    send_notification = models.BooleanField(default=False)
    notification_sent = models.BooleanField(default=False)
    
    # NEW: Scheduled publishing
    schedule_publish = models.BooleanField(default=False)
    scheduled_publish_at = models.DateTimeField(null=True, blank=True)
    
    # NEW: Expiry date for time-sensitive news
    expiry_date = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'news'
        ordering = ['-published_at', '-created_at']
        verbose_name_plural = 'News'
    
    def __str__(self):
        return self.title


class NewsReadStatus(models.Model):
    """Track which traders have read which news"""
    
    news = models.ForeignKey(News, on_delete=models.CASCADE, related_name='read_status')
    trader = models.ForeignKey(TraderProfile, on_delete=models.CASCADE, related_name='read_news')
    read_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'news_read_status'
        unique_together = ['news', 'trader']
    
    def __str__(self):
        return f"{self.trader.trader_id_code} read {self.news.title}"


class LocationQR(models.Model):
    """Location-based QR Code for Trader Registration"""
    
    CATEGORY_CHOICES = [
        ('A', 'Category A'),
        ('B', 'Category B'),
        ('C', 'Category C')
    ]
    
    location_code = models.CharField(max_length=50, unique=True)
    location_name = models.CharField(max_length=200)
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    levy_category = models.CharField(max_length=1, choices=CATEGORY_CHOICES, default='A')
    qr_code_image = models.ImageField(upload_to='location_qr/', null=True, blank=True)
    is_active = models.BooleanField(default=True)
    generated_by = models.ForeignKey(AuthorityProfile, on_delete=models.SET_NULL, null=True, related_name='generated_qr_codes')
    generated_date = models.DateTimeField(auto_now_add=True)
    scan_count = models.IntegerField(default=0)
    registration_count = models.IntegerField(default=0)
    
    # NEW: Address and zone
    address = models.TextField(blank=True)
    zone = models.CharField(max_length=100, null=True, blank=True)
    
    class Meta:
        db_table = 'location_qr_codes'
        ordering = ['location_name']
    
    def __str__(self):
        return f"{self.location_code} - {self.location_name}"


class QRScanLog(models.Model):
    """Log of QR code scans"""
    
    qr_code = models.ForeignKey(LocationQR, on_delete=models.CASCADE, related_name='scans')
    phone_number = models.CharField(max_length=20)
    trader = models.ForeignKey(TraderProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='qr_scans')
    action = models.CharField(max_length=20, choices=[
        ('registration', 'Registration'),
        ('info', 'Info Only')
    ], default='info')
    
    # NEW: Additional tracking fields
    device_info = models.CharField(max_length=200, null=True, blank=True)
    location_lat = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    location_lng = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    
    class Meta:
        db_table = 'qr_scan_logs'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Scan of {self.qr_code.location_code} by {self.phone_number}"


# ============================================================================
# NEW MODELS FOR ENGAGEMENT APP
# ============================================================================

class AutoResolveRule(models.Model):
    """Rules for auto-resolving appeals"""
    
    RULE_TYPES = [
        ('category', 'Category Mismatch'),
        ('payment', 'Payment Not Recorded'),
        ('penalty', 'Wrong Penalty'),
        ('duplicate', 'Duplicate Payment')
    ]
    
    rule_type = models.CharField(max_length=20, choices=RULE_TYPES)
    description = models.TextField()
    conditions = models.JSONField(default=dict)  # JSON conditions for auto-resolution
    action_taken = models.CharField(max_length=200)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(AuthorityProfile, on_delete=models.SET_NULL, null=True, related_name='created_rules')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'auto_resolve_rules'
    
    def __str__(self):
        return f"Rule: {self.get_rule_type_display()}"


class AppealResponse(models.Model):
    """Template responses for appeals to speed up resolution"""
    
    name = models.CharField(max_length=100)
    content = models.TextField()
    appeal_types = models.JSONField(default=list)  # Which appeal types this response applies to
    created_by = models.ForeignKey(AuthorityProfile, on_delete=models.SET_NULL, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'appeal_responses'
    
    def __str__(self):
        return self.name


class NotificationTemplate(models.Model):
    """Templates for notifications (SMS/Email)"""
    
    TEMPLATE_TYPES = [
        ('appeal_submitted', 'Appeal Submitted'),
        ('appeal_resolved', 'Appeal Resolved'),
        ('payment_reminder', 'Payment Reminder'),
        ('declaration_reminder', 'Declaration Reminder'),
        ('news_alert', 'News Alert'),
        ('welcome', 'Welcome Message')
    ]
    
    name = models.CharField(max_length=100)
    template_type = models.CharField(max_length=30, choices=TEMPLATE_TYPES)
    sms_template = models.TextField()
    email_subject = models.CharField(max_length=200)
    email_template = models.TextField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'notification_templates'
    
    def __str__(self):
        return self.name