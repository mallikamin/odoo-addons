from odoo import models, fields, api


class DocumentType(models.Model):
    """Configurable document types with extraction templates."""

    _name = 'document.ai.type'
    _description = 'Document Type'
    _order = 'sequence, name'

    name = fields.Char(
        string='Name',
        required=True,
        translate=True,
    )
    code = fields.Char(
        string='Code',
        required=True,
        help='Technical code (e.g., cnic, sale_agreement)',
    )
    description = fields.Text(
        string='Description',
        translate=True,
    )
    sequence = fields.Integer(
        string='Sequence',
        default=10,
    )
    active = fields.Boolean(
        default=True,
    )

    # Classification
    classification_keywords = fields.Text(
        string='Classification Keywords',
        help='Keywords to help auto-classify documents (one per line)',
    )
    classification_prompt = fields.Text(
        string='Classification Prompt',
        help='Additional prompt for LLM classification',
    )

    # Extraction
    extraction_template_ids = fields.One2many(
        'document.ai.extraction.template',
        'document_type_id',
        string='Extraction Templates',
    )
    extraction_prompt = fields.Text(
        string='Extraction Prompt',
        help='Additional context for LLM extraction',
    )

    # Processing
    preprocess_config = fields.Text(
        string='Preprocessing Config',
        help='JSON config for image preprocessing',
        default='{"deskew": true, "denoise": true, "enhance_contrast": true}',
    )
    ocr_languages = fields.Char(
        string='OCR Languages',
        default='ur,en',
        help='Comma-separated language codes (e.g., ur,en)',
    )

    # Statistics
    document_count = fields.Integer(
        string='Document Count',
        compute='_compute_document_count',
    )
    avg_confidence = fields.Float(
        string='Avg Confidence',
        compute='_compute_document_count',
    )

    _sql_constraints = [
        ('code_unique', 'unique(code)', 'Document type code must be unique!'),
    ]

    @api.depends('name')
    def _compute_document_count(self):
        for record in self:
            documents = self.env['document.ai.document'].search([
                ('document_type_id', '=', record.id)
            ])
            record.document_count = len(documents)
            if documents:
                record.avg_confidence = sum(d.confidence for d in documents) / len(documents)
            else:
                record.avg_confidence = 0

    def get_extraction_fields(self):
        """Get list of field definitions for extraction."""
        self.ensure_one()
        return [{
            'name': t.field_name,
            'description': t.description,
            'required': t.required,
            'format': t.expected_format,
            'pattern': t.validation_regex,
        } for t in self.extraction_template_ids]

    def get_ocr_languages(self):
        """Get OCR languages as list."""
        self.ensure_one()
        return [lang.strip() for lang in (self.ocr_languages or 'ur,en').split(',')]
