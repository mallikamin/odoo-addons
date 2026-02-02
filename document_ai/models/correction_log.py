from odoo import models, fields, api


class CorrectionLog(models.Model):
    """Log of corrections for learning."""

    _name = 'document.ai.correction.log'
    _description = 'Correction Log'
    _order = 'create_date desc'

    document_id = fields.Many2one(
        'document.ai.document',
        string='Document',
        required=True,
        ondelete='cascade',
    )
    document_type_id = fields.Many2one(
        'document.ai.type',
        string='Document Type',
        related='document_id.document_type_id',
        store=True,
    )
    field_name = fields.Char(
        string='Field Name',
        required=True,
    )

    # Values
    original_value = fields.Char(
        string='Original Value',
        help='Value extracted by AI',
    )
    corrected_value = fields.Char(
        string='Corrected Value',
        help='Value after human correction',
    )

    # Context
    ocr_snippet = fields.Text(
        string='OCR Context',
        help='Surrounding OCR text for learning',
    )

    # User
    corrected_by = fields.Many2one(
        'res.users',
        string='Corrected By',
        default=lambda self: self.env.user,
    )

    @api.model
    def log_correction(self, document_id, field_name, original, corrected, ocr_context=None):
        """Log a correction for future learning."""
        return self.create({
            'document_id': document_id,
            'field_name': field_name,
            'original_value': original,
            'corrected_value': corrected,
            'ocr_snippet': ocr_context,
        })

    @api.model
    def get_correction_patterns(self, document_type_id, field_name, limit=100):
        """
        Get correction patterns for a field.

        Returns patterns that can be used to improve extraction.
        """
        corrections = self.search([
            ('document_type_id', '=', document_type_id),
            ('field_name', '=', field_name),
        ], limit=limit, order='create_date desc')

        patterns = {}
        for correction in corrections:
            key = correction.original_value
            if key not in patterns:
                patterns[key] = {
                    'original': key,
                    'corrections': [],
                    'most_common': None,
                }
            patterns[key]['corrections'].append(correction.corrected_value)

        # Find most common correction for each original
        for key, pattern in patterns.items():
            if pattern['corrections']:
                from collections import Counter
                counter = Counter(pattern['corrections'])
                pattern['most_common'] = counter.most_common(1)[0][0]

        return patterns
