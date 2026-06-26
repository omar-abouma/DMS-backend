# apps/core/permissions.py

from rest_framework.permissions import BasePermission


class IsTrader(BasePermission):
    """Permission class for trader users only"""
    
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.user_type == 'trader'
    
    def has_object_permission(self, request, view, obj):
        return request.user and request.user.is_authenticated and request.user.user_type == 'trader'


class IsAuthority(BasePermission):
    """Permission class for authority users only"""
    
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.user_type == 'authority'
    
    def has_object_permission(self, request, view, obj):
        return request.user and request.user.is_authenticated and request.user.user_type == 'authority'


class IsAdmin(BasePermission):
    """Permission class for admin users only"""
    
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.user_type == 'admin'
    
    def has_object_permission(self, request, view, obj):
        return request.user and request.user.is_authenticated and request.user.user_type == 'admin'


class IsAuthorityOrAdmin(BasePermission):
    """Permission class for authority or admin users"""
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return request.user.user_type in ['authority', 'admin']
    
    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False
        return request.user.user_type in ['authority', 'admin']


class IsTraderOrAuthority(BasePermission):
    """Permission class for trader or authority users"""
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return request.user.user_type in ['trader', 'authority']
    
    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False
        return request.user.user_type in ['trader', 'authority']


class HasPermission(BasePermission):
    """
    Permission class for authority users with specific permission ID.
    Usage: permission_classes = [HasPermission('P001')]
    """
    
    def __init__(self, permission_id):
        self.permission_id = permission_id
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        if request.user.user_type != 'authority':
            return False
        
        try:
            authority = request.user.authority_profile
            return self.permission_id in authority.permissions
        except:
            return False
    
    def has_object_permission(self, request, view, obj):
        return self.has_permission(request, view)


class HasAnyPermission(BasePermission):
    """
    Permission class for authority users with any of the specified permissions.
    Usage: permission_classes = [HasAnyPermission(['P001', 'P002'])]
    """
    
    def __init__(self, permission_ids):
        self.permission_ids = permission_ids
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        if request.user.user_type != 'authority':
            return False
        
        try:
            authority = request.user.authority_profile
            return any(perm in authority.permissions for perm in self.permission_ids)
        except:
            return False
    
    def has_object_permission(self, request, view, obj):
        return self.has_permission(request, view)


class HasAllPermissions(BasePermission):
    """
    Permission class for authority users with all specified permissions.
    Usage: permission_classes = [HasAllPermissions(['P001', 'P002'])]
    """
    
    def __init__(self, permission_ids):
        self.permission_ids = permission_ids
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        if request.user.user_type != 'authority':
            return False
        
        try:
            authority = request.user.authority_profile
            return all(perm in authority.permissions for perm in self.permission_ids)
        except:
            return False
    
    def has_object_permission(self, request, view, obj):
        return self.has_permission(request, view)


class IsActive(BasePermission):
    """Permission class for active users only"""
    
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated and request.user.is_active
    
    def has_object_permission(self, request, view, obj):
        return request.user and request.user.is_authenticated and request.user.is_active


class IsOwner(BasePermission):
    """
    Permission class for object ownership.
    Usage: permission_classes = [IsOwner('trader')]  # 'trader' or 'user'
    """
    
    def __init__(self, owner_field='user'):
        self.owner_field = owner_field
    
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated
    
    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False
        
        # Check if object has the owner field
        if hasattr(obj, self.owner_field):
            owner = getattr(obj, self.owner_field)
            if hasattr(owner, 'id'):
                return owner.id == request.user.id
            return owner == request.user
        
        return False