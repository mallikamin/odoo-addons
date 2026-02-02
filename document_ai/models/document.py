import base64
import json
import logging
from datetime import datetime

from odoo import models, fields, api, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class Document(models.Model):
    """AI-processed document."""

    _name = 'document.ai.document'
    _description = 'AI Document'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    name = fields.Char(
        string='Name',
        required=True,
        tracking=True,
    )
    reference = fields.Char(
        string='Reference',
        readonly=True,
        copy=False,
        default='New',
    )

    # Document File
    file = fields.Binary(
        string='Document File',
        required=True,
        attachment=True,
    )
    file_name = fields.Char(
        string='File Name',
    )
    file_type = fields.Selection([
        ('image', 'Image'),
        ('pdf', 'PDF'),
    ], string='File Type', compute='_compute_file_type', store=True)

    # Processing
    state = fields.Selection([
        ('draft', 'Draft'),
        ('queued', 'Queued'),
        ('processing', 'Processing'),
        ('extracted', 'Extracted'),
        ('review', 'Under Review'),
        ('done', 'Done'),
        ('error', 'Error'),
    ], string='Status', default='draft', tracking=True, required=True)

    document_type_id = fields.Many2one(
        'document.ai.type',
        string='Document Type',
        tracking=True,
    )
    auto_classified = fields.Boolean(
        string='Auto Classified',
        help='Was document type auto-detected?',
    )

    # OCR Results
    ocr_text = fields.Text(
        string='OCR Text',
        readonly=True,
    )
    ocr_confidence = fields.Float(
        string='OCR Confidence',
        readonly=True,
    )
    ocr_blocks = fields.Text(
        string='OCR Blocks (JSON)',
        readonly=True,
    )

    # Extraction Results
    extracted_field_ids = fields.One2many(
        'document.ai.extracted.field',
        'document_id',
        string='Extracted Fields',
    )
    confidence = fields.Float(
        string='Extraction Confidence',
        compute='_compute_confidence',
        store=True,
    )

    # Processed Image
    processed_image = fields.Binary(
        string='Processed Image',
        attachment=True,
        help='Preprocessed image used for OCR',
    )

    # Processing Info
    processing_time = fields.Float(
        string='Processing Time (s)',
        readonly=True,
    )
    processing_log = fields.Text(
        string='Processing Log',
        readonly=True,
    )
    error_message = fields.Text(
        string='Error Message',
        readonly=True,
    )

    # Integration
    linked_record_model = fields.Char(
        string='Linked Model',
    )
    linked_record_id = fields.Integer(
        string='Linked Record ID',
    )
    linked_record_ref = fields.Char(
        string='Linked Record',
        compute='_compute_linked_record_ref',
    )

    # Review
    reviewed_by = fields.Many2one(
        'res.users',
        string='Reviewed By',
    )
    reviewed_date = fields.Datetime(
        string='Reviewed Date',
    )
    correction_count = fields.Integer(
        string='Corrections Made',
        compute='_compute_correction_count',
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('reference', 'New') == 'New':
                vals['reference'] = self.env['ir.sequence'].next_by_code(
                    'document.ai.document'
                ) or 'New'
        return super().create(vals_list)

    @api.depends('file_name')
    def _compute_file_type(self):
        for doc in self:
            if doc.file_name:
                ext = doc.file_name.lower().split('.')[-1]
                if ext in ('jpg', 'jpeg', 'png', 'gif', 'bmp', 'tiff'):
                    doc.file_type = 'image'
                elif ext == 'pdf':
                    doc.file_type = 'pdf'
                else:
                    doc.file_type = 'image'  # Default
            else:
                doc.file_type = 'image'

    @api.depends('extracted_field_ids.confidence')
    def _compute_confidence(self):
        for doc in self:
            fields_with_conf = doc.extracted_field_ids.filtered(
                lambda f: f.confidence > 0
            )
            if fields_with_conf:
                doc.confidence = sum(
                    f.confidence for f in fields_with_conf
                ) / len(fields_with_conf)
            else:
                doc.confidence = 0

    @api.depends('extracted_field_ids.is_corrected')
    def _compute_correction_count(self):
        for doc in self:
            doc.correction_count = len(
                doc.extracted_field_ids.filtered('is_corrected')
            )

    def _compute_linked_record_ref(self):
        for doc in self:
            if doc.linked_record_model and doc.linked_record_id:
                try:
                    record = self.env[doc.linked_record_model].browse(
                        doc.linked_record_id
                    )
                    doc.linked_record_ref = record.display_name
                except Exception:
                    doc.linked_record_ref = False
            else:
                doc.linked_record_ref = False

    # Actions
    def action_queue(self):
        """Queue document for processing."""
        self.write({'state': 'queued', 'error_message': False})

    def action_process(self):
        """Process document immediately."""
        self.ensure_one()

        if not self.file:
            raise UserError(_("No file uploaded!"))

        self.write({'state': 'processing'})

        try:
            # Import pipeline
            from ..services.pipeline import ProcessingPipeline

            # Get configuration
            config = self._get_processing_config()

            # Initialize pipeline
            pipeline = ProcessingPipeline(config)

            # Get file data
            file_data = base64.b64decode(self.file)

            # Get fields if document type is set
            fields_to_extract = None
            doc_type_code = None
            if self.document_type_id:
                doc_type_code = self.document_type_id.code
                fields_to_extract = self.document_type_id.get_extraction_fields()

            # Process
            result = pipeline.process_document(
                image_data=file_data,
                document_type=doc_type_code,
                fields=fields_to_extract,
                auto_classify=not bool(self.document_type_id),
            )

            # Update document
            self._apply_processing_result(result)

        except Exception as e:
            _logger.error(f"Document processing failed: {e}")
            self.write({
                'state': 'error',
                'error_message': str(e),
            })

    def _get_processing_config(self):
        """Get processing configuration."""
        ICP = self.env['ir.config_parameter'].sudo()
        return {
            'ollama_url': ICP.get_param(
                'document_ai.ollama_url',
                'http://localhost:11434'
            ),
            'model': ICP.get_param(
                'document_ai.ollama_model',
                'mistral:7b-instruct-v0.2-q4_K_M'
            ),
            'languages': self.document_type_id.get_ocr_languages()
                if self.document_type_id else ['ur', 'en'],
        }

    def _apply_processing_result(self, result):
        """Apply processing result to document."""
        vals = {
            'ocr_text': result.get('ocr_text', ''),
            'ocr_confidence': result.get('stages', {}).get('ocr', {}).get('confidence', 0),
            'ocr_blocks': json.dumps(result.get('ocr_blocks', [])),
            'processing_time': result.get('processing_time', {}).get('total', 0),
            'processing_log': json.dumps(result.get('stages', {}), indent=2),
        }

        # Set document type if auto-classified
        if result.get('document_type') and not self.document_type_id:
            doc_type = self.env['document.ai.type'].search([
                ('code', '=', result['document_type'])
            ], limit=1)
            if doc_type:
                vals['document_type_id'] = doc_type.id
                vals['auto_classified'] = True

        # Handle errors
        if not result.get('success'):
            vals['state'] = 'error'
            vals['error_message'] = result.get('error', 'Unknown error')
        else:
            vals['state'] = 'extracted'

        self.write(vals)

        # Create extracted fields
        if result.get('extracted_fields'):
            self._create_extracted_fields(result['extracted_fields'])

    def _create_extracted_fields(self, extracted: dict):
        """Create extracted field records."""
        # Clear existing
        self.extracted_field_ids.unlink()

        ExtractedField = self.env['document.ai.extracted.field']

        for field_name, value in extracted.items():
            # Find template
            template = self.env['document.ai.extraction.template'].search([
                ('document_type_id', '=', self.document_type_id.id),
                ('field_name', '=', field_name),
            ], limit=1)

            ExtractedField.create({
                'document_id': self.id,
                'field_name': field_name,
                'label': template.label if template else field_name,
                'value': str(value) if value else '',
                'field_type': template.field_type if template else 'char',
                'template_id': template.id if template else False,
                'confidence': 0.8,  # Default confidence
            })

    def action_mark_reviewed(self):
        """Mark document as reviewed."""
        self.write({
            'state': 'done',
            'reviewed_by': self.env.uid,
            'reviewed_date': fields.Datetime.now(),
        })

    def action_send_to_review(self):
        """Send to review queue."""
        self.write({'state': 'review'})

    def action_reset_to_draft(self):
        """Reset to draft state."""
        self.write({
            'state': 'draft',
            'error_message': False,
        })

    def action_reprocess(self):
        """Reprocess document."""
        self.action_process()

    @api.model
    def _cron_process_queued(self, limit=10):
        """Cron job to process queued documents."""
        documents = self.search([
            ('state', '=', 'queued')
        ], limit=limit, order='create_date asc')

        for doc in documents:
            try:
                doc.action_process()
                self.env.cr.commit()
            except Exception as e:
                _logger.error(f"Cron processing failed for {doc.reference}: {e}")
                doc.write({
                    'state': 'error',
                    'error_message': str(e),
                })
                self.env.cr.commit()

        return True

    def action_open_linked_record(self):
        """Open linked record."""
        self.ensure_one()
        if not self.linked_record_model or not self.linked_record_id:
            return

        return {
            'type': 'ir.actions.act_window',
            'res_model': self.linked_record_model,
            'res_id': self.linked_record_id,
            'view_mode': 'form',
            'target': 'current',
        }
