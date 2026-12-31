# KɔlɔsiPay

**Intelligent Digital Payment Monitoring & Fraud Detection**
Détecter. Analyser. Expliquer. Sécuriser.

KɔlɔsiPay est un prototype de recherche sur la surveillance des paiements numériques, pensé pour le contexte du Burkina Faso et de l'UEMOA. Il étudie comment repérer les transactions anormales et les réseaux suspects, puis comment expliquer les alertes à un analyste.

> **Toutes les données sont synthétiques.** Les résultats comparent des méthodes. Ils ne mesurent pas la fraude réelle dans l'UEMOA, et le projet n'est lié ni à la BCEAO ni à PI-SPI.

## Avancement

| Volet | Données | État |
|---|---|---|
| A. Fraude mobile money | PaySim | Audit et première comparaison terminés |
| B. Réseaux de blanchiment | IBM AML HI-Small | Terminé |
| C. Réplication sur un autre environnement | BankSim | Terminé |
| Alertes explicables, API, interface analyste | | À venir |

## Premiers résultats

**1. Les scores parfaits sur PaySim viennent d'une fuite.** La règle « montant = solde d'origine » trouve 97,6 % des fraudes sans aucun faux positif. Sans les soldes ni l'heure, la PR-AUC d'un gradient boosting passe de 0,918 à 0,242. L'historique du destinataire la remonte à 0,373.

**2. Le classement des méthodes se conserve d'un jeu à l'autre, pas leur niveau.** PR-AUC sans variable de fuite, à réglages identiques :

| Méthode | PaySim | BankSim |
|---|---|---|
| Gradient boosting | **0,373** | 0,786 |
| Random Forest | 0,368 | **0,799** |
| Régression logistique | 0,134 | 0,765 |
| Tri par montant décroissant | 0,078 | 0,705 |
| Isolation Forest | 0,011 | 0,417 |
| *Tirage au hasard* | *0,007* | *0,011* |

Sur PaySim, l'écart entre les deux premières méthodes n'est pas significatif. Isolation Forest, souvent présenté comme une solution standard, est battu par un simple tri par montant. Les niveaux ne se comparent pas d'un jeu à l'autre, car les taux de fraude diffèrent.

**3. Les graphes améliorent nettement la détection du blanchiment, mais surtout grâce à un signal simple.** Sur IBM AML, avec un gradient boosting :

| Variables | PR-AUC | Alertes justifiées parmi les 1 000 premières |
|---|---|---|
| Transaction et historique | 0,082 | 23 % |
| + première relation entre les deux comptes | 0,267 | 59 % |
| + graphe complet | **0,362** | **67 %** |

La première relation explique les deux tiers du gain. Le reste du graphe apporte encore +0,094 (intervalle à 95 % : 0,078 à 0,110). Angle mort : le modèle retrouve de 64 à 81 % des réseaux décrits avec 5 000 alertes, mais seulement 9 % du blanchiment isolé.

**4. Chaque jeu de données a ses pièges.** Débit de fraude constant, fin de fichier anormale, catégories qui trahissent l'étiquette : l'audit précède toujours la modélisation.

La PR-AUC résume la précision et le rappel. Elle convient mieux que le ROC-AUC quand la fraude est rare.

## Méthode

- Découpage chronologique : entraînement sur le passé, test sur le futur.
- Variables calculées uniquement à partir de périodes strictement antérieures.
- Variables suspectes de fuite exclues de la référence, avec leur effet mesuré à part.
- Mêmes hyperparamètres d'un jeu à l'autre, cinq graines, intervalles par bootstrap.

Le protocole complet figure dans le [cahier des charges](docs/cahier_des_charges.md).

## Notebooks

| Notebook | Contenu |
|---|---|
| [01_exploration_interpretations](notebooks/01_exploration_interpretations.ipynb) | Audit de PaySim et d'IBM AML, effet des fuites, réseaux de blanchiment |
| [02_experience_C_banksim](notebooks/02_experience_C_banksim.ipynb) | Audit de BankSim, comparaison de cinq méthodes sur PaySim et BankSim |
| [03_experience_B_graphes](notebooks/03_experience_B_graphes.ipynb) | Moteur de graphe, apport des relations et des motifs, réseaux détectés ou manqués |

## Installation

Python 3.11 et environ 16 Go de mémoire. Commandes pour PowerShell :

```powershell
git clone https://github.com/Damasoumana1/kolosipay.git
cd kolosipay
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

### Données

Elles ne sont pas incluses dans le dépôt. Téléchargez-les, puis placez-les ainsi :

| Jeu | Emplacement | Licence |
|---|---|---|
| [PaySim](https://www.kaggle.com/datasets/ealaxi/paysim1) | `PS_20174392719_1491204439457_log.csv`, à la racine | CC BY-SA 4.0 |
| [IBM AML](https://www.kaggle.com/datasets/ealtman2019/ibm-transactions-for-anti-money-laundering-aml) | `data/raw/ibm_aml/HI-Small_Trans.csv` et `HI-Small_Patterns.txt` | CDLA-Sharing-1.0 |
| [BankSim](https://www.kaggle.com/datasets/ealaxi/banksim1) | `data/raw/banksim/bs140513_032310.csv` | CC BY-NC-SA 4.0, usage non commercial |

### Reproduire l'expérience C

Comptez environ 15 minutes sur un PC portable à 4 processeurs logiques.

```powershell
mkdir data\interim -Force
$py = ".venv\Scripts\python"
& $py scripts\prepare_paysim.py PS_20174392719_1491204439457_log.csv data\interim\paysim.parquet
& $py scripts\prepare_banksim.py data\raw\banksim\bs140513_032310.csv data\interim\banksim.parquet
& $py scripts\comparer_methodes.py paysim data\interim\paysim.parquet results
& $py scripts\comparer_methodes.py banksim data\interim\banksim.parquet results
```

### Reproduire l'expérience B

Comptez 30 à 45 minutes. Chaque modèle terminé est sauvegardé : une interruption ne fait pas repartir de zéro.

```powershell
& $py scripts\test_moteur_graphe.py
& $py scripts\prepare_ibm.py data\raw\ibm_aml\HI-Small_Trans.csv data\interim\ibm.parquet
& $py scripts\experience_b.py data\interim\ibm.parquet data\raw\ibm_aml\HI-Small_Patterns.txt results
```

## Usage responsable

KɔlɔsiPay assiste un analyste. Une alerte n'est pas une preuve : la décision reste humaine, et le prototype ne bloque aucune transaction.

## Références

- E. A. Lopez-Rojas, A. Elmir, S. Axelsson, « PaySim: A financial mobile money simulator for fraud detection », EMSS 2016.
- E. A. Lopez-Rojas, S. Axelsson, « [BankSim](https://msc-les.org/proceedings/emss/emss2014/emss2014_144.html) », EMSS 2014.
- E. Altman et al., « [Realistic Synthetic Financial Transactions for Anti-Money Laundering Models](https://arxiv.org/abs/2306.16424) », NeurIPS 2023.

## Auteur

Soumana Dama
