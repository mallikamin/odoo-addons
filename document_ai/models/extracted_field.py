from odoo import models, fields, api


class ExtractedField(models.Model):
    """Extracted field value from document."""

    _name = 'document.ai.extracted.field'
    _description = 'Extracted Field'
    _order = 'sequence, id'

    document_id = fields.Many2one(
        'document.ai.document',
        string='Document',
        required=True,
        ondelete='cascade',
    )
    template_id = fields.Many2one(
        'document.ai.extraction.template',
        string='Template',
    )

    # Field Info
    field_name = fields.Char(
        string='Field Name',
        required=True,
    )
    label = fields.Char(
        string='Label',
    )
    field_type = fields.Selection([
        ('char', 'Text'),
        ('text', 'Long Text'),
        ('integer', 'Integer'),
        ('float', 'Decimal'),
        ('date', 'Date'),
        ('monetary', 'Monetary'),
        ('selection', 'Selection'),
    ], string='Field Type', default='char')
    sequence = fields.Integer(
        related='template_id.sequence',
        store=True,
    )

    # Values
    value = fields.Char(
        string='Extracted Value',
    )
    original_value = fields.Char(
        string='Original Value',
        help='Value before correction',
    )
    confidence = fields.Float(
        string='Confidence',
        help='Extraction confidence (0-1)',
    )

    # Review
    is_corrected = fields.Boolean(
        string='Corrected',
        help='Was this value manually corrected?',
    )
    corrected_by = fields.Many2one(
        'res.users',
        string='Corrected By',
    )
    correction_note = fields.Char(
        string='Correction Note',
    )

    # Validation
    is_valid = fields.Boolean(
        string='Valid',
        compute='_compute_is_valid',
        store=True,
    )
    validation_error = fields.Char(
        string='Validation Error',
    )

    # Source location (from OCR blocks)
    source_bbox = fields.Char(
        string='Source Bounding Box',
        help='JSON bounding box of source text',
    )

    @api.depends('value', 'template_id')
    def _compute_is_valid(self):
        for field in self:
            field.is_valid = True
            field.validation_error = False

            if not field.value:
                if field.template_id and field.template_id.required:
                    field.is_valid = False
                    field.validation_error = 'Required field is empty'
                continue

            if field.template_id and field.template_id.validation_regex:
                import re
                pattern = field.template_id.validation_regex
                if not re.match(pattern, field.value):
                    field.is_valid = False
                    field.validation_error = f'Does not match pattern: {pattern}'

    def write(self, vals):
        """Track corrections."""
        if 'value' in vals:
            for field in self:
                if field.value and field.value != vals['value']:
                    # This is a correction
                    if not field.original_value:
                        vals['original_value'] = field.value
                    vals['is_corrected'] = True
                    vals['corrected_by'] = self.env.uid

        return super().write(vals)

    def action_revert_correction(self):
        """Revert to original extracted value."""
        for field in self:
            if field.original_value:
                field.write({
                    'value': field.original_value,
                    'original_value': False,
                    'is_corrected': False,
                    'corrected_by': False,
                })
