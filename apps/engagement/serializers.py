# apps/engagement/serializers.py - COMPLETE CORRECTED VERSION
# UPDATED FOR FIXED LEVY SYSTEM - NO DECLARATION
# CORRECTED: Removed admin_notes, added escalation tracking

from rest_framework import serializers
from .models import (
    Appeal, NewsCategory, News, NewsReadStatus,
    AutoResolveRule, AppealResponse, NotificationTemplate, ExcuseRule
)
from apps.core.models import TraderProfile, AuthorityProfile, Zone


# ============================================
# APPEAL SERIALIZERS - CORRECTED
# ============================================

class AppealSubmitSerializer(serializers.Serializer):
    """Serializer for submitting an appeal/excuse request"""
    appeal_type = serializers.ChoiceField(choices=Appeal.APPEAL_TYPES)
    written_reason = serializers.CharField(max_length=2000)
    evidence = serializers.FileField(required=False, allow_null=True)
    affected_days = serializers.ListField(
        child=serializers.DateField(),
        required=False,
        help_text="List of affected dates (YYYY-MM-DD) for excuse requests"
    )
    
    def validate_written_reason(self, value):
        if len(value.strip()) < 10:
            raise serializers.ValidationError("Reason must be at least 10 characters")
        return value.strip()
    
    def validate_affected_days(self, value):
        if value:
            from datetime import date
            today = date.today()
            for d in value:
                if d > today:
                    raise serializers.ValidationError(f"Cannot request excuse for future date: {d}")
        return value
    
    def validate(self, data):
        if data.get('appeal_type') == 'excuse_request':
            if len(data.get('written_reason', '').strip()) < 20:
                raise serializers.ValidationError({
                    'written_reason': 'Please provide detailed reason for your excuse request (minimum 20 characters)'
                })
        return data


class AppealEscalateSerializer(serializers.Serializer):
    """NEW: Serializer for escalating an appeal to supervisor"""
    reason = serializers.CharField(
        max_length=500,
        required=True,
        help_text="Reason for escalating to supervisor"
    )
    
    def validate_reason(self, value):
        if len(value.strip()) < 10:
            raise serializers.ValidationError("Reason must be at least 10 characters")
        return value.strip()


