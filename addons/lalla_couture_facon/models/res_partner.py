from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    is_couturiere = fields.Boolean(string="Est une couturière")
    bon_facon_ids = fields.One2many('couture.bon.facon', 'couturiere_id', string="Bons de façon")
    bon_facon_count = fields.Integer(compute='_compute_bon_facon_count', string="Nombre de bons")

    def _compute_bon_facon_count(self):
        for partner in self:
            partner.bon_facon_count = len(partner.bon_facon_ids)

    def action_view_bons_facon(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('lalla_couture_facon.action_bon_facon')
        action['domain'] = [('couturiere_id', '=', self.id)]
        action['context'] = {'default_couturiere_id': self.id}
        return action
