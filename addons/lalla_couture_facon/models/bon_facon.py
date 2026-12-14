from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.fields import Command


class CoutureBonFacon(models.Model):
    _name = 'couture.bon.facon'
    _description = "Bon de façon"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_confie desc, id desc'

    name = fields.Char(
        string="Référence", required=True, readonly=True, copy=False, default=lambda self: _("Nouveau"),
    )
    couturiere_id = fields.Many2one(
        'res.partner', string="Couturière", required=True, tracking=True,
        domain=[('is_couturiere', '=', True)],
    )
    user_id = fields.Many2one(
        'res.users', string="Responsable atelier", default=lambda self: self.env.user, tracking=True,
    )
    date_confie = fields.Date(string="Date de remise", required=True, default=fields.Date.context_today)
    date_prevue = fields.Date(string="Date de retour prévue", required=True, tracking=True)
    state = fields.Selection(
        [
            ('brouillon', "Brouillon"),
            ('confirme', "Confirmé"),
            ('en_cours', "En cours"),
            ('termine', "Terminé"),
            ('facture', "Facturé"),
            ('annule', "Annulé"),
        ],
        string="État", default='brouillon', required=True, readonly=True, copy=False, tracking=True,
    )
    avance = fields.Float(string="Avance versée", digits='Product Price', tracking=True)
    note = fields.Text(string="Remarques")

    line_ids = fields.One2many('couture.bon.facon.line', 'bon_id', string="Modèles confiés", copy=True)
    retour_ids = fields.One2many('couture.retour', 'bon_id', string="Retours")
    facture_id = fields.Many2one('account.move', string="Facture fournisseur", readonly=True, copy=False)

    # ---- Champs calculés ----
    qty_confiee_total = fields.Integer(string="Pièces confiées", compute='_compute_totaux', store=True)
    qty_conforme_total = fields.Integer(string="Pièces conformes", compute='_compute_totaux', store=True)
    qty_defectueuse_total = fields.Integer(string="Pièces défectueuses", compute='_compute_totaux', store=True)
    qty_restante_total = fields.Integer(string="Pièces restantes", compute='_compute_totaux', store=True)
    montant_prevu = fields.Float(
        string="Montant prévu", compute='_compute_totaux', store=True, digits='Product Price',
        help="Somme des quantités confiées × tarif de façon.",
    )
    montant_conforme = fields.Float(
        string="Montant des pièces conformes", compute='_compute_totaux', store=True, digits='Product Price',
    )
    montant_net = fields.Float(
        string="Montant net à payer", compute='_compute_totaux', store=True, digits='Product Price',
        help="(Pièces conformes × tarif) − avance. Ne peut pas être négatif.",
    )
    taux_defaut = fields.Float(
        string="Taux de défaut (%)", compute='_compute_totaux', store=True, aggregator='avg', digits=(5, 2),
    )
    en_retard = fields.Boolean(
        string="En retard", compute='_compute_en_retard', search='_search_en_retard',
    )
    retour_count = fields.Integer(compute='_compute_counts', string="Nombre de retours")
    picking_count = fields.Integer(compute='_compute_counts', string="Nombre de réceptions")

    @api.depends(
        'avance', 'line_ids.qty_confiee', 'line_ids.tarif', 'line_ids.qty_conforme',
        'line_ids.qty_defectueuse', 'line_ids.qty_restante', 'line_ids.sous_total',
    )
    def _compute_totaux(self):
        for bon in self:
            lines = bon.line_ids
            bon.qty_confiee_total = sum(lines.mapped('qty_confiee'))
            bon.qty_conforme_total = sum(lines.mapped('qty_conforme'))
            bon.qty_defectueuse_total = sum(lines.mapped('qty_defectueuse'))
            bon.qty_restante_total = sum(lines.mapped('qty_restante'))
            bon.montant_prevu = sum(line.qty_confiee * line.tarif for line in lines)
            bon.montant_conforme = sum(lines.mapped('sous_total'))
            # RG6 : montant net = (pièces conformes × tarif) − avance
            bon.montant_net = max(bon.montant_conforme - bon.avance, 0.0)
            # RG9 : taux de défaut = défectueuses / contrôlées × 100
            controlees = bon.qty_conforme_total + bon.qty_defectueuse_total
            bon.taux_defaut = (bon.qty_defectueuse_total / controlees * 100.0) if controlees else 0.0

    @api.depends('date_prevue', 'state')
    def _compute_en_retard(self):
        # RG8 : date prévue dépassée et des pièces ne sont pas encore retournées
        today = fields.Date.context_today(self)
        for bon in self:
            bon.en_retard = bool(
                bon.state in ('confirme', 'en_cours') and bon.date_prevue and bon.date_prevue < today
            )

    def _search_en_retard(self, operator, value):
        if operator not in ('=', '!=', 'in', 'not in'):
            return NotImplemented
        today = fields.Date.context_today(self)
        domain = [('state', 'in', ('confirme', 'en_cours')), ('date_prevue', '<', today)]
        positive = (operator == '=' and value) or (operator == '!=' and not value) \
            or (operator == 'in' and True in value) or (operator == 'not in' and True not in value)
        return domain if positive else ['!', '&'] + domain

    def _compute_counts(self):
        for bon in self:
            bon.retour_count = len(bon.retour_ids)
            bon.picking_count = len(bon.retour_ids.picking_id)

    # ---- Contraintes ----
    @api.constrains('avance', 'line_ids')
    def _check_avance(self):
        # RG7 : l'avance ne peut pas dépasser le montant total prévu
        for bon in self:
            if bon.avance < 0:
                raise ValidationError(_("L'avance ne peut pas être négative."))
            if bon.avance > bon.montant_prevu:
                raise ValidationError(_(
                    "L'avance (%(avance).2f) ne peut pas dépasser le montant prévu du bon (%(prevu).2f).",
                    avance=bon.avance, prevu=bon.montant_prevu,
                ))

    @api.constrains('date_confie', 'date_prevue')
    def _check_dates(self):
        for bon in self:
            if bon.date_prevue and bon.date_confie and bon.date_prevue < bon.date_confie:
                raise ValidationError(_("La date de retour prévue doit être après la date de remise."))

    # ---- ORM ----
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name') or vals['name'] == _("Nouveau"):
                vals['name'] = self.env['ir.sequence'].next_by_code('couture.bon.facon') or _("Nouveau")
        return super().create(vals_list)

    def unlink(self):
        if any(bon.state not in ('brouillon', 'annule') for bon in self):
            raise UserError(_("Seuls les bons en brouillon ou annulés peuvent être supprimés."))
        return super().unlink()

    # ---- Workflow ----
    def action_confirmer(self):
        for bon in self:
            if bon.state != 'brouillon':
                raise UserError(_("Seul un bon en brouillon peut être confirmé."))
            if not bon.line_ids:
                raise UserError(_("Ajoutez au moins un modèle avant de confirmer le bon."))
            bon.state = 'confirme'
        return True

    def action_annuler(self):
        for bon in self:
            if bon.state not in ('brouillon', 'confirme'):
                raise UserError(_("Ce bon ne peut plus être annulé."))
            if bon.retour_ids:
                raise UserError(_("Impossible d'annuler un bon qui a déjà des retours."))
            bon.state = 'annule'
        return True

    def action_remettre_brouillon(self):
        for bon in self:
            if bon.state != 'annule':
                raise UserError(_("Seul un bon annulé peut être remis en brouillon."))
            bon.state = 'brouillon'
        return True

    def _mettre_a_jour_etat(self):
        """Appelé après la validation d'un retour."""
        for bon in self:
            if bon.state not in ('confirme', 'en_cours'):
                continue
            bon.state = 'termine' if bon.qty_restante_total <= 0 else 'en_cours'

    def action_creer_facture(self):
        self.ensure_one()
        if self.state != 'termine':
            raise UserError(_("La facture ne peut être générée que pour un bon terminé."))
        if self.facture_id:
            raise UserError(_("Ce bon est déjà facturé."))
        if not self.qty_conforme_total:
            raise UserError(_("Aucune pièce conforme : il n'y a rien à facturer."))

        lignes = []
        for line in self.line_ids.filtered(lambda l: l.qty_conforme > 0):
            lignes.append(Command.create({
                'product_id': line.product_id.id,
                'name': _("Façon %(modele)s - %(bon)s", modele=line.product_id.display_name, bon=self.name),
                'quantity': line.qty_conforme,
                'price_unit': line.tarif,
                'tax_ids': [Command.clear()],
            }))
        # L'avance est déduite dans la limite du montant des pièces conformes
        deduction = min(self.avance, self.montant_conforme)
        if deduction > 0:
            lignes.append(Command.create({
                'name': _("Avance déduite - %s", self.name),
                'quantity': 1,
                'price_unit': -deduction,
                'tax_ids': [Command.clear()],
            }))

        facture = self.env['account.move'].create({
            'move_type': 'in_invoice',
            'partner_id': self.couturiere_id.id,
            'invoice_date': fields.Date.context_today(self),
            'invoice_origin': self.name,
            'ref': self.name,
            'invoice_line_ids': lignes,
        })
        self.write({'facture_id': facture.id, 'state': 'facture'})
        self.message_post(body=_("Facture fournisseur %s générée.", facture._get_html_link()))
        return self.action_view_facture()

    # ---- Boutons intelligents ----
    def action_nouveau_retour(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Nouveau retour"),
            'res_model': 'couture.retour',
            'view_mode': 'form',
            'target': 'current',
            'context': {'default_bon_id': self.id},
        }

    def action_view_retours(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('lalla_couture_facon.action_retour')
        action['domain'] = [('bon_id', '=', self.id)]
        action['context'] = {'default_bon_id': self.id}
        return action

    def action_view_pickings(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Réceptions en stock"),
            'res_model': 'stock.picking',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.retour_ids.picking_id.ids)],
        }

    def action_view_facture(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Facture fournisseur"),
            'res_model': 'account.move',
            'view_mode': 'form',
            'res_id': self.facture_id.id,
        }
