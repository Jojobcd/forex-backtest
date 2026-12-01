"""Expérience : faut-il changer les poids des facteurs (30/20/20/15/15) ?

Règle anti-triche : les poids sont choisis sur 2000-2012 seulement, puis jugés sur 2013-2026 qu'ils n'ont jamais vus.
Version réaliste : chaque année, les meilleurs poids sont recalculés sur tout le passé disponible et appliqués l'année
suivante. Même stratégie (3 fortes contre 3 faibles), mêmes coûts que backtest.py. Le modèle n'est pas modifié.
Usage : python experience_poids.py  ->  results/experience_poids.json"""
import itertools, json, numpy as np, pandas as pd
from pathlib import Path
import model, backtest as bt

OUT = Path(__file__).parent / "results"
K = list(model.WEIGHTS)                       # monetaire, croissance, inflation, differentiel, risque
SPLIT = "2012-12-31"


def grille(pas=0.1):
    n = round(1 / pas)
    return [np.array(c) / n for c in itertools.product(range(n + 1), repeat=len(K)) if sum(c) == n]


def rendements(Fa, Rv, cost, w):
    """Rendements nets mensuels du panier 3 fortes / 3 faibles pour des poids w (calcul numpy)."""
    comp = np.tensordot(w, Fa, axes=1)                     # mois x devise
    rk = np.argsort(np.argsort(comp, axis=1), axis=1)
    W = np.where(rk >= 7, 1 / 3, np.where(rk < 3, -1 / 3, 0.0))
    return np.nansum(W * Rv, axis=1) - np.abs(np.diff(W, axis=0, prepend=0.0)) @ cost / 1e4


def sharpe(r):
    return float(r.mean() / r.std(ddof=1) * np.sqrt(12)) if len(r) > 2 and r.std() > 0 else np.nan


def main():
    d = model.load()
    S, F = model.scores(d)
    idx = S.loc[bt.START:bt.END].index
    Fa = np.stack([model.xz(F[k]).loc[idx, model.CCY].fillna(0).values for k in K])     # facteur x mois x devise
    R = bt.currency_returns(d).loc[idx, model.CCY]
    Rv = R.values
    cost = np.array([bt.CCY_COST[c] for c in model.CCY])
    ins, oos = idx <= SPLIT, idx > SPLIT
    G = grille()
    perf = np.array([[sharpe(r[ins]), sharpe(r[oos]), sharpe(r)] for r in (rendements(Fa, Rv, cost, w) for w in G)])

    def ligne(nom, w, choisi_sur="fixé à l'avance"):
        r = rendements(Fa, Rv, cost, np.asarray(w, float))
        eq = np.cumsum(r[oos]); dd = float((np.exp(eq) / np.exp(np.maximum.accumulate(eq)) - 1).min())
        return dict(nom=nom, poids={k: round(float(x), 2) for k, x in zip(K, w)}, choisi_sur=choisi_sur,
                    sharpe_2000_2012=sharpe(r[ins]), sharpe_2013_2026=sharpe(r[oos]), sharpe_total=sharpe(r),
                    reussite_2013_2026=float((r[oos] > 0).mean()), pire_baisse_2013_2026=dd), r

    rows, rets = [], {}
    actuel = [model.WEIGHTS[k] for k in K]
    for nom, w in [("Actuel (30/20/20/15/15)", actuel),
                   ("Poids égaux (20 % chacun)", [0.2] * 5),
                   ("Croissance renforcée (20/40/15/15/10)", [0.2, 0.4, 0.15, 0.15, 0.1]),
                   ("Chômage seul (croissance 100 %)", [0, 1, 0, 0, 0])]:
        s, r = ligne(nom, w); rows.append(s); rets[nom] = r
    best = int(np.nanargmax(perf[:, 0]))
    s, r = ligne("Meilleurs poids de 2000-2012", G[best], "2000-2012 (1 001 combinaisons)"); rows.append(s); rets[s["nom"]] = r

    # Version réaliste : réoptimisation chaque année sur tout le passé disponible
    years = sorted({t.year for t in idx[oos]})
    rw = np.full(len(idx), np.nan); hist = []
    allr = np.array([rendements(Fa, Rv, cost, w) for w in G])          # combinaison x mois
    for y in years:
        past = idx < pd.Timestamp(f"{y}-01-01")
        sh = allr[:, past].mean(axis=1) / allr[:, past].std(axis=1, ddof=1)
        b = int(np.nanargmax(sh)); hist.append(dict(annee=y, poids={k: round(float(x), 2) for k, x in zip(K, G[b])}))
        cur = np.array([t.year == y for t in idx])
        rw[cur] = allr[b, cur]
    r_oos = rw[oos]
    eq = np.cumsum(r_oos); dd = float((np.exp(eq) / np.exp(np.maximum.accumulate(eq)) - 1).min())
    rows.append(dict(nom="Réoptimisé chaque année (réaliste)", poids=None, choisi_sur="tout le passé, chaque année",
                     sharpe_2000_2012=None, sharpe_2013_2026=sharpe(r_oos), sharpe_total=None,
                     reussite_2013_2026=float((r_oos > 0).mean()), pire_baisse_2013_2026=dd))
    rets["Réoptimisé chaque année (réaliste)"] = rw

    # Écart avec l'actuel sur 2013-2026 (en écarts-types) et risque de surajustement
    base = rets["Actuel (30/20/20/15/15)"][oos]
    for s in rows:
        diff = rets[s["nom"]][oos] - base
        s["t_vs_actuel_2013_2026"] = None if np.allclose(diff, 0) else float(diff.mean() / diff.std(ddof=1) * np.sqrt(len(diff)))
    top = np.argsort(-np.nan_to_num(perf[:, 0], nan=-9))[:20]
    out = dict(periode=[bt.START[:7], bt.END[:7]], coupure=SPLIT[:7], resultats=rows, poids_par_annee=hist,
               top20_2000_2012=dict(sharpe_2000_2012_moyen=float(perf[top, 0].mean()),
                                    sharpe_2013_2026_moyen=float(perf[top, 1].mean()),
                                    sharpe_2013_2026_min=float(perf[top, 1].min()),
                                    sharpe_2013_2026_max=float(perf[top, 1].max())),
               correlation_classement=float(pd.Series(perf[:, 0]).corr(pd.Series(perf[:, 1]), method="spearman")))
    with open(OUT / "experience_poids.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1, default=float)
    return out


if __name__ == "__main__":
    o = main()
    pd.set_option("display.width", 250)
    T = pd.DataFrame(o["resultats"]).set_index("nom")
    print(T[["sharpe_2000_2012", "sharpe_2013_2026", "sharpe_total", "reussite_2013_2026", "pire_baisse_2013_2026",
             "t_vs_actuel_2013_2026"]].round(3).to_string())
    for s in o["resultats"]:
        if s["poids"]:
            print(s["nom"], s["poids"])
    print("Poids réoptimisés par année :", [(h["annee"], list(h["poids"].values())) for h in o["poids_par_annee"]])
    print("20 meilleurs de 2000-2012 :", {k: round(v, 3) for k, v in o["top20_2000_2012"].items()})
    print("Corrélation des classements 2000-2012 / 2013-2026 :", round(o["correlation_classement"], 3))
