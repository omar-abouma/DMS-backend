# apps/management/models.py - COMPLETE UPDATED VERSION

from django.db import models
from django.conf import settings
from django.utils import timezone
from apps.core.models import User, TraderProfile, AuthorityProfile, AdminProfile


class AuditLog(models.Model):
    """
    Audit Log - Track all authority and admin actions.
    UPDATED: Expanded ACTION_TYPES, added success field.
    """
    
    ACTION_TYPES = [
        ('config_change', 'Configuration Change'),
        ('trader_override', 'Trader Override'),
        ('system_update', 'System Update'),
        ('login', 'Login'),
        ('logout', 'Logout'),
        ('failed_login', 'Failed Login'),
        ('view_report', 'View Report'),
        ('export_data', 'Export Data'),
        ('create', 'Create'),
        ('update', 'Update'),
        ('delete', 'Delete'),
        ('approve', 'Approve'),
        ('reject', 'Reject'),
        ('override', 'Override'),
        ('view', 'View'),
        ('verify', 'Verify'),
        ('api_access', 'API Access'),
        ('payment', 'Payment'),
        ('declaration', 'Declaration'),
        ('appeal', 'Appeal'),
        ('excuse', 'Excuse'),
        ('restore', 'Restore'),
    ]
    
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs'
    )
    user_type = models.CharField(max_length=20, null=True, blank=True)
    action_type = models.CharField(max_length=30, choices=ACTION_TYPES, default='login')
    description = models.TextField(default='')
    details = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    affected_entity = models.CharField(max_length=100, blank=True)
    affected_id = models.IntegerField(null=True, blank=True)
    
    # Success field for tracking failures
    success = models.BooleanField(default=True)
    error_message = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'audit_logs'
        ordering = ['-created_at']
    
    def __str__(self):
        user_name = self.user.username if self.user else 'System'
        return f"{user_name} - {self.action_type} - {self.created_at}"


class EnforcementList(models.Model):
    """Enforcement List - Non-compliant traders"""
    
    STATUS = [
        ('pending', 'Pending'),
        ('in_progress', 'In Progress'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled')
    ]
    
    PRIORITY = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical')
    ]
    
    authority = models.ForeignKey(
        AuthorityProfile,
        on_delete=models.CASCADE,
        related_name='enforcement_lists',
        default=1  # ← ADD THIS - replace 1 with your authority ID
    )
    date = models.DateField(auto_now_add=True)
    traders = models.ManyToManyField(TraderProfile, related_name='enforcement_lists')
    status = models.CharField(max_length=20, choices=STATUS, default='pending')
    priority = models.CharField(max_length=10, choices=PRIORITY, default='medium')
    notes = models.TextField(blank=True)
    
    assigned_to = models.ForeignKey(
        AuthorityProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_enforcements'
    )
    assigned_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    auto_generated = models.BooleanField(default=True)
    generation_reason = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'enforcement_lists'
        ordering = ['-date']
    
    def __str__(self):
        return f"Enforcement List - {self.date} - {self.traders.count()} traders - {self.status}"

class TraderOverride(models.Model):
    """
    Trader Override - Track changes made by authority.
    UPDATED: Added 'excuse' and 'restore' to override types.
    """
    
    OVERRIDE_TYPES = [
        ('payment_mode', 'Payment Mode'),
        ('category', 'Category'),
        ('status', 'Status'),
        ('estimated_sales', 'Estimated Sales'),
        ('location', 'Location'),
        ('penalty', 'Penalty'),
        ('declaration', 'Declaration'),
        ('excuse', 'Excuse'),
        ('restore', 'Restore'),
    ]
    
    APPROVAL_STATUS = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('review', 'Under Review')
    ]
    
    trader = models.ForeignKey(TraderProfile, on_delete=models.CASCADE, related_name='overrides')
    override_type = models.CharField(max_length=30, choices=OVERRIDE_TYPES)
    old_value = models.CharField(max_length=500)
    new_value = models.CharField(max_length=500)
    reason = models.TextField()
    changed_by = models.ForeignKey(AuthorityProfile, on_delete=models.CASCADE, related_name='overrides')
    changed_at = models.DateTimeField(auto_now_add=True)
    approved = models.BooleanField(default=True)
    approval_status = models.CharField(max_length=10, choices=APPROVAL_STATUS, default='approved')
    approved_by = models.ForeignKey(AuthorityProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='approved_overrides')
    approved_at = models.DateTimeField(null=True, blank=True)
    effective_from = models.DateField(null=True, blank=True)
    effective_until = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        db_table = 'trader_overrides'
        ordering = ['-changed_at']
    
    def __str__(self):
        return f"{self.trader.trader_id_code} - {self.override_type}: {self.old_value} -> {self.new_value}"


