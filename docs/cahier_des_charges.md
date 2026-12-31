# KɔlɔsiPay : cahier des charges scientifique et technique

**Intelligent Digital Payment Monitoring & Fraud Detection Platform**
Détecter. Analyser. Expliquer. Sécuriser.

Version 0.3, 31 décembre 2026

## 1. Problème

Comment surveiller et sécuriser les paiements numériques, dans le contexte du Burkina Faso et de l'UEMOA ?

En 2024, l'UEMOA comptait 248 millions de comptes de monnaie électronique. Ils ont généré 11 milliards d'opérations, pour 160 415 milliards de FCFA. Le Burkina Faso représentait 12,6 % de cette valeur [1]. Depuis le 30 septembre 2025, PI-SPI relie les établissements de l'Union par des paiements instantanés [2]. Un paiement instantané laisse très peu de temps pour bloquer une fraude : il faut donc détecter vite et prioriser les alertes.

KɔlɔsiPay est un prototype de recherche qui assiste un analyste. Il ne bloque aucune transaction et ne qualifie personne de fraudeur.

## 2. Questions de recherche

| | Question | Réponse attendue |
|---|---|---|
| Q1 | Que valent les modèles de détection sur PaySim une fois les fuites d'information retirées ? | Écart de performance avec et sans fuite |
| Q2 | Les variables de graphe améliorent-elles la détection de réseaux suspects par rapport aux variables transactionnelles seules ? | Gain mesuré, avec intervalle de confiance |
| Q3 | Le même protocole reste-t-il efficace sur un autre environnement de paiement ? | Classement des méthodes sur BankSim, comparé à PaySim |
| Q4 | Les explications des alertes sont-elles fidèles au modèle et stables ? | Tests de fidélité et de stabilité |

## 3. Données

Aucune source publique identifiée ne représente les transactions réelles de PI-SPI ou de l'UMOA. Toutes les données sont synthétiques. Les résultats comparent des méthodes ; ils n'estiment pas la fraude dans l'UEMOA.

| Expérience | Jeu de données | Usage | Statut |
|---|---|---|---|
| A | PaySim | Fraude mobile money | Présent, audité |
| B | IBM AML-Data, version HI-Small | Réseaux suspects, circuits | Présent, audité, expérience terminée |
| C | BankSim (594 643 paiements, 7 200 fraudes [3]) | Réplication du protocole | Présent, audité, expérience terminée |

**Pourquoi AML-Data plutôt qu'AMLSim.** AMLSim est un générateur qui demande Java 8, Python 3.7 et NetworkX 1.11 [4]. Le dépôt AML-Data ne contient lui-même qu'un README ; il renvoie vers Kaggle, où se trouvent les transactions étiquetées, sous licence CDLA-Sharing-1.0 [5]. AMLSim reste une option pour créer des scénarios sur mesure.

**Licences.** PaySim est sous CC BY-SA 4.0 et BankSim sous CC BY-NC-SA 4.0, qui interdit l'usage commercial. Aucun jeu de données n'est versé dans le dépôt Git.

### 3.1 Audit de PaySim

Le fichier contient 6 362 620 transactions sur 743 heures simulées, dont 8 213 fraudes (0,129 %). Il n'a ni doublon ni valeur manquante dans les champs contrôlés. Les fraudes n'apparaissent que dans TRANSFER et CASH_OUT.

L'audit révèle quatre limites qui déterminent le protocole.

1. **Les soldes trahissent l'étiquette.** La règle « montant égal au solde d'origine, et montant non nul », appliquée à TRANSFER et CASH_OUT, trouve 8 018 fraudes sur 8 213 sans aucun faux positif. Un score élevé obtenu avec les soldes ne prouve donc rien.
2. **L'heure est un artefact.** Le nombre de fraudes reste presque constant à chaque heure (274 à 375), alors que l'activité normale chute la nuit. Un modèle peut exploiter ce défaut du simulateur.
3. **Le graphe est presque vide.** 99,85 % des comptes émetteurs n'apparaissent qu'une fois comme émetteur. Aucun compte recevant un transfert frauduleux n'émet ensuite une autre fraude. PaySim ne permet donc pas d'étudier les réseaux de comptes.
4. **La fin du fichier est anormale.** Après l'heure 720, les 272 transactions restantes sont toutes frauduleuses. Elles sont exclues.

