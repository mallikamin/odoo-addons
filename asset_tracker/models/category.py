from odoo import models, fields, api


class AssetCategory(models.Model):
    _name = 'asset.category'
    _description = 'Asset Category'
    _order = 'name'

    name = fields.Char(
        string='Category Name',
        required=True,
        translate=True,
    )
    description = fields.Text(
        string='Description',
    )
    code = fields.Char(
        string='Code',
        help='Short code for asset numbering (e.g., COM for Computers)',
    )
    parent_id = fields.Many2one(
        'asset.category',
        string='Parent Category',
        ondelete='restrict',
    )
    child_ids = fields.One2many(
        'asset.category',
        'parent_id',
        string='Sub Categories',
    )
    asset_count = fields.Integer(
        string='Asset Count',
        compute='_compute_asset_count',
    )
    active = fields.Boolean(
        default=True,
    )

    @api.depends('name')
    def _compute_asset_count(self):
        for category in self:
            category.asset_count = self.env['asset.asset'].search_count([
                ('category_id', '=', category.id)
            ])

    def name_get(self):
        result = []
        for record in self:
            if record.code:
                name = f'[{record.code}] {record.name}'
            else:
                name = record.name
            result.append((record.id, name))
        return result