class SavedReport(models.Model):
    """Saved Report - Generated reports by authority"""
    
    REPORT_TYPES = [
        ('daily', 'Daily Report'),
        ('weekly', 'Weekly Report'),
        ('monthly', 'Monthly Report'),
        ('yearly', 'Yearly Report'),
        ('revenue', 'Revenue Report'),
        ('compliance', 'Compliance Report'),
        ('trader', 'Trader Report'),
        ('payment', 'Payment Report'),
        ('declaration', 'Declaration Report'),
        ('custom', 'Custom Report')
    ]
    
    FILE_FORMATS = [
        ('pdf', 'PDF'),
        ('excel', 'Excel'),
        ('csv', 'CSV'),
        ('json', 'JSON')
    ]
    
    name = models.CharField(max_length=200)
    report_type = models.CharField(max_length=20, choices=REPORT_TYPES)
    parameters = models.JSONField(default=dict)
    file_path = models.FileField(upload_to='reports/', null=True, blank=True)
    file_format = models.CharField(max_length=10, choices=FILE_FORMATS, default='pdf')
    generated_by = models.ForeignKey(
        AuthorityProfile,
        on_delete=models.CASCADE,
        related_name='reports'
    )
    generated_at = models.DateTimeField(auto_now_add=True)
    download_count = models.IntegerField(default=0)
    is_scheduled = models.BooleanField(default=False)
    schedule_cron = models.CharField(max_length=100, blank=True)
    last_generated_at = models.DateTimeField(null=True, blank=True)
    next_generation_at = models.DateTimeField(null=True, blank=True)
    is_public = models.BooleanField(default=False)
    shared_with = models.ManyToManyField(
        AuthorityProfile,
        blank=True,
        related_name='shared_reports'
    )
    
    class Meta:
        db_table = 'saved_reports'
        ordering = ['-generated_at']
    
    def __str__(self):
        return f"{self.name} - {self.generated_by.user.full_name} - {self.generated_at}"


class SystemMetric(models.Model):
    """System metrics for monitoring"""
    
    METRIC_TYPES = [
        ('api_calls', 'API Calls'),
        ('response_time', 'Response Time'),
        ('error_rate', 'Error Rate'),
        ('active_users', 'Active Users'),
        ('daily_revenue', 'Daily Revenue'),
        ('daily_registrations', 'Daily Registrations')
    ]
    
    metric_type = models.CharField(max_length=30, choices=METRIC_TYPES)
    value = models.DecimalField(max_digits=20, decimal_places=2)
    recorded_at = models.DateTimeField(auto_now_add=True)
    metadata = models.JSONField(default=dict, blank=True)
    
    class Meta:
        db_table = 'system_metrics'
        ordering = ['-recorded_at']
    
    def __str__(self):
        return f"{self.metric_type} - {self.value} - {self.recorded_at}"


