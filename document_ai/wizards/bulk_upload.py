from odoo import models, fields, api, _
from odoo.exceptions import UserError
import base64


class BulkUploadWizard(models.TransientModel):
    """Wizard for bulk document upload."""

    _name = 'document.ai.bulk.upload.wizard'
    _description = 'Bulk Upload Wizard'

    document_type_id = fields.Many2one(
        'document.ai.type',
        string='Document Type',
        help='Leave empty for auto-classification',
    )
    file_ids = fields.Many2many(
        'ir.attachment',
        string='Files',
        help='Select multiple files to upload',
    )
    auto_process = fields.Boolean(
        string='Auto Process',
        default=True,
        help='Automatically queue documents for processing',
    )

    # For direct file upload
    file_data = fields.Binary(
        string='File',
    )
    file_name = fields.Char(
        string='File Name',
    )

    document_count = fields.Integer(
        string='Documents to Create',
        compute='_compute_document_count',
    )

    @api.depends('file_ids', 'file_data')
    def _compute_document_count(self):
        for wizard in self:
            count = len(wizard.file_ids)
            if wizard.file_data:
                count += 1
            wizard.document_count = count

    def action_upload(self):
        """Process the upload."""
        self.ensure_one()

        Document = self.env['document.ai.document']
        created_docs = Document

        # Process attachment files
        for attachment in self.file_ids:
            doc = Document.create({
                'name': attachment.name or 'Document',
                'file': attachment.datas,
                'file_name': attachment.name,
                'document_type_id': self.document_type_id.id if self.document_type_id else False,
            })
            created_docs |= doc

        # Process direct file upload
        if self.file_data:
            doc = Document.create({
                'name': self.file_name or 'Document',
                'file': self.file_data,
                'file_name': self.file_name,
                'document_type_id': self.document_type_id.id if self.document_type_id else False,
            })
            created_docs |= doc

        if not created_docs:
            raise UserError(_("No files selected for upload!"))

        # Auto-queue for processing
        if self.auto_process:
            created_docs.action_queue()

        # Return action to view created documents
        return {
            'type': 'ir.actions.act_window',
            'name': _('Uploaded Documents'),
            'res_model': 'document.ai.document',
            'view_mode': 'tree,form',
            'domain': [('id', 'in', created_docs.ids)],
            'context': {'search_default_draft': 1},
        }
