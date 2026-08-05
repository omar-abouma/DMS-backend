# apps/engagement/models.py - CORRECTED VERSION
# UPDATED FOR FIXED LEVY SYSTEM - NO DECLARATION
# CORRECTED: Removed admin_notes, added escalation tracking
# FIXED: ForeignKey references to AuthorityProfile

from django.db import models
from django.utils import timezone
from django.core.validators import MinLengthValidator
from apps.core.models import TraderProfile, AuthorityProfile, Zone


class Appeal(models.Model):
    """
    Appeal Model - For excuse requests and trader complaints.
    
    UPDATED FOR FIXED LEVY SYSTEM:
    - Primary use: Excuse requests for missed payments
    - Supports multiple affected days
    - Links to Excuse model when approved
    - Tracks override details
    - No declaration or DailyPaymentRecord dependencies
    
    ESCALATION FLOW:
    - Level 0: Staff review
    - Level 1: Supervisor review (FINAL decision)
    - No admin involvement
    """
    
    # ============================================
    # APPEAL TYPES (Simplified for fixed levy)
    # ============================================
    APPEAL_TYPES = [
        ('excuse_request', 'Excuse Request'),           # PRIMARY
        ('wrong_levy', 'Wrong Levy Amount'),
        ('wrong_penalty', 'Wrong Penalty'),
        ('payment_not_recorded', 'Payment Not Recorded'),
        ('duplicate_payment', 'Duplicate Payment'),
        ('wrong_category', 'Wrong Category'),
        ('harassment', 'Harassment Complaint'),
        ('other', 'Other')
    ]
    
    # ============================================
    # APPEAL STATUS
    # ============================================
    APPEAL_STATUS = [
        ('pending', 'Pending'),
        ('under_review', 'Under Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('resolved', 'Resolved'),
        ('auto_resolved', 'Auto-Resolved')
    ]
    
    # ============================================
    # PRIORITY CHOICES
    # ============================================
    PRIORITY_CHOICES = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('urgent', 'Urgent')
    ]
    
    # ============================================
    # FIELDS
    # ============================================
    trader = models.ForeignKey(
        TraderProfile, 
        on_delete=models.CASCADE, 
        related_name='appeals'
    )
    appeal_type = models.CharField(max_length=30, choices=APPEAL_TYPES)
    written_reason = models.TextField(
        validators=[MinLengthValidator(10, "Reason must be at least 10 characters")]
    )
    evidence = models.FileField(
        upload_to='appeals/evidence/%Y/%m/%d/', 
        null=True, 
        blank=True
    )
    
    # ============================================
    # Multiple affected days for excuse requests
    # ============================================
    affected_days = models.JSONField(
        default=list,
        blank=True,
        help_text="List of dates affected by this appeal (YYYY-MM-DD)"
    )
    
    # ============================================
    # STATUS & RESOLUTION
    # ============================================
    status = models.CharField(max_length=20, choices=APPEAL_STATUS, default='pending')
    
    # ✅ KEPT: Resolution shown to trader
    resolution = models.TextField(blank=True, null=True)
    
    # ❌ REMOVED: admin_notes - Not needed (admin not involved)
    # admin_notes = models.TextField(blank=True, null=True)  # DELETED
    
    resolved_by = models.ForeignKey(
        'core.AuthorityProfile',  # ✅ FIXED: Use 'core.AuthorityProfile'
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='resolved_appeals'
    )
    
    submitted_date = models.DateTimeField(auto_now_add=True)
    updated_date = models.DateTimeField(auto_now=True)
    resolved_date = models.DateTimeField(null=True, blank=True)
    
    # ============================================
    # AUTO-RESOLUTION TRACKING
    # ============================================
    auto_resolved = models.BooleanField(default=False)
    auto_resolve_reason = models.CharField(max_length=200, null=True, blank=True)
    auto_resolve_confidence = models.FloatField(
        null=True, 
        blank=True,
        help_text="Confidence score for auto-resolution (0-1)"
    )
    
    # ============================================
    # NOTIFICATION TRACKING
    # ============================================
    sms_sent = models.BooleanField(default=False)
    email_sent = models.BooleanField(default=False)
    
    # ============================================
    # PRIORITY AND ESCALATION
    # ============================================
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default='medium')
    
    # Escalation tracking
    escalation_level = models.IntegerField(
        default=0,
        help_text="0=Staff level, 1=Supervisor level (FINAL)"
    )
    escalated_at = models.DateTimeField(null=True, blank=True)
    
    # ✅ NEW: Reason for escalation (provided by staff)
    escalation_reason = models.TextField(
        blank=True, 
        null=True,
        help_text="Reason provided by staff when escalating to supervisor"
    )
    
    # ✅ NEW: Who escalated the appeal
    escalated_by = models.ForeignKey(
        'core.AuthorityProfile',  # ✅ FIXED: Use 'core.AuthorityProfile'
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='escalated_appeals',
        help_text="Staff who escalated this appeal"
    )
    
    submitted_to_authority_at = models.DateTimeField(
        null=True, 
        blank=True,
        help_text="When the appeal was sent to authority for review"
    )
    
    # ============================================
    # Link to Excuse (when approved)
    # ============================================
    excuse = models.ForeignKey(
        'trading.Excuse',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='appeals',
        help_text="The excuse generated from this appeal (if approved)"
    )
    
    # ============================================
    # Override tracking
    # ============================================
    override_applied = models.BooleanField(
        default=False,
        help_text="Whether an override was applied when resolving this appeal"
    )
    override_type = models.CharField(
        max_length=30,
        blank=True,
        help_text="Type of override applied: 'excuse', 'category_change', 'penalty_waiver', 'payment_recorded'"
    )
    override_details = models.JSONField(
        default=dict,
        blank=True,
        help_text="Details of the override applied"
    )
    
    # ============================================
    # Trader history snapshot
    # ============================================
    trader_history_snapshot = models.JSONField(
        default=dict,
        blank=True,
        help_text="Snapshot of trader's stats at time of appeal"
    )
    
    # ============================================
    # Audit log
    # ============================================
    audit_log = models.JSONField(
        default=list,
        blank=True,
        help_text="Timeline of all actions on this appeal"
    )
    
    # ============================================
    # Resolution time tracking
    # ============================================
    resolution_time_minutes = models.IntegerField(
        null=True, 
        blank=True,
        help_text="Minutes taken to resolve the appeal"
    )
    
    class Meta:
        db_table = 'appeals'
        ordering = ['-submitted_date']
        indexes = [
            models.Index(fields=['trader', 'status']),
            models.Index(fields=['appeal_type', 'status']),
            models.Index(fields=['submitted_date']),
            models.Index(fields=['status', 'priority']),
            models.Index(fields=['escalation_level']),  # ✅ NEW
            models.Index(fields=['escalated_by']),  # ✅ NEW
        ]
    
    def __str__(self):
        return f"Appeal {self.id} - {self.trader.trader_id_code} - {self.appeal_type}"
    
    # ============================================
    # HELPER METHODS
    # ============================================
    
    def is_excuse_request(self):
        """Check if this is an excuse request"""
        return self.appeal_type == 'excuse_request'
    
    def get_affected_days_list(self):
        """Get affected days as date objects"""
        from datetime import datetime
        if not self.affected_days:
            return []
        return [datetime.strptime(d, '%Y-%m-%d').date() for d in self.affected_days]
    
    def add_audit_log(self, action, user=None, details=None):
        """Add entry to audit log"""
        entry = {
            'action': action,
            'user': user.full_name if user else 'System',
            'user_id': user.id if user else None,
            'timestamp': timezone.now().isoformat(),
            'details': details or {}
        }
        self.audit_log.append(entry)
        self.save(update_fields=['audit_log'])
    
    def approve(self, resolved_by=None, resolution=None):
        """Approve the appeal"""
        self.status = 'approved'
        self.resolution = resolution
        self.resolved_by = resolved_by
        self.resolved_date = timezone.now()
        self.save()
        
        if self.submitted_date and self.resolved_date:
            delta = self.resolved_date - self.submitted_date
            self.resolution_time_minutes = int(delta.total_seconds() / 60)
            self.save(update_fields=['resolution_time_minutes'])
    
    def reject(self, resolved_by=None, resolution=None):
        """Reject the appeal"""
        self.status = 'rejected'
        self.resolution = resolution
        self.resolved_by = resolved_by
        self.resolved_date = timezone.now()
        self.save()
        
        if self.submitted_date and self.resolved_date:
            delta = self.resolved_date - self.submitted_date
            self.resolution_time_minutes = int(delta.total_seconds() / 60)
            self.save(update_fields=['resolution_time_minutes'])
    
    def auto_approve(self, reason, confidence=0.0):
        """Auto-approve the appeal"""
        self.status = 'auto_resolved'
        self.auto_resolved = True
        self.auto_resolve_reason = reason
        self.auto_resolve_confidence = confidence
        self.resolved_date = timezone.now()
        self.save()
        
        if self.submitted_date and self.resolved_date:
            delta = self.resolved_date - self.submitted_date
            self.resolution_time_minutes = int(delta.total_seconds() / 60)
            self.save(update_fields=['resolution_time_minutes'])
    
    def escalate(self, escalated_by=None, reason=None):
        """
        Escalate the appeal to supervisor.
        
        Args:
            escalated_by: AuthorityProfile who is escalating
            reason: Reason for escalation
        
        Returns:
            bool: True if escalation was successful
        """
        # ✅ Check max escalation level (2 levels max)
        if self.escalation_level >= 2:
            return False
        
        self.escalation_level += 1
        self.escalated_at = timezone.now()
        self.status = 'under_review'
        
        if escalated_by:
            self.escalated_by = escalated_by
        
        if reason:
            self.escalation_reason = reason
        
        self.save()
        
        # Add to audit log
        self.add_audit_log(
            action='escalated',
            user=escalated_by.user if escalated_by else None,
            details={
                'level': self.escalation_level,
                'reason': reason
            }
        )
        
        return True
    
    def send_to_authority(self):
        """Send appeal to authority for review"""
        self.status = 'under_review'
        self.submitted_to_authority_at = timezone.now()
        self.save()
    
    def take_snapshot(self):
        """Take a snapshot of trader's current stats"""
        trader = self.trader
        self.trader_history_snapshot = {
            'category': trader.category,
            'fixed_daily_levy': float(trader.fixed_daily_levy),
            'fixed_monthly_levy': float(trader.fixed_monthly_levy),
            'total_days_paid': trader.total_days_paid,
            'total_days_excused': trader.total_days_excused,
            'current_month_days_paid': trader.current_month_days_paid,
            'current_month_days_excused': trader.current_month_days_excused,
            'last_payment_date': trader.last_payment_date.isoformat() if trader.last_payment_date else None,
            'estimated_sales': float(trader.estimated_sales) if trader.estimated_sales else None,
            'business_type': trader.business_type,
            'physical_setup': trader.physical_setup,
            'location': trader.location,
            'assigned_zone': trader.assigned_zone,
            'status': trader.status,
        }
        self.save(update_fields=['trader_history_snapshot'])
    
    def get_escalated_by_name(self):
        """Get name of person who escalated"""
        if self.escalated_by:
            return self.escalated_by.full_name
        return None
    
    def get_supervisor_for_appeal(self):
        """
        Get the supervisor who should review this appeal.
        
        Priority:
        1. Direct supervisor (supervisor_id)
        2. Zone supervisor (zone.supervisor)
        """
        # Check if escalated by has direct supervisor
        if self.escalated_by:
            supervisor = self.escalated_by.get_supervisor()
            if supervisor:
                return supervisor
        
        # Check zone supervisor
        if self.trader.assigned_zone:
            try:
                zone = Zone.objects.get(name=self.trader.assigned_zone)
                if zone.supervisor:
                    return zone.supervisor
            except Zone.DoesNotExist:
                pass
        
        return None
    
    def is_at_max_escalation(self):
        """Check if appeal is at maximum escalation level"""
        return self.escalation_level >= 2


