# Lalla Couture – Module Odoo de façonnage à domicile

Module Odoo 19 Community (`lalla_couture_facon`) qui gère les pièces confiées aux couturières à domicile : bons de façon, retours partiels, contrôle qualité, réception en stock, facture fournisseur (avance déduite) et analyse de la performance.

Projet du module *ERP et processus métiers* – ENSA Khouribga.

## Fonctionnalités

- **Bon de façon** : couturière, modèles, quantités confiées, date de retour prévue, avance.
- **Workflow** : Brouillon → Confirmé → En cours → Terminé → Facturé (ou Annulé).
- **Retours et contrôle qualité** : retours partiels, pièces conformes / défectueuses, motif du défaut.
- **Stock** : les pièces conformes entrent automatiquement en stock (réception validée).
- **Comptabilité** : génération de la facture fournisseur de la couturière, avance déduite.
- **Suivi** : bons en retard, taux de défaut, montant net à payer.
- **Restitution** : rapport PDF du bon de façon, analyses pivot et graphique.
- **Sécurité** : groupes Responsable qualité, Responsable atelier, Administrateur et Comptable.

## Règles de gestion implémentées

| Règle | Implémentation |
|---|---|
| RG4 – Quantité retournée ≤ quantité confiée | Contrainte `_check_quantite` (`couture.retour`) |
| RG5 – Retournées = conformes + défectueuses | Champ calculé `qty_retournee` |
| RG6 – Montant net = conformes × tarif − avance | Champ calculé `montant_net` |
| RG7 – Avance ≤ montant prévu | Contrainte `_check_avance` (`couture.bon.facon`) |
| RG8 – Bon en retard | Champ calculé `en_retard` (avec recherche) |
| RG9 – Taux de défaut | Champ calculé `taux_defaut` |

## Structure du dépôt

```
.
├── compose.yaml                  # Odoo 19 + PostgreSQL 16 (Docker)
├── README.md
└── addons/
    └── lalla_couture_facon/
        ├── __manifest__.py
        ├── models/               # bon_facon, bon_facon_line, retour, extensions partner/product
        ├── views/                # formulaire, liste, kanban, calendrier, recherche, pivot, graphique, menus
        ├── security/             # groupes + ir.model.access.csv
        ├── data/                 # séquences BF/ et RET/
        ├── report/               # rapport PDF QWeb
        ├── demo/                 # données de démonstration
        └── static/description/   # icône
```

## Installation

### Prérequis

- Docker Desktop (Windows, macOS ou Linux)
- Git

### 1. Récupérer le projet

```bash
git clone https://github.com/<utilisateur>/lalla-couture-odoo.git
cd lalla-couture-odoo
```

### 2. Lancer Odoo

```bash
docker compose up -d
```

Odoo est accessible sur http://localhost:8069

### 3. Créer la base de données

Sur http://localhost:8069/web/database/manager :

- **Database Name** : `lalla_couture`
- **Demo data** : cocher pour charger les données de démonstration du module

### 4. Installer le module

1. Activer le mode développeur : *Paramètres → Activer le mode développeur*
2. *Applications → Mettre à jour la liste des applications*
3. Rechercher `lalla` (retirer le filtre « Applications »)
4. Cliquer sur **Activer**

Les modules nécessaires (Contacts, Inventaire, Facturation) sont installés automatiquement.

### Mettre à jour le module après une modification du code

```bash
docker compose restart web
```

Puis *Applications → Lalla Couture → Mettre à niveau*.

## Utilisation

1. *Façonnage → Configuration* : créer les couturières et les modèles (avec leur tarif de façon).
2. *Façonnage → Opérations → Bons de façon* : créer un bon, ajouter les modèles, puis **Confirmer**.
3. **Imprimer → Bon de façon (PDF)** et remettre les pièces à la couturière.
4. **Enregistrer un retour** : saisir les pièces conformes et défectueuses, puis **Valider le contrôle**.
5. Quand toutes les pièces sont retournées, le bon passe à **Terminé** : **Générer la facture**.
6. *Façonnage → Analyse* : production, qualité et performance des couturières.

## Données de démonstration

- 3 couturières, 3 modèles (caftan, takchita, djellaba)
- 4 bons de façon dans différents états : terminé, en cours et en retard, confirmé, brouillon

## Limites et perspectives

- Les pièces défectueuses ne sont pas suivies en retouche (elles ne sont pas payées).
- Si l'avance dépasse le montant des pièces conformes, seule la partie couverte est déduite sur la facture.
- Perspectives : suivi des retouches, emplacement de stock « Chez les couturières », portail pour les couturières.
