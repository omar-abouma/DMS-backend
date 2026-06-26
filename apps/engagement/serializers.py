from rest_framework import serializers
from .models import (
    Appeal, NewsCategory, News, NewsReadStatus, 
    LocationQR, QRScanLog, AutoResolveRule, 
    AppealResponse, NotificationTemplate
)
from apps.core.models import TraderProfile, AuthorityProfile


# ============================================================================
# APPEAL SERIALIZERS
# ============================================================================

class AppealSubmitSerializer(serializers.Serializer):
    """Serializer for submitting an appeal"""
    appeal_type = serializers.ChoiceField(choices=Appeal.APPEAL_TYPES)
    written_reason = serializers.CharField(max_length=2000)
    evidence = serializers.FileField(required=False)
    
    def validate_written_reason(self, value):
        if len(value.strip()) < 10:
            raise serializers.ValidationError("Reason must be at least 10 characters")
        return value.strip()


class AppealListSerializer(serializers.ModelSerializer):
    """Serializer for listing appeals"""
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    appeal_type_display = serializers.CharField(source='get_appeal_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    formatted_submitted_date = serializers.SerializerMethodField()
    has_evidence = serializers.SerializerMethodField()
    
    class Meta:
        model = Appeal
        fields = [
            'id', 'trader_name', 'trader_id', 'appeal_type', 'appeal_type_display',
            'written_reason', 'status', 'status_display', 'priority', 'priority_display',
            'submitted_date', 'formatted_submitted_date', 'has_evidence', 
            'escalation_level', 'auto_resolved'
        ]
    
    def get_formatted_submitted_date(self, obj):
        return obj.submitted_date.strftime("%d %B %Y, %H:%M")
    
    def get_has_evidence(self, obj):
        return bool(obj.evidence)


class AppealDetailSerializer(serializers.ModelSerializer):
    """Serializer for appeal details"""
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True)
    trader_id = serializers.CharField(source='trader.trader_id_code', read_only=True)
    trader_phone = serializers.CharField(source='trader.user.phone_number', read_only=True)
    trader_email = serializers.EmailField(source='trader.user.email', read_only=True)
    resolved_by_name = serializers.CharField(source='resolved_by.user.full_name', read_only=True, allow_null=True)
    appeal_type_display = serializers.CharField(source='get_appeal_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    formatted_submitted_date = serializers.SerializerMethodField()
    formatted_resolved_date = serializers.SerializerMethodField()
    formatted_updated_date = serializers.SerializerMethodField()
    evidence_url = serializers.SerializerMethodField()
    
    class Meta:
        model = Appeal
        fields = '__all__'
    
    def get_formatted_submitted_date(self, obj):
        return obj.submitted_date.strftime("%d %B %Y, %H:%M")
    
    def get_formatted_resolved_date(self, obj):
        if obj.resolved_date:
            return obj.resolved_date.strftime("%d %B %Y, %H:%M")
        return None
    
    def get_formatted_updated_date(self, obj):
        return obj.updated_date.strftime("%d %B %Y, %H:%M")
    
    def get_evidence_url(self, obj):
        if obj.evidence:
            return obj.evidence.url
        return None


class AppealResolveSerializer(serializers.Serializer):
    """Serializer for resolving an appeal"""
    resolution = serializers.CharField(max_length=2000)
    status = serializers.ChoiceField(choices=['approved', 'rejected', 'resolved'])
    admin_notes = serializers.CharField(required=False, allow_blank=True)
    
    def validate_resolution(self, value):
        if len(value.strip()) < 10:
            raise serializers.ValidationError("Resolution must be at least 10 characters")
        return value.strip()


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
    
    def get_appeal_types_display(self, obj):
        type_map = dict(Appeal.APPEAL_TYPES)
        return [type_map.get(t, t) for t in obj.appeal_types]


# ============================================================================
# NEWS SERIALIZERS
# ============================================================================

class NewsCategorySerializer(serializers.ModelSerializer):
    """Serializer for news categories"""
    class Meta:
        model = NewsCategory
        fields = ['id', 'name', 'description', 'icon', 'display_order', 'is_active']
        read_only_fields = ['id', 'created_at']


class NewsListSerializer(serializers.ModelSerializer):
    """Serializer for listing news"""
    category_name = serializers.CharField(source='category.name', read_only=True, allow_null=True)
    author_name = serializers.CharField(source='author.user.full_name', read_only=True, allow_null=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    is_read = serializers.BooleanField(read_only=True)
    formatted_published_at = serializers.SerializerMethodField()
    image_url = serializers.SerializerMethodField()
    
    class Meta:
        model = News
        fields = [
            'id', 'title', 'summary', 'category_name', 'priority', 'priority_display',
            'image', 'image_url', 'published_at', 'formatted_published_at',
            'view_count', 'is_read', 'author_name'
        ]
    
    def get_formatted_published_at(self, obj):
        if obj.published_at:
            return obj.published_at.strftime("%d %B %Y")
        return "Not published"
    
    def get_image_url(self, obj):
        if obj.image:
            return obj.image.url
        return None


class NewsDetailSerializer(serializers.ModelSerializer):
    """Serializer for news details"""
    category_name = serializers.CharField(source='category.name', read_only=True, allow_null=True)
    author_name = serializers.CharField(source='author.user.full_name', read_only=True, allow_null=True)
    priority_display = serializers.CharField(source='get_priority_display', read_only=True)
    formatted_published_at = serializers.SerializerMethodField()
    formatted_created_at = serializers.SerializerMethodField()
    image_url = serializers.SerializerMethodField()
    
    class Meta:
        model = News
        fields = [
            'id', 'title', 'summary', 'content', 'category_name', 'priority', 'priority_display',
            'image', 'image_url', 'author_name', 'published_at', 'formatted_published_at',
            'created_at', 'formatted_created_at', 'view_count', 'send_notification',
            'schedule_publish', 'scheduled_publish_at', 'expiry_date'
        ]
    
    def get_formatted_published_at(self, obj):
        if obj.published_at:
            return obj.published_at.strftime("%d %B %Y, %H:%M")
        return "Not published"
    
    def get_formatted_created_at(self, obj):
        return obj.created_at.strftime("%d %B %Y, %H:%M")
    
    def get_image_url(self, obj):
        if obj.image:
            return obj.image.url
        return None


class NewsCreateSerializer(serializers.Serializer):
    """Serializer for creating/updating news (Authority)"""
    title = serializers.CharField(max_length=200)
    summary = serializers.CharField(max_length=500, required=False, allow_blank=True)
    content = serializers.CharField()
    category_id = serializers.IntegerField(required=False, allow_null=True)
    image = serializers.ImageField(required=False, allow_null=True)
    priority = serializers.ChoiceField(choices=['normal', 'important', 'urgent'], required=False, default='normal')
    is_published = serializers.BooleanField(default=False)
    send_notification = serializers.BooleanField(default=False)
    schedule_publish = serializers.BooleanField(default=False)
    scheduled_publish_at = serializers.DateTimeField(required=False, allow_null=True)
    expiry_date = serializers.DateTimeField(required=False, allow_null=True)
    
    def validate_scheduled_publish_at(self, value):
        from django.utils import timezone
        if value and value < timezone.now():
            raise serializers.ValidationError("Scheduled publish date cannot be in the past")
        return value


class NewsReadSerializer(serializers.Serializer):
    """Serializer for marking news as read"""
    news_id = serializers.IntegerField()


# ============================================================================
# LOCATION QR SERIALIZERS
# ============================================================================

class LocationQRSerializer(serializers.ModelSerializer):
    """Serializer for location QR codes"""
    generated_by_name = serializers.CharField(source='generated_by.user.full_name', read_only=True, allow_null=True)
    qr_code_url = serializers.SerializerMethodField()
    levy_category_display = serializers.CharField(source='get_levy_category_display', read_only=True)
    formatted_generated_date = serializers.SerializerMethodField()
    
    class Meta:
        model = LocationQR
        fields = [
            'id', 'location_code', 'location_name', 'address', 'zone',
            'latitude', 'longitude', 'levy_category', 'levy_category_display',
            'qr_code_image', 'qr_code_url', 'is_active', 'generated_by_name',
            'generated_date', 'formatted_generated_date', 'scan_count', 'registration_count'
        ]
        read_only_fields = ['id', 'generated_date', 'scan_count', 'registration_count']
    
    def get_qr_code_url(self, obj):
        if obj.qr_code_image:
            return obj.qr_code_image.url
        return None
    
    def get_formatted_generated_date(self, obj):
        return obj.generated_date.strftime("%d %B %Y, %H:%M")


class LocationQRGenerateSerializer(serializers.Serializer):
    """Serializer for generating location QR code"""
    location_code = serializers.CharField(max_length=50)
    location_name = serializers.CharField(max_length=200)
    address = serializers.CharField(required=False, allow_blank=True)
    zone = serializers.CharField(max_length=100, required=False, allow_blank=True)
    latitude = serializers.DecimalField(max_digits=10, decimal_places=7, required=False, allow_null=True)
    longitude = serializers.DecimalField(max_digits=10, decimal_places=7, required=False, allow_null=True)
    levy_category = serializers.ChoiceField(choices=['A', 'B', 'C'])
    
    def validate_location_code(self, value):
        if LocationQR.objects.filter(location_code=value.upper()).exists():
            raise serializers.ValidationError(f"Location code '{value}' already exists")
        return value.upper()


class QRScanSerializer(serializers.Serializer):
    """Serializer for QR code scan"""
    qr_code_id = serializers.IntegerField()
    phone_number = serializers.CharField(max_length=20)
    device_info = serializers.CharField(required=False, allow_blank=True)
    location_lat = serializers.DecimalField(max_digits=10, decimal_places=7, required=False, allow_null=True)
    location_lng = serializers.DecimalField(max_digits=10, decimal_places=7, required=False, allow_null=True)
    
    def validate_phone_number(self, value):
        if len(value) < 10:
            raise serializers.ValidationError("Invalid phone number")
        return value


class QRScanLogSerializer(serializers.ModelSerializer):
    """Serializer for QR scan logs"""
    qr_code_location = serializers.CharField(source='qr_code.location_name', read_only=True)
    trader_name = serializers.CharField(source='trader.user.full_name', read_only=True, allow_null=True)
    formatted_created_at = serializers.SerializerMethodField()
    
    class Meta:
        model = QRScanLog
        fields = [
            'id', 'qr_code', 'qr_code_location', 'phone_number', 'trader', 'trader_name',
            'action', 'device_info', 'location_lat', 'location_lng', 
            'ip_address', 'created_at', 'formatted_created_at'
        ]
    
    def get_formatted_created_at(self, obj):
        return obj.created_at.strftime("%d %B %Y, %H:%M:%S")


# ============================================================================
# AUTO RESOLVE RULE SERIALIZERS
# ============================================================================

class AutoResolveRuleSerializer(serializers.ModelSerializer):
    """Serializer for auto-resolve rules"""
    rule_type_display = serializers.CharField(source='get_rule_type_display', read_only=True)
    created_by_name = serializers.CharField(source='created_by.user.full_name', read_only=True, allow_null=True)
    formatted_created_at = serializers.SerializerMethodField()
    
    class Meta:
        model = AutoResolveRule
        fields = [
            'id', 'rule_type', 'rule_type_display', 'description', 'conditions',
            'action_taken', 'is_active', 'created_by', 'created_by_name',
            'created_at', 'formatted_created_at', 'updated_at'
        ]
    
    def get_formatted_created_at(self, obj):
        return obj.created_at.strftime("%d %B %Y, %H:%M")


class AutoResolveRuleCreateSerializer(serializers.Serializer):
    """Serializer for creating auto-resolve rules"""
    rule_type = serializers.ChoiceField(choices=['category', 'payment', 'penalty', 'duplicate'])
    description = serializers.CharField()
    conditions = serializers.JSONField()
    action_taken = serializers.CharField(max_length=200)
    is_active = serializers.BooleanField(default=True)


# ============================================================================
# NOTIFICATION TEMPLATE SERIALIZERS
# ============================================================================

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
        ('payment_reminder', 'Payment Reminder'),
        ('declaration_reminder', 'Declaration Reminder'),
        ('news_alert', 'News Alert'),
        ('welcome', 'Welcome Message')
    ])
    sms_template = serializers.CharField()
    email_subject = serializers.CharField(max_length=200)
    email_template = serializers.CharField()
    is_active = serializers.BooleanField(default=True)