{
    'name': 'Lalla Couture - Façonnage à domicile',
    'version': '19.0.1.0.0',
    'category': 'Supply Chain',
    'summary': "Bons de façon, retours partiels, contrôle qualité et paiement des couturières à domicile",
    'description': """
Gestion du façonnage à domicile - Lalla Couture
===============================================
* Bons de façon confiés aux couturières (workflow à états)
* Retours partiels et contrôle qualité (pièces conformes / défectueuses)
* Réception automatique des pièces conformes en stock
* Facture fournisseur de la couturière (avance déduite)
* Rapport PDF du bon de façon et tableau d'analyse
    """,
    'author': 'Lalla Couture',
    'license': 'LGPL-3',
    'depends': ['base', 'mail', 'contacts', 'product', 'stock', 'account'],
    'data': [
        'security/facon_security.xml',
        'security/ir.model.access.csv',
        'data/sequence_data.xml',
        'views/product_views.xml',
        'views/partner_views.xml',
        'views/bon_facon_views.xml',
        'views/retour_views.xml',
        'views/analyse_views.xml',
        'views/menus.xml',
        'report/bon_facon_report.xml',
    ],
    'demo': [
        'demo/facon_demo.xml',
    ],
    'installable': True,
    'application': True,
}
