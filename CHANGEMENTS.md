# Historique des changements de méthode

Chaque changement qui modifie les scores ou les règles est noté ici, avec sa raison et la façon de revenir en arrière.

## 2 décembre 2026 : poids v2

| Facteur | v1 (avant) | v2 (après) |
|---|---|---|
| Politique monétaire | 30 % | 25 % |
| Croissance et emploi | 20 % | 35 % |
| Inflation | 20 % | 15 % |
| Différentiel de taux | 15 % | 15 % |
| Risque et géopolitique | 15 % | 10 % |

**Pourquoi.**
- La croissance (baisse du chômage) est le seul facteur rentable seul avant et après 2013 (Sharpe 0,60 puis 0,63).
- Le monétaire et le risque ne rapportent rien seuls, et le risque perd depuis 2013 (-0,46).
- Sans aucun regard sur l'avenir, une méthode qui recalcule les poids chaque année sur le seul passé donne d'elle-même
  50 à 70 % à la croissance dès 2014 (`experience_poids.py`).

**Résultats (backtest 2000-2026, panier 3 fortes contre 3 faibles).**

| | v1 | v2 |
|---|---|---|
| Sharpe 2000-2026 | 0,36 | 0,59 |
| Sharpe 2013-2026 | 0,11 | 0,49 |
| Pire baisse | -14 % | -11 % |
| Paires rentables | 35 sur 45 | 38 sur 45 |

**Limites.** Les chiffres v2 sont flatteurs (poids choisis avec du recul). Le test honnête donne plutôt 0,29 contre 0,12
sur 2013-2026, et l'écart avec v1 n'est pas statistiquement net (t = 1,87). v2 dépend davantage des chiffres du chômage,
publiés avec retard et parfois révisés.

**Suivi.** L'ancien modèle (v1) reste calculé chaque semaine (`scores_ajustes.py`, ligne « Ancien modèle ») pour
comparer les deux en conditions réelles. Bilan prévu entre mars et juin 2027.

**Revenir en arrière.** Dans `model.py`, remplacer `WEIGHTS` par `WEIGHTS_V1`, puis relancer `backtest.py` et `report.py`.

Décision prise avec l'auteur du projet le 2 décembre 2026.
