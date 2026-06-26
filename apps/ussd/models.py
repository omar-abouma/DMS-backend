from django.db import models
from django.utils import timezone

class USSDSession(models.Model):
    """Track USSD user sessions"""
    
    session_id = models.CharField(max_length=100, unique=True)
    phone_number = models.CharField(max_length=20)
    current_menu = models.CharField(max_length=50, default='welcome')
    user_id = models.IntegerField(null=True, blank=True)
    data = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)  # Remove default
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'ussd_sessions'
        ordering = ['-updated_at']
    
    def __str__(self):
        return f"{self.session_id} - {self.phone_number} - {self.current_menu}"


class USSDLog(models.Model):
    """Log all USSD requests and responses"""
    
    session_id = models.CharField(max_length=100)
    phone_number = models.CharField(max_length=20)
    request_text = models.TextField()
    response_text = models.TextField()
    user_id = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)  # Remove default
    
    class Meta:
        db_table = 'ussd_logs'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.session_id} - {self.phone_number} - {self.created_at}"