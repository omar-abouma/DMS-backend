# apps/management/serializers.py - COMPLETE UPDATED VERSION

from rest_framework import serializers
from .models import (
    AuditLog, EnforcementList, TraderOverride, SavedReport,
    SystemMetric, NotificationLog, StaffPerformance, SystemAlert,
    Gateway, GatewayLog, SystemSetting, SystemSettingHistory
)
from apps.core.models import User, TraderProfile, AuthorityProfile
# At the top of the file, add/verify this import
from apps.management.models import Gateway  # or from .models import Gateway


# ============================================================================
# AUDIT LOG SERIALIZERS - UPDATED
# ============================================================================

class AuditLogSerializer(serializers.ModelSerializer):
    """Serializer for audit logs - UPDATED with success field"""
    username = serializers.CharField(source='user.username', read_only=True, allow_null=True)
    user_full_name = serializers.CharField(source='user.full_name', read_only=True, allow_null=True)
    action_type_display = serializers.CharField(source='get_action_type_display', read_only=True)
    formatted_created_at = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    
    class Meta:
        model = AuditLog
        fields = [
            'id', 'user', 'username', 'user_full_name', 'user_type',
            'action_type', 'action_type_display', 'description', 'details',
            'ip_address', 'user_agent', 'affected_entity', 'affected_id',
            'success', 'error_message', 'status',
            'created_at', 'formatted_created_at'
        ]
        read_only_fields = ['id', 'created_at']
    
    def get_formatted_created_at(self, obj):
        return obj.created_at.strftime("%d %B %Y, %H:%M:%S")
    
    def get_status(self, obj):
        if obj.success:
            return "✅ Success"
        return "❌ Failed"


# ============================================================================
# ENFORCEMENT LIST SERIALIZERS
# ============================================================================

class EnforcementListTraderSerializer(serializers.ModelSerializer):
    """Serializer for trader in enforcement list"""
    trader_id = serializers.CharField(source='trader_id_code', read_only=True)
    trader_name = serializers.CharField(source='user.full_name', read_only=True)
    phone_number = serializers.CharField(source='user.phone_number', read_only=True)
    category = serializers.CharField(read_only=True)
    location = serializers.CharField(read_only=True)
    assigned_zone = serializers.CharField(read_only=True)
    
    class Meta:
        model = TraderProfile
        fields = [
            'id', 'trader_id', 'trader_name', 'phone_number',
            'category', 'location', 'assigned_zone', 'status'
        ]