# ============================================
# EXCUSE RULE (Sheria za Msamaha)
# ============================================

class ExcuseRule(models.Model):
    """
    Rules for auto-approving excuse requests.
    NEW: Simplified for fixed levy system.
    """
    
    RULE_TYPES = [
        ('first_time', 'First Time Excuser'),
        ('good_history', 'Good History'),
        ('valid_reason', 'Valid Reason'),
        ('weekend_holiday', 'Weekend/Holiday'),
        ('emergency', 'Emergency'),
    ]
    
    rule_type = models.CharField(max_length=20, choices=RULE_TYPES, unique=True)
    description = models.TextField()
    conditions = models.JSONField(
        default=dict,
        help_text="Conditions for this rule to apply"
    )
    auto_approve = models.BooleanField(
        default=True,
        help_text="Whether this rule auto-approves or just recommends"
    )
    priority = models.IntegerField(
        default=0,
        help_text="Higher priority rules are checked first"
    )
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        'core.AuthorityProfile',  # ✅ FIXED: Use 'core.AuthorityProfile'
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True,
        related_name='created_excuse_rules'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'excuse_rules'
        ordering = ['-priority', 'created_at']
    
    def __str__(self):
        return f"{self.get_rule_type_display()} - {'Active' if self.is_active else 'Inactive'}"
    
    def get_rule_type_display(self):
        return dict(self.RULE_TYPES).get(self.rule_type, self.rule_type)