### 3.2 Audit d'IBM AML HI-Small

Le fichier contient 5 078 345 transactions entre 515 088 comptes, dont 5 177 de blanchiment (0,102 %). Un second fichier décrit 370 réseaux répartis en huit motifs, dont 54 circuits. Trois précautions en découlent.

1. **Fin anormale.** Après le 10 septembre, 59 % des 1 108 transactions restantes sont du blanchiment. L'expérience B s'arrête au 10 septembre.
2. **Raccourci par le mode de paiement.** 87 % du blanchiment passe par ACH. Les résultats sont donnés avec et sans cette variable.
3. **Boucles sur soi.** 591 212 transactions ont le même compte au départ et à l'arrivée. Elles sont exclues du graphe, mais conservées comme transactions.

### 3.3 Niveau de référence sans fuite sur PaySim

Gradient boosting sur TRANSFER et CASH_OUT, entraîné sur les heures 1 à 354 et testé sur les heures 355 à 720 (552 232 transactions, 3 986 fraudes, soit 0,72 %). Moyenne de trois graines.

| Variables | PR-AUC | ROC-AUC | Précision sur les 1 000 premières alertes |
|---|---|---|---|
| Type, montant, heure et soldes (avec fuite) | 0,918 | 0,9996 | 93,2 % |
| Type, montant, heure | 0,410 | 0,889 | 86,4 % |
| Type, montant | 0,242 | 0,816 | 78,6 % |
| Type, montant, historique du destinataire | **0,373** | **0,919** | 75,4 % |

La dernière ligne est la référence à battre. L'historique du destinataire améliore nettement la PR-AUC, mais pas la précision en tête de liste, qui baisse légèrement. Un ROC-AUC de 0,92 coexiste avec une PR-AUC de 0,37 : le ROC-AUC seul serait trompeur.

L'entraînement garde toutes les fraudes et 300 000 transactions normales tirées au hasard ; le test est complet. Les hyperparamètres ne sont pas optimisés.

### 3.4 Audit de BankSim et résultats de l'expérience C

BankSim contient 594 643 paiements de 4 112 clients chez 50 commerçants, sur 180 jours, dont 7 200 fraudes (1,21 %). Le simulateur injecte exactement 40 fraudes par jour. 20 commerçants n'en ont aucune, et le transport, 85 % des paiements, n'en contient pas. La catégorie et le commerçant sont donc exclus de la référence.

Cinq méthodes sont comparées avec les mêmes réglages sur les deux jeux. PR-AUC et intervalle à 95 % :

| Méthode | PaySim | BankSim |
|---|---|---|
| Gradient boosting | 0,373 [0,338 ; 0,411] | 0,786 [0,774 ; 0,799] |
| Random Forest | 0,368 [0,333 ; 0,405] | 0,799 [0,787 ; 0,812] |
| Régression logistique | 0,134 [0,106 ; 0,173] | 0,765 [0,752 ; 0,779] |
| Tri par montant | 0,078 [0,055 ; 0,113] | 0,705 [0,690 ; 0,721] |
| Isolation Forest | 0,011 [0,009 ; 0,013] | 0,417 [0,402 ; 0,433] |

**Réponse à Q3.** La hiérarchie des familles de méthodes se conserve ; le niveau de performance, non. Aucun modèle ne dépasse encore la référence PaySim de 0,373. Détails dans `notebooks/02_experience_C_banksim.ipynb`.

### 3.5 Résultats de l'expérience B

