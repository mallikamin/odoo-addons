{
    'name': 'Document AI Parser',
    'version': '17.0.1.0.0',
    'category': 'Document Management',
    'summary': 'AI-powered document parsing with OCR and LLM extraction',
    'description': """
        Document AI Parser
        ==================

        Intelligent document processing platform with:

        - **Multi-language OCR**: EasyOCR with Urdu + English support
        - **LLM Entity Extraction**: Ollama integration for smart field extraction
        - **Configurable Templates**: Define extraction rules per document type
        - **Human-in-the-Loop**: Review and correct extractions
        - **Learning System**: Improves from corrections over time

        Supported Document Types:
        - CNIC (National ID Cards)
        - Sale Agreements (Urdu contracts)
        - Payment Receipts
        - Custom document types

        Tech Stack (100% Free):
        - EasyOCR for OCR
        - Ollama for LLM
        - OpenCV for image preprocessing
        - ChromaDB for vector storage (optional)

        Developed by KS Consulting
    """,
    'author': 'KS Consulting',
    'website': 'https://ks-consulting.odoo.com',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'mail',
        'web',
    ],
    'data': [
        # Security
        'security/security.xml',
        'security/ir.model.access.csv',
        # Views
        'views/document_type_views.xml',
        'views/extraction_template_views.xml',
        'views/document_views.xml',
        'views/dashboard.xml',
        'views/menus.xml',
        # Wizards
        'wizards/bulk_upload_views.xml',
        # Data
        'data/document_types.xml',
        'data/cron.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'document_ai/static/src/js/document_viewer.js',
            'document_ai/static/src/xml/document_viewer.xml',
        ],
    },
    'external_dependencies': {
        'python': ['easyocr', 'opencv-python', 'pdf2image', 'Pillow', 'requests'],
    },
    'installable': True,
    'application': True,
    'auto_install': False,
}