# ============================================
# NEWS CATEGORY (No changes)
# ============================================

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


# ============================================
# NEWS (No changes)
# ============================================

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
    image = models.ImageField(upload_to='news/images/%Y/%m/', null=True, blank=True)
    author = models.ForeignKey(
        'core.AuthorityProfile',  # ✅ FIXED: Use 'core.AuthorityProfile'
        on_delete=models.SET_NULL, 
        null=True, 
        related_name='authored_news'
    )
    is_published = models.BooleanField(default=False)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    view_count = models.IntegerField(default=0)
    priority = models.CharField(max_length=10, choices=NEWS_PRIORITY, default='normal')
    send_notification = models.BooleanField(default=False)
    notification_sent = models.BooleanField(default=False)
    schedule_publish = models.BooleanField(default=False)
    scheduled_publish_at = models.DateTimeField(null=True, blank=True)
    expiry_date = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        db_table = 'news'
        ordering = ['-published_at', '-created_at']
        verbose_name_plural = 'News'
    
    def __str__(self):
        return self.title


# ============================================
# NEWS READ STATUS (No changes)
# ============================================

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


# ============================================
# AUTO RESOLVE RULES (UPDATED)
# ============================================

class AutoResolveRule(models.Model):
    """Rules for auto-resolving appeals - UPDATED for fixed levy"""
    
    RULE_TYPES = [
        ('category', 'Category Mismatch'),
        ('payment', 'Payment Not Recorded'),
        ('penalty', 'Wrong Penalty'),
        ('duplicate', 'Duplicate Payment'),
        ('excuse', 'Excuse Request'),
        ('first_time_excuse', 'First Time Excuse'),
        ('good_history', 'Good History'),
    ]
    
    rule_type = models.CharField(max_length=20, choices=RULE_TYPES)
    description = models.TextField()
    conditions = models.JSONField(default=dict)
    action_taken = models.CharField(max_length=200)
    priority = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        'core.AuthorityProfile',  # ✅ FIXED: Use 'core.AuthorityProfile'
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='created_rules'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'auto_resolve_rules'
        ordering = ['-priority', 'created_at']
    
    def __str__(self):
        return f"Rule: {self.get_rule_type_display()}"
    
    def get_rule_type_display(self):
        return dict(self.RULE_TYPES).get(self.rule_type, self.rule_type)