L'étude porte sur 4 486 418 transactions entre comptes différents, du 1er au 10 septembre : entraînement sur les jours 1 à 5, test sur les jours 6 à 10. Le mode de paiement et la devise sont exclus de la comparaison principale. PR-AUC du gradient boosting et intervalle à 95 % :

| Variables | PR-AUC |
|---|---|
| Transaction et historique | 0,082 [0,068 ; 0,097] |
| + première relation | 0,267 [0,244 ; 0,290] |
| + voisinage | 0,311 [0,287 ; 0,337] |
| + voisinage et motifs | 0,323 [0,297 ; 0,351] |
| + graphe complet | 0,362 [0,334 ; 0,387] |

**Réponse à Q2.** Le graphe améliore nettement la détection (+0,279). Les deux tiers de ce gain viennent de la première relation entre deux comptes ; le reste du graphe ajoute 0,094 [0,078 ; 0,110]. Le blanchiment sans motif décrit reste presque invisible : 9 % retrouvés avec 5 000 alertes. Détails dans `notebooks/03_experience_B_graphes.ipynb`.

## 4. Protocole expérimental

**Règles communes**

- Découpage chronologique en entraînement, validation et test. Tant qu'aucun hyperparamètre n'est réglé, comme dans l'expérience C, la validation est omise.
- Chaque variable est calculée uniquement à partir du passé strict de la transaction.
- Toute variable suspecte de fuite est documentée. Les résultats sont donnés avec et sans elle.
- Au moins cinq graines, avec intervalles de confiance par bootstrap.

**Méthodes comparées**

| Famille | Méthodes |
|---|---|
| Référence | Règles métier, régression logistique |
| Non supervisée | Isolation Forest, autre détecteur d'anomalies |
| Supervisée | Random Forest, gradient boosting |
| Graphe (expérience B) | Première relation, degrés, PageRank, communautés, cycles temporels, puis gradient boosting ou Random Forest |
| Option | GNN, sur GPU externe |

**Métriques.** Principale : PR-AUC. Opérationnelles : précision et rappel pour un budget d'alertes fixé, montant frauduleux intercepté, latence. Le ROC-AUC est donné à titre indicatif.

**Scénarios de fraude (test de robustesse).** Quatre scénarios sont injectés : compte pris en main, fractionnement de montants, collecte vers un compte mule, circuit fermé. Un scénario est exclu de l'entraînement pour mesurer la détection d'une fraude inédite. Ces scénarios sont construits par le projet et leurs résultats sont présentés séparément.

**Explicabilité.** Chaque alerte indique son score, ses principales variables (SHAP), les règles déclenchées et, pour l'expérience B, le sous-graphe concerné. La fidélité est testée en neutralisant les variables citées ; la stabilité, en comparant les explications de transactions proches.

## 5. Critères de réussite

| Objectif | Critère |
|---|---|
| Fraude mobile money | PR-AUC supérieure à 0,373 sur le protocole de la section 3.3, intervalles de confiance disjoints |
| Réseaux | Gain des variables de graphe mesuré et publié, même s'il est nul |
| Généralisation | Protocole complet rejoué sur BankSim sans adaptation propre au test |
| Explicabilité | Neutraliser les variables citées fait davantage baisser le score que neutraliser des variables au hasard |
| Latence | Score et explication en moins de 500 ms au 95e centile, sur un PC portable |
| Reproductibilité | Une commande par expérience, résultats identiques à graine fixée |

## 6. Architecture

```text
Données brutes -> Contrôle qualité -> Parquet / DuckDB
                                        |
                  Variables transactionnelles + variables de graphe
                                        |
                  Règles | Anomalies | Modèle supervisé
                                        |
                       Score, explication, priorité
                                        |
                       API FastAPI -> Interface analyste
```

| Besoin | Choix |
|---|---|
| Données | DuckDB, Parquet |
| Modèles | scikit-learn, LightGBM |
| Graphes | Moteur causal en Numba, igraph |
| Explications | SHAP |
| Service | FastAPI |
| Interface | Streamlit |
| Qualité | pytest, Git |

