from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    is_modele_couture = fields.Boolean(string="Modèle de couture")
    tarif_facon = fields.Float(
        string="Tarif de façon (par pièce)",
        digits='Product Price',
        help="Montant payé à la couturière pour chaque pièce conforme.",
    )
