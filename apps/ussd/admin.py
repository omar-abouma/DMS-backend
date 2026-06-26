from django.contrib import admin
from .models import USSDSession, USSDLog


@admin.register(USSDSession)
class USSDSessionAdmin(admin.ModelAdmin):
    list_display = ('session_id', 'phone_number', 'current_menu', 'user_id', 'updated_at')
    list_filter = ('current_menu', 'created_at')
    search_fields = ('session_id', 'phone_number')
    readonly_fields = ('created_at', 'updated_at')


@admin.register(USSDLog)
class USSDLogAdmin(admin.ModelAdmin):
    list_display = ('session_id', 'phone_number', 'request_text_short', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('session_id', 'phone_number', 'response_text')
    readonly_fields = ('created_at',)
    
    def request_text_short(self, obj):
        return obj.request_text[:50] + '...' if len(obj.request_text) > 50 else obj.request_text
    request_text_short.short_description = 'Request'
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False