L'interface comporte trois écrans : file d'alertes triée, fiche d'alerte avec explication, vue du réseau. Un flux simulé rejoue les transactions dans l'ordre chronologique.

Le nom affiché est toujours KɔlɔsiPay. Le paquet Python et le dépôt s'appellent `kolosipay`, car certains outils gèrent mal le caractère ɔ.

## 7. Périmètre

**Inclus :** les expériences A, B et C, les scénarios injectés, l'API, l'interface analyste et le rapport.

**Exclus :** connexion à PI-SPI ou à un opérateur, données personnelles réelles, blocage automatique, déploiement en production.

## 8. Étapes

| Étape | Livrable | Condition de passage |
|---|---|---|
| 0. Cadrage | Ce document, audit PaySim | Validation du périmètre |
| 1. Socle | Paquet, tests anti-fuite, protocole commun | Référence de la section 3.3 reproduite |
| 2. Expérience A | Comparaison des méthodes sur PaySim | Tableau de résultats avec intervalles |
| 3. Expérience B | Moteur de graphe sur AML-Data | Q2 tranchée |
| 4. Expérience C et scénarios | Réplication et robustesse | Q3 tranchée |
| 5. Plateforme | API, explications, interface | Latence et fidélité vérifiées |
| 6. Diffusion | Rapport, fiche des modèles, démonstration | Tout résultat est reproductible |

## 9. Risques

| Risque | Réponse |
|---|---|
| Résultats sans valeur pour l'UEMOA | Limite énoncée dès l'introduction, aucune extrapolation |
| Fuite d'information non repérée | Audit de chaque jeu, tests automatiques, règles simples comme témoin |
| Graphe trop lourd pour la machine (16 Go, sans GPU) | HI-Small uniquement, fenêtres temporelles, GNN optionnel |
| Fausses accusations | Décision humaine obligatoire, taux de faux positifs affiché |

## Sources

1. BCEAO, [Rapport annuel sur les services financiers numériques dans l'UEMOA, 2024](https://www.bceao.int/fr/publications/rapport-annuel-sur-les-services-financiers-numeriques-dans-luemoa-2024), p. 9, 17 et 27.
2. BCEAO, [Lancement officiel de PI-SPI](https://www.bceao.int/fr/content/lancement-officiel-de-la-plateforme-interoperable-du-systeme-de-paiement-instantane-pi-spi).
3. Lopez-Rojas et Axelsson, [BankSim, EMSS 2014](https://msc-les.org/proceedings/emss/emss2014/emss2014_144.html). [Données sur Kaggle](https://www.kaggle.com/datasets/ealaxi/banksim1).
4. IBM, [AMLSim](https://github.com/IBM-Labs/AMLSim).
5. IBM, [AML-Data](https://github.com/IBM-Labs/AML-Data) ; [données sur Kaggle](https://www.kaggle.com/datasets/ealtman2019/ibm-transactions-for-anti-money-laundering-aml) ; Altman et al., [article NeurIPS 2023](https://arxiv.org/abs/2306.16424).
6. Lopez-Rojas, Elmir et Axelsson, « PaySim: A financial mobile money simulator for fraud detection », EMSS 2016 ; [dépôt PaySim](https://github.com/EdgarLopezPhD/PaySim).

## Annexe : reproduire les chiffres

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
$csv = "PS_20174392719_1491204439457_log.csv"
.venv\Scripts\python scripts\audit_paysim.py $csv
.venv\Scripts\python scripts\prepare_paysim.py $csv data\interim\paysim.parquet
.venv\Scripts\python scripts\baseline_leakage.py D_no_balances_no_hour_desthist data\interim\paysim.parquet
.venv\Scripts\python scripts\audit_ibm_aml.py data\raw\ibm_aml\HI-Small_Trans.csv
```

Le notebook `notebooks/01_exploration_interpretations.ipynb` présente les graphiques et leur interprétation.
