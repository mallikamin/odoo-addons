from odoo import models, fields, api


class ExtractionTemplate(models.Model):
    """Field extraction template for document types."""

    _name = 'document.ai.extraction.template'
    _description = 'Extraction Template'
    _order = 'sequence, id'

    document_type_id = fields.Many2one(
        'document.ai.type',
        string='Document Type',
        required=True,
        ondelete='cascade',
    )

    # Field Definition
    field_name = fields.Char(
        string='Field Name',
        required=True,
        help='Technical name for the field (snake_case)',
    )
    label = fields.Char(
        string='Label',
        required=True,
        translate=True,
        help='Human-readable label',
    )
    description = fields.Text(
        string='Description',
        help='Description to help LLM understand what to extract',
    )
    sequence = fields.Integer(
        string='Sequence',
        default=10,
    )

    # Extraction Config
    field_type = fields.Selection([
        ('char', 'Text'),
        ('text', 'Long Text'),
        ('integer', 'Integer'),
        ('float', 'Decimal'),
        ('date', 'Date'),
        ('monetary', 'Monetary'),
        ('selection', 'Selection'),
    ], string='Field Type', default='char', required=True)

    required = fields.Boolean(
        string='Required',
        help='Is this field required?',
    )
    expected_format = fields.Char(
        string='Expected Format',
        help='Format hint (e.g., YYYY-MM-DD, XXXXX-XXXXXXX-X)',
    )
    validation_regex = fields.Char(
        string='Validation Regex',
        help='Regular expression for validation',
    )
    selection_options = fields.Text(
        string='Selection Options',
        help='For selection fields: one option per line',
    )

    # Mapping
    target_model = fields.Char(
        string='Target Model',
        help='Odoo model to map to (e.g., res.partner)',
    )
    target_field = fields.Char(
        string='Target Field',
        help='Field in target model to map to',
    )

    # Region hints (optional)
    region_hint = fields.Selection([
        ('top', 'Top'),
        ('bottom', 'Bottom'),
        ('left', 'Left'),
        ('right', 'Right'),
        ('center', 'Center'),
        ('top_left', 'Top Left'),
        ('top_right', 'Top Right'),
        ('bottom_left', 'Bottom Left'),
        ('bottom_right', 'Bottom Right'),
    ], string='Region Hint', help='Hint about where this field typically appears')

    active = fields.Boolean(
        default=True,
    )

    _sql_constraints = [
        ('field_type_unique', 'unique(document_type_id, field_name)',
         'Field name must be unique per document type!'),
    ]

    def name_get(self):
        return [(r.id, f"{r.document_type_id.name} / {r.label}") for r in self]
