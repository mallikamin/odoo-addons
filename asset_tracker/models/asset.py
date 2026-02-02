from odoo import models, fields, api
from odoo.exceptions import ValidationError
from datetime import date


class Asset(models.Model):
    _name = 'asset.asset'
    _description = 'Asset'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'

    # Basic Information
    name = fields.Char(
        string='Asset Name',
        required=True,
        tracking=True,
    )
    reference = fields.Char(
        string='Reference',
        readonly=True,
        copy=False,
        default='New',
    )
    serial_number = fields.Char(
        string='Serial Number',
        tracking=True,
    )
    barcode = fields.Char(
        string='Barcode',
    )
    description = fields.Html(
        string='Description',
    )
    image = fields.Binary(
        string='Image',
    )

    # Classification
    category_id = fields.Many2one(
        'asset.category',
        string='Category',
        required=True,
        tracking=True,
    )

    # Status & Workflow
    state = fields.Selection([
        ('draft', 'Draft'),
        ('available', 'Available'),
        ('assigned', 'Assigned'),
        ('maintenance', 'In Maintenance'),
        ('retired', 'Retired'),
    ], string='Status', default='draft', tracking=True, required=True)

    # Assignment
    assigned_to = fields.Many2one(
        'res.users',
        string='Assigned To',
        tracking=True,
    )
    assigned_date = fields.Date(
        string='Assigned Date',
    )
    department_id = fields.Many2one(
        'res.partner',
        string='Department',
        help='Department or location where asset is assigned',
    )

    # Financial
    purchase_date = fields.Date(
        string='Purchase Date',
    )
    purchase_value = fields.Float(
        string='Purchase Value',
        tracking=True,
    )
    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        default=lambda self: self.env.company.currency_id,
    )
    current_value = fields.Float(
        string='Current Value',
        help='Depreciated value',
    )
    vendor_id = fields.Many2one(
        'res.partner',
        string='Vendor',
    )

    # Warranty & Maintenance
    warranty_expiry = fields.Date(
        string='Warranty Expiry',
    )
    warranty_status = fields.Selection([
        ('active', 'Under Warranty'),
        ('expired', 'Warranty Expired'),
    ], string='Warranty Status', compute='_compute_warranty_status', store=True)

    last_maintenance_date = fields.Date(
        string='Last Maintenance',
    )
    next_maintenance_date = fields.Date(
        string='Next Maintenance',
    )
    maintenance_notes = fields.Text(
        string='Maintenance Notes',
    )

    # Technical
    active = fields.Boolean(
        default=True,
    )
    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
    )

    # Computed
    age_days = fields.Integer(
        string='Age (Days)',
        compute='_compute_age',
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('reference', 'New') == 'New':
                vals['reference'] = self.env['ir.sequence'].next_by_code('asset.asset') or 'New'
        return super().create(vals_list)

    @api.depends('warranty_expiry')
    def _compute_warranty_status(self):
        today = date.today()
        for asset in self:
            if asset.warranty_expiry:
                asset.warranty_status = 'active' if asset.warranty_expiry >= today else 'expired'
            else:
                asset.warranty_status = False

    @api.depends('purchase_date')
    def _compute_age(self):
        today = date.today()
        for asset in self:
            if asset.purchase_date:
                asset.age_days = (today - asset.purchase_date).days
            else:
                asset.age_days = 0

    # Workflow Actions
    def action_confirm(self):
        """Move from draft to available."""
        self.write({'state': 'available'})

    def action_assign(self):
        """Mark as assigned."""
        for asset in self:
            if not asset.assigned_to:
                raise ValidationError('Please select a user to assign the asset to.')
        self.write({
            'state': 'assigned',
            'assigned_date': date.today(),
        })

    def action_return(self):
        """Return asset - make available again."""
        self.write({
            'state': 'available',
            'assigned_to': False,
            'assigned_date': False,
        })

    def action_maintenance(self):
        """Send to maintenance."""
        self.write({'state': 'maintenance'})

    def action_maintenance_done(self):
        """Complete maintenance."""
        self.write({
            'state': 'available',
            'last_maintenance_date': date.today(),
        })

    def action_retire(self):
        """Retire the asset."""
        self.write({
            'state': 'retired',
            'active': False,
        })

    def action_reactivate(self):
        """Reactivate a retired asset."""
        self.write({
            'state': 'available',
            'active': True,
        })
