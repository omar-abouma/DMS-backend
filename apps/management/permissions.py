# Permission definitions for Management app

PERMISSIONS = {
    # Authority Permissions
    'P001': {'name': 'Verify Payments', 'category': 'Enforcement', 'description': 'Scan trader QR codes to verify payment status'},
    'P002': {'name': 'View Enforcement List', 'category': 'Enforcement', 'description': 'See non-compliant traders'},
    'P003': {'name': 'Set Levy Rules', 'category': 'Configuration', 'description': 'Configure categories, percentages, minimums'},
    'P004': {'name': 'Generate Reports', 'category': 'Reporting', 'description': 'Create revenue, compliance, trader reports'},
    'P005': {'name': 'Manage Location QR Codes', 'category': 'Registration', 'description': 'Generate and manage QR codes'},
    'P006': {'name': 'View Dashboard', 'category': 'General', 'description': 'Access real-time dashboard'},
    'P007': {'name': 'Manage Appeals', 'category': 'Customer Service', 'description': 'Review and resolve trader appeals'},
    'P008': {'name': 'Set Payment Mode', 'category': 'Trader Management', 'description': 'Change trader payment mode'},
    'P009': {'name': 'Override System', 'category': 'Administration', 'description': 'Override in exceptional cases'},
    'P010': {'name': 'View Audit Logs', 'category': 'Administration', 'description': 'See all system actions'},
    'P011': {'name': 'Manage Traders', 'category': 'Trader Management', 'description': 'Edit, suspend, activate traders'},
    'P012': {'name': 'Register Traders', 'category': 'Registration', 'description': 'Assist traders with registration'},
    'P013': {'name': 'Print ID Cards', 'category': 'Registration', 'description': 'Generate and print trader ID cards'},
    'P014': {'name': 'Manage News', 'category': 'Communication', 'description': 'Create, edit, publish news'},
    'P015': {'name': 'View Staff Activities', 'category': 'Supervision', 'description': 'See what other staff are doing'},
    'P016': {'name': 'Assign Tasks', 'category': 'Supervision', 'description': 'Assign tasks to other staff'},
    'P017': {'name': 'Manage Staff', 'category': 'Administration', 'description': 'Register, edit, deactivate staff (Admin only)'},
    'P018': {'name': 'View All Data', 'category': 'Supervision', 'description': 'Access all system data across zones'},
    'P019': {'name': 'Export Data', 'category': 'Reporting', 'description': 'Export reports and data'},
    'P020': {'name': 'System Configuration', 'category': 'Administration', 'description': 'Change system settings (Admin only)'},
}

# Role to permissions mapping (flexible - can be overridden)
DEFAULT_ROLE_PERMISSIONS = {
    'field_officer': ['P001', 'P002', 'P006'],
    'revenue_officer': ['P003', 'P004', 'P005', 'P006', 'P008'],
    'desk_officer': ['P006', 'P012', 'P013'],
    'supervisor': ['P001', 'P002', 'P003', 'P004', 'P005', 'P006', 'P007', 'P008', 'P009', 'P010', 'P015', 'P016', 'P018'],
    'admin': ['P017', 'P020'],
}