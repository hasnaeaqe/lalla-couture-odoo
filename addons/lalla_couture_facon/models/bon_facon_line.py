from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class CoutureBonFaconLine(models.Model):
    _name = 'couture.bon.facon.line'
    _description = "Ligne de bon de façon"
    _order = 'bon_id, sequence, id'

    bon_id = fields.Many2one('couture.bon.facon', string="Bon de façon", required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    state = fields.Selection(related='bon_id.state', string="État")
    product_id = fields.Many2one(
        'product.product', string="Modèle", required=True,
        domain=[('is_modele_couture', '=', True)],
    )
    tarif = fields.Float(
        string="Tarif de façon", digits='Product Price',
        compute='_compute_tarif', store=True, readonly=False, precompute=True,
    )
    qty_confiee = fields.Integer(string="Qté confiée", required=True, default=1)
    retour_ids = fields.One2many('couture.retour', 'line_id', string="Retours")

    qty_conforme = fields.Integer(string="Conformes", compute='_compute_quantites', store=True)
    qty_defectueuse = fields.Integer(string="Défectueuses", compute='_compute_quantites', store=True)
    qty_retournee = fields.Integer(string="Retournées", compute='_compute_quantites', store=True)
    qty_restante = fields.Integer(string="Restantes", compute='_compute_quantites', store=True)
    sous_total = fields.Float(
        string="Sous-total conforme", compute='_compute_quantites', store=True, digits='Product Price',
    )

    @api.depends('product_id')
    def _compute_tarif(self):
        for line in self:
            line.tarif = line.product_id.tarif_facon

    @api.depends('qty_confiee', 'tarif', 'retour_ids.state', 'retour_ids.qty_conforme', 'retour_ids.qty_defectueuse')
    def _compute_quantites(self):
        for line in self:
            valides = line.retour_ids.filtered(lambda r: r.state == 'valide')
            line.qty_conforme = sum(valides.mapped('qty_conforme'))
            line.qty_defectueuse = sum(valides.mapped('qty_defectueuse'))
            line.qty_retournee = line.qty_conforme + line.qty_defectueuse
            line.qty_restante = line.qty_confiee - line.qty_retournee
            line.sous_total = line.qty_conforme * line.tarif

    @api.depends('product_id', 'bon_id.name')
    def _compute_display_name(self):
        for line in self:
            line.display_name = f"{line.product_id.display_name or ''} ({line.bon_id.name or ''})"

    @api.constrains('qty_confiee', 'tarif')
    def _check_qty_confiee(self):
        for line in self:
            if line.qty_confiee <= 0:
                raise ValidationError(_("La quantité confiée doit être supérieure à zéro."))
            if line.tarif < 0:
                raise ValidationError(_("Le tarif de façon ne peut pas être négatif."))
            retournee = sum(line.retour_ids.mapped('qty_retournee'))
            if retournee > line.qty_confiee:
                raise ValidationError(_(
                    "La quantité confiée ne peut pas être inférieure à la quantité déjà retournée (%s).", retournee,
                ))