class AppealListSerializer(serializers.ModelSerializer):
    """Serializer for listing appeals - UPDATED with escalation fields"""
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    trader_zone = serializers.CharField(source='trader.assigned_zone', read_only=True)
    appeal_type_display = serializers.CharField(source='get_appeal_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    formatted_submitted_date = serializers.SerializerMethodField()
    has_evidence = serializers.SerializerMethodField()
    is_excuse_request = serializers.SerializerMethodField()
    affected_days_count = serializers.SerializerMethodField()
    override_applied_display = serializers.SerializerMethodField()
    escalated_by_name = serializers.SerializerMethodField()
    can_escalate = serializers.SerializerMethodField()
    can_resolve = serializers.SerializerMethodField()
    
    class Meta:
        model = Appeal
        fields = [
            'id', 'trader_name', 'trader_id', 'trader_zone',
            'appeal_type', 'appeal_type_display',
            'written_reason', 'status', 'status_display',
            'priority', 'priority_display',
            'submitted_date', 'formatted_submitted_date',
            'has_evidence', 'escalation_level', 'escalated_at',
            'escalated_by_name', 'can_escalate', 'can_resolve',
            'auto_resolved', 'affected_days', 'affected_days_count',
            'is_excuse_request', 'override_applied', 'override_type',
            'override_applied_display'
        ]
    
    def get_formatted_submitted_date(self, obj):
        return obj.submitted_date.strftime("%d %B %Y, %H:%M")
    
    def get_has_evidence(self, obj):
        return bool(obj.evidence)
    
    def get_is_excuse_request(self, obj):
        return obj.appeal_type == 'excuse_request'
    
    def get_affected_days_count(self, obj):
        return len(obj.affected_days) if obj.affected_days else 0
    
    def get_override_applied_display(self, obj):
        return "Yes" if obj.override_applied else "No"
    
    def get_escalated_by_name(self, obj):
        return obj.get_escalated_by_name()
    
    def get_can_escalate(self, obj):
        """Check if appeal can be escalated (for staff view)"""
        # Can only escalate if:
        # 1. Not at max escalation (level < 2)
        # 2. Status is pending or under_review
        # 3. Not already escalated to supervisor (level < 1)
        return (
            obj.escalation_level < 1 and
            obj.status in ['pending', 'under_review']
        )
    
    def get_can_resolve(self, obj):
        """Check if appeal can be resolved (for staff/supervisor view)"""
        # Can only resolve if:
        # 1. Status is pending or under_review
        # 2. Not auto-resolved
        return (
            obj.status in ['pending', 'under_review'] and
            not obj.auto_resolved
        )


class AppealDetailSerializer(serializers.ModelSerializer):
    """Serializer for appeal details - UPDATED with escalation fields"""
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    trader_phone = serializers.CharField(source='trader.user.phone_number', read_only=True)
    trader_email = serializers.EmailField(source='trader.user.email', read_only=True)
    trader_zone = serializers.CharField(source='trader.assigned_zone', read_only=True)
    
    resolved_by_name = serializers.CharField(
        source='resolved_by.user.full_name', 
        read_only=True, 
        allow_null=True
    )
    
    escalated_by_name = serializers.SerializerMethodField()
    supervisor_name = serializers.SerializerMethodField()
    
    appeal_type_display = serializers.CharField(source='get_appeal_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    
    formatted_submitted_date = serializers.SerializerMethodField()
    formatted_resolved_date = serializers.SerializerMethodField()
    formatted_updated_date = serializers.SerializerMethodField()
    formatted_escalated_at = serializers.SerializerMethodField()
    
    evidence_url = serializers.SerializerMethodField()
    is_excuse_request = serializers.SerializerMethodField()
    affected_days_count = serializers.SerializerMethodField()
    override_type_display = serializers.SerializerMethodField()
    
    can_escalate = serializers.SerializerMethodField()
    can_resolve = serializers.SerializerMethodField()
    is_at_max_escalation = serializers.SerializerMethodField()
    
    class Meta:
        model = Appeal
        fields = [
            'id', 'appeal_type', 'appeal_type_display', 'written_reason',
            'evidence', 'evidence_url', 'status', 'status_display',
            'priority', 'priority_display',
            # ❌ REMOVED: 'admin_notes'
            'resolution',  # ✅ KEPT
            'submitted_date', 'formatted_submitted_date',
            'resolved_date', 'formatted_resolved_date',
            'updated_date', 'formatted_updated_date',
            'resolved_by', 'resolved_by_name',
            'auto_resolved', 'auto_resolve_reason', 'auto_resolve_confidence',
            # ✅ ADDED: Escalation fields
            'escalation_level', 'escalated_at', 'formatted_escalated_at',
            'escalation_reason', 'escalated_by', 'escalated_by_name',
            'supervisor_name', 'is_at_max_escalation',
            'can_escalate', 'can_resolve',
            'submitted_to_authority_at',
            'trader', 'trader_name', 'trader_id', 'trader_phone', 
            'trader_email', 'trader_zone',
            'affected_days', 'affected_days_count', 'is_excuse_request',
            'override_applied', 'override_type', 'override_type_display', 
            'override_details',
            'trader_history_snapshot', 'audit_log', 'resolution_time_minutes'
        ]
        read_only_fields = ['id', 'submitted_date', 'updated_date']
    
    def get_formatted_submitted_date(self, obj):
        return obj.submitted_date.strftime("%d %B %Y, %H:%M")
    
    def get_formatted_resolved_date(self, obj):
        if obj.resolved_date:
            return obj.resolved_date.strftime("%d %B %Y, %H:%M")
        return None
    
    def get_formatted_updated_date(self, obj):
        return obj.updated_date.strftime("%d %B %Y, %H:%M")
    
    def get_formatted_escalated_at(self, obj):
        if obj.escalated_at:
            return obj.escalated_at.strftime("%d %B %Y, %H:%M")
        return None
    
    def get_evidence_url(self, obj):
        if obj.evidence:
            return obj.evidence.url
        return None
    
    def get_is_excuse_request(self, obj):
        return obj.appeal_type == 'excuse_request'
    
    def get_affected_days_count(self, obj):
        return len(obj.affected_days) if obj.affected_days else 0
    
    def get_override_type_display(self, obj):
        type_map = {
            'excuse': 'Excuse Granted',
            'category_change': 'Category Changed',
            'penalty_waiver': 'Penalty Waived',
            'payment_recorded': 'Payment Recorded',
            'duplicate_resolved': 'Duplicate Resolved'
        }
        return type_map.get(obj.override_type, obj.override_type or 'None')
    
    def get_escalated_by_name(self, obj):
        return obj.get_escalated_by_name()
    
    def get_supervisor_name(self, obj):
        supervisor = obj.get_supervisor_for_appeal()
        return supervisor.full_name if supervisor else None
    
    def get_can_escalate(self, obj):
        """Check if appeal can be escalated (for staff view)"""
        return (
            obj.escalation_level < 1 and
            obj.status in ['pending', 'under_review'] and
            not obj.auto_resolved
        )
    
    def get_can_resolve(self, obj):
        """Check if appeal can be resolved (for staff/supervisor view)"""
        return (
            obj.status in ['pending', 'under_review'] and
            not obj.auto_resolved
        )
    
    def get_is_at_max_escalation(self, obj):
        return obj.is_at_max_escalation()


class AppealResolveSerializer(serializers.Serializer):
    """
    Serializer for resolving an appeal.
    
    ✅ CORRECTED: No admin_notes field
    ✅ Staff/Supervisor only needs resolution and status
    """
    resolution = serializers.CharField(max_length=2000)
    status = serializers.ChoiceField(choices=['approved', 'rejected'])
    
    # ❌ REMOVED: admin_notes - Not needed
    # admin_notes = serializers.CharField(required=False, allow_blank=True)
    
    # ✅ KEPT: Override options (useful for special cases)
    apply_override = serializers.BooleanField(required=False, default=False)
    override_type = serializers.ChoiceField(
        choices=[
            ('none', 'No Override'),
            ('excuse', 'Grant Excuse'),
            ('category_change', 'Change Category'),
            ('penalty_waiver', 'Waive Penalty')
        ],
        required=False,
        default='none'
    )
    override_details = serializers.JSONField(required=False, allow_null=True)
    
    def validate_resolution(self, value):
        if len(value.strip()) < 10:
            raise serializers.ValidationError("Resolution must be at least 10 characters")
        return value.strip()
    
    def validate(self, data):
        if data.get('apply_override') and data.get('override_type') == 'none':
            raise serializers.ValidationError({
                'override_type': 'Please select an override type when apply_override is True'
            })
        return data


class BulkResolveSerializer(serializers.Serializer):
    """Serializer for bulk resolving appeals"""
    appeal_ids = serializers.ListField(
        child=serializers.IntegerField(),
        min_length=1,
        help_text="List of appeal IDs to resolve"
    )
    status = serializers.ChoiceField(choices=['approved', 'rejected'])
    resolution = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    
    # ❌ REMOVED: admin_notes - Not needed for bulk resolve
    
    def validate_appeal_ids(self, value):
        if not value:
            raise serializers.ValidationError("At least one appeal ID is required")
        return value


# ============================================
# EXCUSE RULE SERIALIZERS
# ============================================

class ExcuseRuleSerializer(serializers.ModelSerializer):
    """Serializer for excuse rules"""
    rule_type_display = serializers.CharField(source='get_rule_type_display', read_only=True)
    
    class Meta:
        model = ExcuseRule
        fields = [
            'id', 'rule_type', 'rule_type_display', 'description',
            'conditions', 'auto_approve', 'priority', 'is_active',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class ExcuseRuleCreateSerializer(serializers.Serializer):
    """Serializer for creating/updating excuse rules"""
    rule_type = serializers.ChoiceField(choices=ExcuseRule.RULE_TYPES)
    description = serializers.CharField()
    conditions = serializers.JSONField(required=False, default=dict)
    auto_approve = serializers.BooleanField(required=False, default=True)
    priority = serializers.IntegerField(required=False, default=0)
    is_active = serializers.BooleanField(required=False, default=True)


# ============================================
# NEWS SERIALIZERS (No changes)
# ============================================

class NewsCategorySerializer(serializers.ModelSerializer):
    """Serializer for news categories"""
    class Meta:
        model = NewsCategory
        fields = ['id', 'name', 'description', 'icon', 'display_order', 'is_active']
        read_only_fields = ['id', 'created_at']


class NewsListSerializer(serializers.ModelSerializer):
    """Serializer for listing news - UPDATED with is_read and image_url"""
    category_name = serializers.CharField(source='category.name', read_only=True, allow_null=True)
    author_name = serializers.CharField(source='author.user.full_name', read_only=True, allow_null=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    is_read = serializers.SerializerMethodField()
    formatted_published_at = serializers.SerializerMethodField()
    image_url = serializers.SerializerMethodField()
    
    class Meta:
        model = News
        fields = [
            'id', 'title', 'summary', 'content', 'category_name', 'priority', 
            'priority_display', 'image', 'image_url', 'published_at', 
            'formatted_published_at', 'view_count', 'is_read', 'author_name'
        ]
    
    def get_formatted_published_at(self, obj):
        if obj.published_at:
            return obj.published_at.strftime("%d %B %Y")
        return "Not published"
    
    def get_image_url(self, obj):
        if obj.image and hasattr(obj.image, 'url'):
            return obj.image.url
        return None
    
    def get_is_read(self, obj):
        return getattr(obj, '_is_read', False)


class NewsDetailSerializer(serializers.ModelSerializer):
    """Serializer for news details - UPDATED with image_url"""
    category_name = serializers.CharField(source='category.name', read_only=True, allow_null=True)
    author_name = serializers.CharField(source='author.user.full_name', read_only=True, allow_null=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    formatted_published_at = serializers.SerializerMethodField()
    formatted_created_at = serializers.SerializerMethodField()
    image_url = serializers.SerializerMethodField()
    
    class Meta:
        model = News
        fields = [
            'id', 'title', 'summary', 'content', 'category_name', 'priority', 
            'priority_display', 'image', 'image_url', 'author_name', 
            'published_at', 'formatted_published_at', 'created_at', 
            'formatted_created_at', 'view_count', 'send_notification',
            'notification_sent', 'schedule_publish', 'scheduled_publish_at', 'expiry_date'
        ]
    
    def get_formatted_published_at(self, obj):
        if obj.published_at:
            return obj.published_at.strftime("%d %B %Y, %H:%M")
        return "Not published"
    
    def get_formatted_created_at(self, obj):
        return obj.created_at.strftime("%d %B %Y, %H:%M")
    
    def get_image_url(self, obj):
        if obj.image and hasattr(obj.image, 'url'):
            return obj.image.url
        return None


class NewsCreateSerializer(serializers.Serializer):
    """Serializer for creating news (Authority only)"""
    title = serializers.CharField(max_length=200)
    summary = serializers.CharField(max_length=500, required=False, allow_blank=True)
    content = serializers.CharField()
    category_id = serializers.IntegerField(required=False, allow_null=True)
    image = serializers.ImageField(required=False, allow_null=True)
    priority = serializers.ChoiceField(choices=['normal', 'important', 'urgent'], required=False, default='normal')
    is_published = serializers.BooleanField(required=False, default=False)
    send_notification = serializers.BooleanField(required=False, default=False)
    schedule_publish = serializers.BooleanField(required=False, default=False)
    scheduled_publish_at = serializers.DateTimeField(required=False, allow_null=True)
    expiry_date = serializers.DateTimeField(required=False, allow_null=True)
    
    def validate_category_id(self, value):
        if value:
            try:
                NewsCategory.objects.get(id=value, is_active=True)
            except NewsCategory.DoesNotExist:
                raise serializers.ValidationError("Category not found or inactive")
        return value
    
    def validate_scheduled_publish_at(self, value):
        from django.utils import timezone
        if value and value < timezone.now():
            raise serializers.ValidationError("Scheduled publish date cannot be in the past")
        return value


class NewsUpdateSerializer(serializers.Serializer):
    """Serializer for updating news (Authority only)"""
    title = serializers.CharField(max_length=200, required=False)
    summary = serializers.CharField(max_length=500, required=False, allow_blank=True)
    content = serializers.CharField(required=False)
    category_id = serializers.IntegerField(required=False, allow_null=True)
    image = serializers.ImageField(required=False, allow_null=True)
    priority = serializers.ChoiceField(choices=['normal', 'important', 'urgent'], required=False)
    is_published = serializers.BooleanField(required=False)
    send_notification = serializers.BooleanField(required=False)
    schedule_publish = serializers.BooleanField(required=False)
    scheduled_publish_at = serializers.DateTimeField(required=False, allow_null=True)
    expiry_date = serializers.DateTimeField(required=False, allow_null=True)
    
    def validate_category_id(self, value):
        if value:
            try:
                NewsCategory.objects.get(id=value, is_active=True)
            except NewsCategory.DoesNotExist:
                raise serializers.ValidationError("Category not found or inactive")
        return value


class NewsReadSerializer(serializers.Serializer):
    """Serializer for marking news as read"""
    news_id = serializers.IntegerField()


# ============================================
# AUTO RESOLVE RULE SERIALIZERS
# ============================================

class AutoResolveRuleSerializer(serializers.ModelSerializer):
    """Serializer for auto-resolve rules"""
    rule_type_display = serializers.CharField(source='get_rule_type_display', read_only=True)
    created_by_name = serializers.CharField(source='created_by.user.full_name', read_only=True, allow_null=True)
    formatted_created_at = serializers.SerializerMethodField()
    
    class Meta:
        model = AutoResolveRule
        fields = [
            'id', 'rule_type', 'rule_type_display', 'description', 'conditions',
            'action_taken', 'priority', 'is_active', 'created_by', 'created_by_name',
            'created_at', 'formatted_created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_formatted_created_at(self, obj):
        return obj.created_at.strftime("%d %B %Y, %H:%M")


class AutoResolveRuleCreateSerializer(serializers.Serializer):
    """Serializer for creating auto-resolve rules"""
    rule_type = serializers.ChoiceField(
        choices=[
            ('category', 'Category Mismatch'),
            ('payment', 'Payment Not Recorded'),
            ('penalty', 'Wrong Penalty'),
            ('duplicate', 'Duplicate Payment'),
            ('excuse', 'Excuse Request'),
            ('first_time_excuse', 'First Time Excuse'),
            ('good_history', 'Good History')
        ]
    )
    description = serializers.CharField()
    conditions = serializers.JSONField()
    action_taken = serializers.CharField(max_length=200)
    priority = serializers.IntegerField(required=False, default=0)
    is_active = serializers.BooleanField(required=False, default=True)


# ============================================
# APPEAL RESPONSE SERIALIZER
# ============================================

class AppealResponseSerializer(serializers.ModelSerializer):
    """Serializer for appeal response templates"""
    appeal_types_display = serializers.SerializerMethodField()
    created_by_name = serializers.CharField(source='created_by.user.full_name', read_only=True, allow_null=True)
    
    class Meta:
        model = AppealResponse
        fields = [
            'id', 'name', 'content', 'appeal_types', 'appeal_types_display',
            'created_by', 'created_by_name', 'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_appeal_types_display(self, obj):
        type_map = dict(Appeal.APPEAL_TYPES)
        return [type_map.get(t, t) for t in obj.appeal_types]


# ============================================
# NOTIFICATION TEMPLATE SERIALIZERS
# ============================================

class NotificationTemplateSerializer(serializers.ModelSerializer):
    """Serializer for notification templates"""
    template_type_display = serializers.CharField(source='get_template_type_display', read_only=True)
    
    class Meta:
        model = NotificationTemplate
        fields = [
            'id', 'name', 'template_type', 'template_type_display', 'sms_template',
            'email_subject', 'email_template', 'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class NotificationTemplateCreateSerializer(serializers.Serializer):
    """Serializer for creating notification templates"""
    name = serializers.CharField(max_length=100)
    template_type = serializers.ChoiceField(choices=[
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
    ])
    sms_template = serializers.CharField()
    email_subject = serializers.CharField(max_length=200)
    email_template = serializers.CharField()
    is_active = serializers.BooleanField(required=False, default=True)


# ============================================
# SUMMARY OF CHANGES
# ============================================
"""
CHANGES MADE:

1. ❌ REMOVED: admin_notes from AppealDetailSerializer
   - admin_notes field removed from Meta.fields

2. ❌ REMOVED: admin_notes from AppealResolveSerializer
   - No longer needed for resolving appeals

3. ❌ REMOVED: admin_notes from BulkResolveSerializer
   - No longer needed for bulk resolve

4. ✅ ADDED: AppealEscalateSerializer (NEW)
   - For escalating appeals with reason

5. ✅ ADDED: escalation fields to AppealListSerializer
   - escalated_by_name, can_escalate, can_resolve
   - trader_zone added

6. ✅ ADDED: escalation fields to AppealDetailSerializer
   - escalation_reason, escalated_by, escalated_by_name
   - supervisor_name, formatted_escalated_at
   - can_escalate, can_resolve, is_at_max_escalation

7. ✅ UPDATED: AppealListSerializer
   - Added trader_zone field
   - Added can_escalate and can_resolve methods

8. ✅ UPDATED: AppealDetailSerializer
   - Added supervisor_name method
   - Added escalation helper methods
"""