# ============================================
# APPEAL RESPONSE (No changes)
# ============================================

class AppealResponse(models.Model):
    """Template responses for appeals to speed up resolution"""
    
    name = models.CharField(max_length=100)
    content = models.TextField()
    appeal_types = models.JSONField(default=list)
    created_by = models.ForeignKey(
        'core.AuthorityProfile',  # ✅ FIXED: Use 'core.AuthorityProfile'
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'appeal_responses'
    
    def __str__(self):
        return self.name


# ============================================
# NOTIFICATION TEMPLATE (No changes)
# ============================================

class NotificationTemplate(models.Model):
    """Templates for notifications (SMS/Email)"""
    
    TEMPLATE_TYPES = [
        ('appeal_submitted', 'Appeal Submitted'),
        ('appeal_resolved', 'Appeal Resolved'),
        ('excuse_approved', 'Excuse Approved'),
        ('excuse_rejected', 'Excuse Rejected'),
        ('excuse_auto_approved', 'Excuse Auto-Approved'),
        ('excuse_pending_review', 'Excuse Pending Review'),
        ('payment_reminder', 'Payment Reminder'),
        ('news_alert', 'News Alert'),
        ('welcome', 'Welcome Message'),
        ('enforcement_warning', 'Enforcement Warning'),
        ('penalty_applied', 'Penalty Applied'),
    ]
    
    name = models.CharField(max_length=100)
    template_type = models.CharField(max_length=30, choices=TEMPLATE_TYPES, unique=True)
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


# ============================================
# SUMMARY OF CHANGES
# ============================================
"""
CHANGES MADE:

1. ❌ REMOVED: admin_notes field (not needed - admin not involved in appeals)

2. ✅ ADDED: escalation_reason field
   - Reason provided by staff when escalating to supervisor

3. ✅ ADDED: escalated_by field
   - ForeignKey to AuthorityProfile who escalated the appeal

4. ✅ UPDATED: escalate() method
   - Now accepts escalated_by and reason parameters
   - Checks max escalation level (2 levels max)
   - Adds to audit log

5. ✅ ADDED: get_supervisor_for_appeal() method
   - Priority: direct supervisor → zone supervisor
   - Returns the supervisor who should review the appeal

6. ✅ ADDED: is_at_max_escalation() method
   - Checks if appeal is at maximum escalation level

7. ✅ ADDED: get_escalated_by_name() method
   - Returns name of person who escalated

8. ✅ UPDATED: Meta.indexes
   - Added indexes for escalation_level and escalated_by

9. ✅ UPDATED: All ForeignKey references to use 'core.AuthorityProfile'
   - Fixes the import error

10. ✅ UPDATED: Docstrings to reflect escalation flow
    - Level 0: Staff review
    - Level 1: Supervisor review (FINAL)
"""