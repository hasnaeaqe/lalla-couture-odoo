from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.fields import Command


class CoutureRetour(models.Model):
    _name = 'couture.retour'
    _description = "Retour et contrôle qualité"
    _inherit = ['mail.thread']
    _order = 'date_retour desc, id desc'

    name = fields.Char(
        string="Référence", required=True, readonly=True, copy=False, default=lambda self: _("Nouveau"),
    )
    bon_id = fields.Many2one(
        'couture.bon.facon', string="Bon de façon", required=True, ondelete='cascade', index=True,
        domain=[('state', 'in', ('confirme', 'en_cours'))],
    )
    line_id = fields.Many2one(
        'couture.bon.facon.line', string="Modèle retourné", required=True, ondelete='cascade',
        domain="[('bon_id', '=', bon_id)]",
    )
    product_id = fields.Many2one(related='line_id.product_id', string="Modèle", store=True)
    couturiere_id = fields.Many2one(related='bon_id.couturiere_id', string="Couturière", store=True)
    user_id = fields.Many2one(
        'res.users', string="Contrôlé par", default=lambda self: self.env.user,
    )
    date_retour = fields.Date(string="Date de retour", required=True, default=fields.Date.context_today)
    qty_conforme = fields.Integer(string="Pièces conformes")
    qty_defectueuse = fields.Integer(string="Pièces défectueuses")
    qty_retournee = fields.Integer(string="Pièces retournées", compute='_compute_qty_retournee', store=True)
    motif_defaut = fields.Char(string="Motif du défaut")
    montant_conforme = fields.Float(
        string="Montant conforme", compute='_compute_qty_retournee', store=True, digits='Product Price',
    )
    state = fields.Selection(
        [('brouillon', "Brouillon"), ('valide', "Validé")],
        string="État", default='brouillon', required=True, readonly=True, copy=False, tracking=True,
    )
    picking_id = fields.Many2one('stock.picking', string="Réception en stock", readonly=True, copy=False)

    @api.depends('qty_conforme', 'qty_defectueuse', 'line_id.tarif')
    def _compute_qty_retournee(self):
        # RG5 : pièces retournées = conformes + défectueuses
        for retour in self:
            retour.qty_retournee = retour.qty_conforme + retour.qty_defectueuse
            retour.montant_conforme = retour.qty_conforme * retour.line_id.tarif

    @api.onchange('bon_id')
    def _onchange_bon_id(self):
        if self.line_id and self.line_id.bon_id != self.bon_id:
            self.line_id = False
        if self.bon_id and not self.line_id and len(self.bon_id.line_ids) == 1:
            self.line_id = self.bon_id.line_ids

    @api.constrains('qty_conforme', 'qty_defectueuse', 'line_id', 'bon_id')
    def _check_quantite(self):
        for retour in self:
            if retour.qty_conforme < 0 or retour.qty_defectueuse < 0:
                raise ValidationError(_("Les quantités ne peuvent pas être négatives."))
            if retour.qty_retournee <= 0:
                raise ValidationError(_("Un retour doit contenir au moins une pièce."))
            if retour.line_id.bon_id != retour.bon_id:
                raise ValidationError(_("Le modèle retourné doit appartenir au bon de façon choisi."))
            # RG4 : total retourné ≤ quantité confiée
            total = sum(retour.line_id.retour_ids.mapped('qty_retournee'))
            if total > retour.line_id.qty_confiee:
                raise ValidationError(_(
                    "Quantité retournée trop élevée pour %(modele)s : %(total)s retournées "
                    "pour %(confiee)s confiées.",
                    modele=retour.product_id.display_name, total=total, confiee=retour.line_id.qty_confiee,
                ))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name') or vals['name'] == _("Nouveau"):
                vals['name'] = self.env['ir.sequence'].next_by_code('couture.retour') or _("Nouveau")
        return super().create(vals_list)

    def write(self, vals):
        champs_bloques = {'bon_id', 'line_id', 'qty_conforme', 'qty_defectueuse'}
        if champs_bloques & set(vals) and any(r.state == 'valide' for r in self):
            raise UserError(_("Un retour validé ne peut plus être modifié."))
        return super().write(vals)

    def unlink(self):
        if any(r.state == 'valide' for r in self):
            raise UserError(_("Un retour validé ne peut pas être supprimé."))
        return super().unlink()

    def action_valider(self):
        for retour in self:
            if retour.state != 'brouillon':
                raise UserError(_("Ce retour est déjà validé."))
            if retour.bon_id.state not in ('confirme', 'en_cours'):
                raise UserError(_("Le bon de façon doit être confirmé ou en cours."))
            if retour.qty_conforme > 0:
                # sudo : le responsable qualité n'a pas forcément les droits Inventaire
                retour.picking_id = retour.sudo()._creer_reception_stock()
            retour.state = 'valide'
            retour.bon_id.sudo()._mettre_a_jour_etat()
        return True

    def _creer_reception_stock(self):
        """Entrée en stock des pièces conformes (réception validée automatiquement)."""
        self.ensure_one()
        warehouse = self.env['stock.warehouse'].search([('company_id', '=', self.env.company.id)], limit=1)
        if not warehouse:
            raise UserError(_("Aucun entrepôt n'est configuré."))
        picking_type = warehouse.in_type_id
        source = self.env.ref('stock.stock_location_suppliers')
        destination = picking_type.default_location_dest_id or warehouse.lot_stock_id
        product = self.product_id
        picking = self.env['stock.picking'].create({
            'partner_id': self.couturiere_id.id,
            'picking_type_id': picking_type.id,
            'location_id': source.id,
            'location_dest_id': destination.id,
            'origin': f"{self.bon_id.name} / {self.name}",
            'move_ids': [Command.create({
                'product_id': product.id,
                'product_uom_qty': self.qty_conforme,
                'product_uom': product.uom_id.id,
                'location_id': source.id,
                'location_dest_id': destination.id,
            })],
        })
        picking.action_confirm()
        for move in picking.move_ids:
            move.quantity = move.product_uom_qty
            move.picked = True
        picking.with_context(skip_backorder=True).button_validate()
        return picking
