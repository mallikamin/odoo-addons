{
    'name': 'Asset Tracker',
    'version': '17.0.1.0.0',
    'category': 'Inventory',
    'summary': 'Track company assets, assignments, and maintenance',
    'description': """
        Asset Tracker
        =============

        Features:
        - Track all company assets (computers, furniture, vehicles, etc.)
        - Assign assets to employees
        - Track asset status and workflow
        - Maintenance scheduling
        - Category management
        - Full audit trail

        Developed by KS Consulting
    """,
    'author': 'KS Consulting',
    'website': 'https://ks-consulting.odoo.com',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'mail',  # For chatter/activity tracking
    ],
    'data': [
        # Security
        'security/security.xml',
        'security/ir.model.access.csv',
        # Views
        'views/category_views.xml',
        'views/asset_views.xml',
        'views/menu.xml',
        # Data
        'data/demo_data.xml',
    ],
    'demo': [],
    'installable': True,
    'application': True,
    'auto_install': False,
}