class NotificationLog(models.Model):
    """Log of all notifications sent - SMS, Email, In-App"""
    
    NOTIFICATION_CHANNELS = [
        ('sms', 'SMS'),
        ('email', 'Email'),
        ('push', 'Push Notification'),
        ('in_app', 'In-App')
    ]
    
    NOTIFICATION_STATUS = [
        ('pending', 'Pending'),
        ('sent', 'Sent'),
        ('failed', 'Failed'),
        ('delivered', 'Delivered')
    ]
    
    NOTIFICATION_TYPES = [
        ('info', 'Information'),
        ('success', 'Success'),
        ('warning', 'Warning'),
        ('error', 'Error')
    ]
    
    recipient_type = models.CharField(max_length=20)  # trader, authority
    recipient_id = models.IntegerField()
    recipient_phone = models.CharField(max_length=20, null=True, blank=True)
    recipient_email = models.EmailField(null=True, blank=True)
    channel = models.CharField(max_length=10, choices=NOTIFICATION_CHANNELS)
    subject = models.CharField(max_length=200, blank=True)
    message = models.TextField()
    status = models.CharField(max_length=10, choices=NOTIFICATION_STATUS, default='pending')
    error_message = models.TextField(blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    # ============================================
    # READ TRACKING FOR IN-APP NOTIFICATIONS
    # ============================================
    is_read = models.BooleanField(
        default=False,
        help_text="Whether the recipient has read this notification (In-App only)"
    )
    read_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When the recipient read this notification"
    )
    action_url = models.CharField(
        max_length=500,
        null=True,
        blank=True,
        help_text="URL to navigate when notification is tapped"
    )
    notification_type = models.CharField(
        max_length=20,
        choices=NOTIFICATION_TYPES,
        default='info',
        help_text="Type of notification for UI styling"
    )
    
    class Meta:
        db_table = 'notification_logs'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient_type', 'recipient_id']),
            models.Index(fields=['is_read']),
            models.Index(fields=['channel']),
        ]
    
    def __str__(self):
        return f"Notification to {self.recipient_type}:{self.recipient_id} - {self.channel} - {self.status}"


class StaffPerformance(models.Model):
    """Track staff performance metrics"""
    
    staff = models.ForeignKey(AuthorityProfile, on_delete=models.CASCADE, related_name='performance_records')
    period_start = models.DateField()
    period_end = models.DateField()
    
    verifications_completed = models.IntegerField(default=0)
    appeals_resolved = models.IntegerField(default=0)
    traders_registered = models.IntegerField(default=0)
    enforcement_visits = models.IntegerField(default=0)
    tasks_completed = models.IntegerField(default=0)
    reports_generated = models.IntegerField(default=0)
    
    efficiency_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    quality_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    overall_rating = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    target_verifications = models.IntegerField(default=0)
    target_appeals = models.IntegerField(default=0)
    target_registrations = models.IntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'staff_performance'
        ordering = ['-period_start']
        unique_together = ['staff', 'period_start', 'period_end']
    
    def __str__(self):
        return f"{self.staff.full_name} - {self.period_start} to {self.period_end}"


class SystemAlert(models.Model):
    """System alerts for monitoring"""
    
    ALERT_LEVELS = [
        ('info', 'Information'),
        ('warning', 'Warning'),
        ('error', 'Error'),
        ('critical', 'Critical')
    ]
    
    ALERT_STATUS = [
        ('active', 'Active'),
        ('acknowledged', 'Acknowledged'),
        ('resolved', 'Resolved')
    ]
    
    title = models.CharField(max_length=200)
    message = models.TextField()
    alert_level = models.CharField(max_length=10, choices=ALERT_LEVELS, default='info')
    status = models.CharField(max_length=20, choices=ALERT_STATUS, default='active')
    source = models.CharField(max_length=100, blank=True)
    acknowledged_by = models.ForeignKey(AuthorityProfile, on_delete=models.SET_NULL, null=True, blank=True)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.ForeignKey(AuthorityProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='resolved_alerts')
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'system_alerts'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.get_alert_level_display()}: {self.title}"