class EnforcementListSerializer(serializers.ModelSerializer):
    """Serializer for enforcement lists"""
    authority_name = serializers.CharField(source='authority.user.full_name', read_only=True)
    assigned_to_name = serializers.CharField(source='assigned_to.user.full_name', read_only=True, allow_null=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    trader_count = serializers.SerializerMethodField()
    traders_data = EnforcementListTraderSerializer(source='traders', many=True, read_only=True)
    formatted_date = serializers.SerializerMethodField()
    
    class Meta:
        model = EnforcementList
        fields = [
            'id', 'authority', 'authority_name', 'date', 'formatted_date',
            'traders', 'traders_data', 'trader_count', 'status', 'status_display',
            'priority', 'priority_display', 'notes', 'assigned_to', 'assigned_to_name',
            'assigned_at', 'completed_at', 'auto_generated', 'generation_reason',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'date', 'created_at', 'updated_at', 'assigned_at', 'completed_at']
    
    def get_trader_count(self, obj):
        return obj.traders.count()
    
    def get_formatted_date(self, obj):
        return obj.date.strftime("%d %B %Y")


class EnforcementListCreateSerializer(serializers.Serializer):
    """Serializer for creating enforcement list"""
    trader_ids = serializers.ListField(child=serializers.IntegerField())
    priority = serializers.ChoiceField(choices=['low', 'medium', 'high', 'critical'], required=False, default='medium')
    notes = serializers.CharField(required=False, allow_blank=True)
    assigned_to_id = serializers.IntegerField(required=False, allow_null=True)
    
    def validate_trader_ids(self, value):
        if not value:
            raise serializers.ValidationError("At least one trader is required")
        existing_ids = set(TraderProfile.objects.filter(id__in=value).values_list('id', flat=True))
        missing_ids = set(value) - existing_ids
        if missing_ids:
            raise serializers.ValidationError(f"Traders not found: {missing_ids}")
        return value
    
    def validate_assigned_to_id(self, value):
        if value:
            try:
                AuthorityProfile.objects.get(id=value)
            except AuthorityProfile.DoesNotExist:
                raise serializers.ValidationError("Assigned authority not found")
        return value


# ============================================================================
# TRADER OVERRIDE SERIALIZERS - UPDATED
# ============================================================================

class TraderOverrideSerializer(serializers.ModelSerializer):
    """Serializer for trader overrides - UPDATED with new types"""
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    changed_by_name = serializers.CharField(source='changed_by.user.full_name', read_only=True)
    approved_by_name = serializers.CharField(source='approved_by.user.full_name', read_only=True, allow_null=True)
    override_type_display = serializers.CharField(source='get_override_type_display', read_only=True)
    approval_status_display = serializers.CharField(source='get_approval_status_display', read_only=True)
    formatted_changed_at = serializers.SerializerMethodField()
    formatted_approved_at = serializers.SerializerMethodField()
    
    class Meta:
        model = TraderOverride
        fields = [
            'id', 'trader', 'trader_id', 'trader_name', 'override_type', 'override_type_display',
            'old_value', 'new_value', 'reason', 'changed_by', 'changed_by_name',
            'changed_at', 'formatted_changed_at', 'approved', 'approval_status',
            'approval_status_display', 'approved_by', 'approved_by_name', 'approved_at',
            'formatted_approved_at', 'effective_from', 'effective_until', 'is_active'
        ]
        read_only_fields = ['id', 'changed_at', 'approved_at']
    
    def get_formatted_changed_at(self, obj):
        return obj.changed_at.strftime("%d %B %Y, %H:%M")
    
    def get_formatted_approved_at(self, obj):
        if obj.approved_at:
            return obj.approved_at.strftime("%d %B %Y, %H:%M")
        return None


class TraderOverrideCreateSerializer(serializers.Serializer):
    """
    Serializer for creating trader override.
    UPDATED: Added 'excuse' and 'restore' to override types.
    """
    trader_id = serializers.IntegerField()
    override_type = serializers.ChoiceField(choices=[
        'payment_mode', 'category', 'status', 'estimated_sales', 
        'location', 'penalty', 'declaration', 'excuse', 'restore'
    ])
    new_value = serializers.CharField(max_length=500)
    reason = serializers.CharField(max_length=500)
    effective_from = serializers.DateField(required=False, allow_null=True)
    effective_until = serializers.DateField(required=False, allow_null=True)
    
    def validate_trader_id(self, value):
        try:
            TraderProfile.objects.get(id=value)
        except TraderProfile.DoesNotExist:
            raise serializers.ValidationError("Trader not found")
        return value
    
    def validate_reason(self, value):
        if len(value.strip()) < 10:
            raise serializers.ValidationError("Reason must be at least 10 characters")
        return value.strip()


class TraderOverrideApproveSerializer(serializers.Serializer):
    """Serializer for approving trader override"""
    approval_status = serializers.ChoiceField(choices=['approved', 'rejected', 'review'])
    admin_notes = serializers.CharField(required=False, allow_blank=True)


# ============================================================================
# SAVED REPORT SERIALIZERS
# ============================================================================

class SavedReportSerializer(serializers.ModelSerializer):
    """Serializer for saved reports"""
    generated_by_name = serializers.CharField(source='generated_by.user.full_name', read_only=True)
    report_type_display = serializers.CharField(source='get_report_type_display', read_only=True)
    file_format_display = serializers.CharField(source='get_file_format_display', read_only=True)
    formatted_generated_at = serializers.SerializerMethodField()
    file_url = serializers.SerializerMethodField()
    shared_with_names = serializers.SerializerMethodField()
    
    class Meta:
        model = SavedReport
        fields = [
            'id', 'name', 'report_type', 'report_type_display', 'parameters',
            'file_path', 'file_url', 'file_format', 'file_format_display',
            'generated_by', 'generated_by_name', 'generated_at', 'formatted_generated_at',
            'download_count', 'is_scheduled', 'schedule_cron', 'last_generated_at',
            'next_generation_at', 'is_public', 'shared_with', 'shared_with_names'
        ]
        read_only_fields = ['id', 'generated_at', 'last_generated_at', 'download_count']
    
    def get_formatted_generated_at(self, obj):
        return obj.generated_at.strftime("%d %B %Y, %H:%M")
    
    def get_file_url(self, obj):
        if obj.file_path:
            return obj.file_path.url
        return None
    
    def get_shared_with_names(self, obj):
        return [staff.user.full_name for staff in obj.shared_with.all()]


class SavedReportCreateSerializer(serializers.Serializer):
    """Serializer for creating saved report"""
    name = serializers.CharField(max_length=200)
    report_type = serializers.ChoiceField(choices=[
        'daily', 'weekly', 'monthly', 'yearly', 'revenue', 'compliance', 
        'trader', 'payment', 'declaration', 'custom'
    ])
    parameters = serializers.JSONField(default=dict)
    file_format = serializers.ChoiceField(choices=['pdf', 'excel', 'csv', 'json'], default='pdf')
    is_scheduled = serializers.BooleanField(default=False)
    schedule_cron = serializers.CharField(required=False, allow_blank=True)
    is_public = serializers.BooleanField(default=False)
    shared_with_ids = serializers.ListField(child=serializers.IntegerField(), required=False, default=list)


class ReportGenerateSerializer(serializers.Serializer):
    """Serializer for generating report on demand"""
    report_type = serializers.ChoiceField(choices=[
        'daily', 'weekly', 'monthly', 'yearly', 'revenue', 'compliance', 
        'trader', 'payment', 'declaration'
    ])
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    zone = serializers.CharField(required=False, allow_blank=True)
    category = serializers.CharField(required=False, allow_blank=True)
    format = serializers.ChoiceField(choices=['pdf', 'excel', 'csv'], default='pdf')


# ============================================================================
# SYSTEM METRIC SERIALIZERS
# ============================================================================

class SystemMetricSerializer(serializers.ModelSerializer):
    """Serializer for system metrics"""
    metric_type_display = serializers.CharField(source='get_metric_type_display', read_only=True)
    formatted_recorded_at = serializers.SerializerMethodField()
    
    class Meta:
        model = SystemMetric
        fields = [
            'id', 'metric_type', 'metric_type_display', 'value',
            'recorded_at', 'formatted_recorded_at', 'metadata'
        ]
        read_only_fields = ['id', 'recorded_at']
    
    def get_formatted_recorded_at(self, obj):
        return obj.recorded_at.strftime("%d %B %Y, %H:%M:%S")


class SystemMetricCreateSerializer(serializers.Serializer):
    """Serializer for creating system metric"""
    metric_type = serializers.ChoiceField(choices=[
        'api_calls', 'response_time', 'error_rate', 'active_users', 
        'daily_revenue', 'daily_registrations'
    ])
    value = serializers.DecimalField(max_digits=20, decimal_places=2)
    metadata = serializers.JSONField(required=False, default=dict)


# ============================================================================
# NOTIFICATION LOG SERIALIZERS
# ============================================================================

class NotificationLogSerializer(serializers.ModelSerializer):
    """Serializer for notification logs"""
    channel_display = serializers.CharField(source='get_channel_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    formatted_sent_at = serializers.SerializerMethodField()
    formatted_created_at = serializers.SerializerMethodField()
    
    class Meta:
        model = NotificationLog
        fields = [
            'id', 'recipient_type', 'recipient_id', 'recipient_phone', 'recipient_email',
            'channel', 'channel_display', 'subject', 'message', 'status', 'status_display',
            'error_message', 'sent_at', 'formatted_sent_at', 'created_at', 'formatted_created_at'
        ]
        read_only_fields = ['id', 'created_at', 'sent_at']
    
    def get_formatted_sent_at(self, obj):
        if obj.sent_at:
            return obj.sent_at.strftime("%d %B %Y, %H:%M:%S")
        return None
    
    def get_formatted_created_at(self, obj):
        return obj.created_at.strftime("%d %B %Y, %H:%M:%S")


# ============================================================================
# STAFF PERFORMANCE SERIALIZERS
# ============================================================================

class StaffPerformanceSerializer(serializers.ModelSerializer):
    """Serializer for staff performance"""
    staff_name = serializers.CharField(source='staff.user.full_name', read_only=True)
    staff_role = serializers.CharField(source='staff.role_title', read_only=True)
    staff_zone = serializers.CharField(source='staff.assigned_zone', read_only=True)
    efficiency_score_display = serializers.SerializerMethodField()
    overall_rating_display = serializers.SerializerMethodField()
    achievement_rate = serializers.SerializerMethodField()
    
    class Meta:
        model = StaffPerformance
        fields = [
            'id', 'staff', 'staff_name', 'staff_role', 'staff_zone',
            'period_start', 'period_end', 'verifications_completed', 'appeals_resolved',
            'traders_registered', 'enforcement_visits', 'tasks_completed', 'reports_generated',
            'target_verifications', 'target_appeals', 'target_registrations',
            'efficiency_score', 'efficiency_score_display', 'quality_score',
            'overall_rating', 'overall_rating_display', 'achievement_rate',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_efficiency_score_display(self, obj):
        if obj.efficiency_score:
            return f"{obj.efficiency_score}%"
        return None
    
    def get_overall_rating_display(self, obj):
        if obj.overall_rating:
            stars = "★" * int(obj.overall_rating) + "☆" * (5 - int(obj.overall_rating))
            return stars
        return None
    
    def get_achievement_rate(self, obj):
        total_target = obj.target_verifications + obj.target_appeals + obj.target_registrations
        if total_target == 0:
            return 0
        total_achieved = obj.verifications_completed + obj.appeals_resolved + obj.traders_registered
        return round((total_achieved / total_target) * 100, 2)


class StaffPerformanceCreateSerializer(serializers.Serializer):
    """Serializer for creating staff performance record"""
    staff_id = serializers.IntegerField()
    period_start = serializers.DateField()
    period_end = serializers.DateField()
    verifications_completed = serializers.IntegerField(default=0)
    appeals_resolved = serializers.IntegerField(default=0)
    traders_registered = serializers.IntegerField(default=0)
    enforcement_visits = serializers.IntegerField(default=0)
    tasks_completed = serializers.IntegerField(default=0)
    reports_generated = serializers.IntegerField(default=0)
    target_verifications = serializers.IntegerField(default=0)
    target_appeals = serializers.IntegerField(default=0)
    target_registrations = serializers.IntegerField(default=0)


# ============================================================================
# SYSTEM ALERT SERIALIZERS
# ============================================================================

class SystemAlertSerializer(serializers.ModelSerializer):
    """Serializer for system alerts"""
    alert_level_display = serializers.CharField(source='get_alert_level_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    acknowledged_by_name = serializers.CharField(source='acknowledged_by.user.full_name', read_only=True, allow_null=True)
    resolved_by_name = serializers.CharField(source='resolved_by.user.full_name', read_only=True, allow_null=True)
    formatted_acknowledged_at = serializers.SerializerMethodField()
    formatted_resolved_at = serializers.SerializerMethodField()
    formatted_created_at = serializers.SerializerMethodField()
    
    class Meta:
        model = SystemAlert
        fields = [
            'id', 'title', 'message', 'alert_level', 'alert_level_display',
            'status', 'status_display', 'source', 'acknowledged_by', 'acknowledged_by_name',
            'acknowledged_at', 'formatted_acknowledged_at', 'resolved_by', 'resolved_by_name',
            'resolved_at', 'formatted_resolved_at', 'created_at', 'formatted_created_at'
        ]
        read_only_fields = ['id', 'created_at', 'acknowledged_at', 'resolved_at']
    
    def get_formatted_acknowledged_at(self, obj):
        if obj.acknowledged_at:
            return obj.acknowledged_at.strftime("%d %B %Y, %H:%M")
        return None
    
    def get_formatted_resolved_at(self, obj):
        if obj.resolved_at:
            return obj.resolved_at.strftime("%d %B %Y, %H:%M")
        return None
    
    def get_formatted_created_at(self, obj):
        return obj.created_at.strftime("%d %B %Y, %H:%M")


class SystemAlertCreateSerializer(serializers.Serializer):
    """Serializer for creating system alert"""
    title = serializers.CharField(max_length=200)
    message = serializers.CharField()
    alert_level = serializers.ChoiceField(choices=['info', 'warning', 'error', 'critical'], default='info')
    source = serializers.CharField(max_length=100, required=False, allow_blank=True)


class SystemAlertAcknowledgeSerializer(serializers.Serializer):
    """Serializer for acknowledging system alert"""
    notes = serializers.CharField(required=False, allow_blank=True)


# ============================================================================
# GATEWAY SERIALIZERS - CORRECTED
# ============================================================================

class GatewayConfigSerializer(serializers.Serializer):
    """Serializer for gateway configuration (nested)"""
    api_url = serializers.CharField(required=False, allow_blank=True)
    api_key = serializers.CharField(required=False, allow_blank=True)
    merchant_id = serializers.CharField(required=False, allow_blank=True)
    shortcode = serializers.CharField(required=False, allow_blank=True)
    timeout = serializers.IntegerField(required=False, default=30)
    callback_url = serializers.CharField(required=False, allow_blank=True)
    webhook_secret = serializers.CharField(required=False, allow_blank=True)
    consumer_key = serializers.CharField(required=False, allow_blank=True)
    consumer_secret = serializers.CharField(required=False, allow_blank=True)
    passkey = serializers.CharField(required=False, allow_blank=True)
    username = serializers.CharField(required=False, allow_blank=True)
    sender_id = serializers.CharField(required=False, allow_blank=True)
    rate_limit = serializers.IntegerField(required=False, default=100)
    host = serializers.CharField(required=False, allow_blank=True)
    port = serializers.IntegerField(required=False, default=587)
    encryption = serializers.CharField(required=False, allow_blank=True)
    password = serializers.CharField(required=False, allow_blank=True)


class GatewaySerializer(serializers.ModelSerializer):
    """Serializer for gateway configuration"""
    gateway_type_display = serializers.CharField(source='get_gateway_type_display', read_only=True)
    provider_display = serializers.CharField(source='get_provider_display', read_only=True)
    created_by_name = serializers.CharField(source='created_by.user.full_name', read_only=True, allow_null=True)
    formatted_created_at = serializers.SerializerMethodField()
    formatted_updated_at = serializers.SerializerMethodField()
    
    class Meta:
        model = Gateway
        fields = [
            'id', 'name', 'code', 'gateway_type', 'gateway_type_display',
            'provider', 'provider_display', 'config', 'is_active', 'is_default',
            'created_at', 'formatted_created_at', 'updated_at', 'formatted_updated_at',
            'created_by', 'created_by_name'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_formatted_created_at(self, obj):
        return obj.created_at.strftime("%d %B %Y, %H:%M:%S")
    
    def get_formatted_updated_at(self, obj):
        return obj.updated_at.strftime("%d %B %Y, %H:%M:%S")


# ✅ CORRECTED: Using explicit choices instead of Gateway.GATEWAY_TYPES
class GatewayCreateSerializer(serializers.Serializer):
    """Serializer for creating new gateway"""
    name = serializers.CharField(max_length=100)
    code = serializers.CharField(max_length=50)
    gateway_type = serializers.ChoiceField(
        choices=[
            ('payment', 'Payment Gateway'),
            ('sms', 'SMS Gateway'),
            ('email', 'Email Gateway'),
            ('ussd', 'USSD Gateway')
        ],
        default='payment'
    )
    provider = serializers.ChoiceField(
        choices=[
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
            ('custom', 'Custom Gateway')
        ],
        default='custom'
    )
    config = GatewayConfigSerializer(required=False, default=dict)
    
    def validate_code(self, value):
        value = value.upper()
        if Gateway.objects.filter(code=value).exists():
            raise serializers.ValidationError(f"Gateway with code '{value}' already exists")
        return value
    
    def validate(self, data):
        gateway_type = data.get('gateway_type', 'payment')
        provider = data.get('provider', 'custom')
        config = data.get('config', {})
        
        if gateway_type == 'payment':
            if provider == 'levypesa' and not config.get('api_key'):
                raise serializers.ValidationError({"config": "API key is required for Levypesa"})
            if provider == 'mpesa' and not config.get('consumer_key'):
                raise serializers.ValidationError({"config": "Consumer key is required for M-Pesa"})
        
        if gateway_type == 'sms' and provider == 'africastalking':
            if not config.get('api_key') or not config.get('username'):
                raise serializers.ValidationError({"config": "API key and username are required for Africa's Talking"})
        
        if gateway_type == 'email':
            if not config.get('host') or not config.get('username'):
                raise serializers.ValidationError({"config": "Host and username are required for email gateway"})
        
        return data


class GatewayUpdateSerializer(serializers.Serializer):
    """Serializer for updating gateway"""
    name = serializers.CharField(max_length=100, required=False)
    config = GatewayConfigSerializer(required=False)
    is_active = serializers.BooleanField(required=False)
    is_default = serializers.BooleanField(required=False)


class GatewayLogSerializer(serializers.ModelSerializer):
    """Serializer for gateway logs"""
    gateway_name = serializers.CharField(source='gateway.name', read_only=True)
    gateway_code = serializers.CharField(source='gateway.code', read_only=True)
    formatted_created_at = serializers.SerializerMethodField()
    status_text = serializers.SerializerMethodField()
    
    class Meta:
        model = GatewayLog
        fields = [
            'id', 'gateway', 'gateway_name', 'gateway_code', 'endpoint',
            'request_data', 'response_data', 'status_code', 'status_text',
            'response_time_ms', 'error_message', 'created_at', 'formatted_created_at'
        ]
        read_only_fields = ['id', 'created_at']
    
    def get_formatted_created_at(self, obj):
        return obj.created_at.strftime("%d %B %Y, %H:%M:%S")
    
    def get_status_text(self, obj):
        if 200 <= obj.status_code < 300:
            return "Success"
        elif 400 <= obj.status_code < 500:
            return "Client Error"
        elif 500 <= obj.status_code < 600:
            return "Server Error"
        return "Unknown"


class GatewayTestSerializer(serializers.Serializer):
    """Serializer for testing gateway connection"""
    gateway_id = serializers.IntegerField()


class GatewayConnectionTestResultSerializer(serializers.Serializer):
    """Serializer for gateway connection test result"""
    success = serializers.BooleanField()
    message = serializers.CharField()
    status_code = serializers.IntegerField()
    response_time_ms = serializers.IntegerField()
    error = serializers.CharField(allow_null=True, required=False)


# ============================================================================
# SYSTEM SETTING SERIALIZERS
# ============================================================================

class SystemSettingSerializer(serializers.ModelSerializer):
    """Serializer for system settings"""
    category_display = serializers.CharField(source='get_category_display', read_only=True)
    data_type_display = serializers.CharField(source='get_data_type_display', read_only=True)
    formatted_updated_at = serializers.SerializerMethodField()
    updated_by_name = serializers.CharField(source='updated_by.user.full_name', read_only=True, allow_null=True)
    
    class Meta:
        model = SystemSetting
        fields = [
            'id', 'key', 'value', 'data_type', 'data_type_display', 'category', 'category_display',
            'display_name', 'description', 'placeholder', 'options', 'is_active', 'is_editable',
            'created_at', 'updated_at', 'formatted_updated_at', 'updated_by', 'updated_by_name'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
    
    def get_formatted_updated_at(self, obj):
        return obj.updated_at.strftime("%d %B %Y, %H:%M:%S")
    
    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['value'] = instance.get_value()
        return data


class SystemSettingUpdateSerializer(serializers.Serializer):
    """Serializer for updating system settings"""
    value = serializers.JSONField()
    is_active = serializers.BooleanField(required=False)
    
    def validate_value(self, value):
        return value


class SystemSettingHistorySerializer(serializers.ModelSerializer):
    """Serializer for system setting history"""
    setting_key = serializers.CharField(source='setting.key', read_only=True)
    setting_display_name = serializers.CharField(source='setting.display_name', read_only=True)
    changed_by_name = serializers.CharField(source='changed_by.user.full_name', read_only=True, allow_null=True)
    formatted_changed_at = serializers.SerializerMethodField()
    
    class Meta:
        model = SystemSettingHistory
        fields = [
            'id', 'setting', 'setting_key', 'setting_display_name',
            'old_value', 'new_value', 'changed_by', 'changed_by_name',
            'changed_at', 'formatted_changed_at', 'ip_address'
        ]
        read_only_fields = ['id', 'changed_at']
    
    def get_formatted_changed_at(self, obj):
        return obj.changed_at.strftime("%d %B %Y, %H:%M:%S")


class SystemSettingCategorySerializer(serializers.Serializer):
    """Serializer for settings by category"""
    category = serializers.CharField()
    category_display = serializers.CharField()
    settings = SystemSettingSerializer(many=True)
    count = serializers.IntegerField()


class SystemSettingsBulkUpdateSerializer(serializers.Serializer):
    """Serializer for bulk updating multiple settings"""
    settings = serializers.DictField(child=serializers.JSONField())