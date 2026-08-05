# apps/management/admin.py - ULTRA SIMPLE (NO CUSTOM CONFIG AT ALL)

from django.contrib import admin
from .models import (
    AuditLog, EnforcementList, TraderOverride, SavedReport,
    SystemMetric, NotificationLog, StaffPerformance, SystemAlert,
    Gateway, GatewayLog
)

# Register all models with default admin - NO custom configuration
admin.site.register(AuditLog)
admin.site.register(EnforcementList)
admin.site.register(TraderOverride)
admin.site.register(SavedReport)
admin.site.register(SystemMetric)
admin.site.register(NotificationLog)
admin.site.register(StaffPerformance)
admin.site.register(SystemAlert)
admin.site.register(Gateway)
admin.site.register(GatewayLog)