class Gateway(models.Model):
    """Dynamic gateway configuration for payments, SMS, Email"""
    
    GATEWAY_TYPES = (
        ('payment', 'Payment Gateway'),
        ('sms', 'SMS Gateway'),
        ('email', 'Email Gateway'),
        ('ussd', 'USSD Gateway'),
    )
    
    PROVIDER_CHOICES = (
        ('levypesa', 'Levypesa'),
        ('tigo_pesa', 'Tigo Pesa'),
        ('mpesa', 'M-Pesa'),
        ('airtel_money', 'Airtel Money'),
        ('halopesa', 'HaloPesa'),
        ('azampesa', 'AzamPesa'),
        ('africastalking', "Africa's Talking"),
        ('twilio', 'Twilio'),
        ('infobip', 'Infobip'),
        ('smtp', 'SMTP'),
        ('custom', 'Custom Gateway'),
    )
    
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=50, unique=True)
    gateway_type = models.CharField(max_length=20, choices=GATEWAY_TYPES, default='payment')
    provider = models.CharField(max_length=50, choices=PROVIDER_CHOICES, default='custom')
    config = models.JSONField(default=dict)
    is_active = models.BooleanField(default=True)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        AuthorityProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_gateways'
    )
    
    class Meta:
        db_table = 'management_gateways'
        ordering = ['-is_default', 'name']
    
    def __str__(self):
        return f"{self.name} ({'Active' if self.is_active else 'Inactive'})"


class GatewayLog(models.Model):
    """Log of gateway API calls for monitoring"""
    
    gateway = models.ForeignKey(Gateway, on_delete=models.CASCADE, related_name='logs')
    endpoint = models.CharField(max_length=255)
    request_data = models.JSONField(null=True, blank=True)
    response_data = models.JSONField(null=True, blank=True)
    status_code = models.IntegerField()
    response_time_ms = models.IntegerField()
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'management_gateway_logs'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.gateway.name} - {self.endpoint} - {self.status_code}"


# ============================================================================
# SYSTEM SETTINGS MODEL
# ============================================================================

class SystemSetting(models.Model):
    """System-wide settings shared across all applications."""
    
    SETTING_CATEGORIES = [
        ('general', 'General Settings'),
        ('security', 'Security Settings'),
        ('notifications', 'Notification Settings'),
        ('system', 'System Settings'),
        ('trader', 'Trader App Settings'),
        ('authority', 'Authority Portal Settings'),
        ('admin', 'Admin Portal Settings'),
    ]
    
    DATA_TYPES = [
        ('boolean', 'Boolean (True/False)'),
        ('integer', 'Integer'),
        ('string', 'String'),
        ('json', 'JSON Object'),
    ]
    
    key = models.CharField(max_length=100, unique=True)
    value = models.JSONField(default=None, null=True, blank=True)
    data_type = models.CharField(max_length=20, choices=DATA_TYPES, default='boolean')
    category = models.CharField(max_length=50, choices=SETTING_CATEGORIES, default='general')
    
    display_name = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    placeholder = models.CharField(max_length=200, blank=True)
    options = models.JSONField(default=list, blank=True)
    
    is_active = models.BooleanField(default=True)
    is_editable = models.BooleanField(default=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        AuthorityProfile,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='updated_settings'
    )
    
    class Meta:
        db_table = 'system_settings'
        ordering = ['category', 'key']
    
    def __str__(self):
        return f"{self.key}: {self.value}"
    
    def get_value(self):
        if self.data_type == 'boolean':
            return bool(self.value)
        elif self.data_type == 'integer':
            return int(self.value) if self.value else 0
        elif self.data_type == 'string':
            return str(self.value) if self.value else ''
        return self.value


class SystemSettingHistory(models.Model):
    """Track changes to system settings"""
    
    setting = models.ForeignKey(SystemSetting, on_delete=models.CASCADE, related_name='history')
    old_value = models.JSONField(null=True, blank=True)
    new_value = models.JSONField(null=True, blank=True)
    changed_by = models.ForeignKey(AuthorityProfile, on_delete=models.SET_NULL, null=True)
    changed_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    
    class Meta:
        db_table = 'system_settings_history'
        ordering = ['-changed_at']
    
    def __str__(self):
        return f"{self.setting.key} changed at {self.changed_at}"