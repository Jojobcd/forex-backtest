"""Expérience : remplacer ou compléter le chômage (publié avec 2 à 3 mois de retard) par la confiance des entreprises
(indice OCDE construit à partir des enquêtes de type PMI, publié environ un mois après).

Le modèle actuel n'est pas modifié : on recalcule les scores avec un facteur croissance différent, puis on applique
la même stratégie (3 fortes contre 3 faibles), les mêmes coûts et la même période que backtest.py.
Limite : l'OCDE lisse ces séries et réécrit le passé ; la version téléchargée n'existait pas telle quelle à l'époque.
Usage : python experience_confiance.py  ->  results/experience_confiance.json"""
import io, json, numpy as np, pandas as pd, requests
from pathlib import Path
import model, backtest as bt

D, OUT = model.D, Path(__file__).parent / "results"
BCI_CODES = dict(USD="USA", EUR="EA20", GBP="GBR", JPY="JPN", CHF="CHE", AUD="AUS", NZD="NZL", CAD="CAN", NOK="NOR", SEK="SWE")
N_PERM = 300


def telecharger():
    f = D / "oecd_bci.csv"
    if not f.exists():
        u = ("https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_CLI/"
             + "+".join(BCI_CODES.values()) + ".M.BCICP......?startPeriod=1990-01")
        r = requests.get(u, headers={"Accept": "application/vnd.sdmx.data+csv; charset=utf-8"}, timeout=300)
        df = pd.read_csv(io.StringIO(r.text))
        df[["REF_AREA", "TIME_PERIOD", "OBS_VALUE"]].to_csv(f, index=False)
    b = pd.read_csv(f)
    b["d"] = pd.PeriodIndex(b.TIME_PERIOD, freq="M").to_timestamp("M")
    w = b.pivot_table(index="d", columns="REF_AREA", values="OBS_VALUE")
    return w.rename(columns={v: k for k, v in BCI_CODES.items()})[model.CCY]


def confiance(bci, idx, lag):
    """Variation de la confiance sur 3 mois, connue `lag` mois après le mois mesuré, comparée entre pays."""
    s = bci.shift(lag, freq="ME").reindex(idx).ffill(limit=3)
    return model.xz(s.diff(3))


def run(scores, R):
    W = bt.strat_basket(scores.loc[bt.START:bt.END], 3)
    net, _ = bt.run_weights(W, R, bt.CCY_COST)
    s = bt.stats(net, active=pd.Series(True, net.index))
    s["2000-2012"] = bt.stats(net.loc[:"2012-12"]).get("sharpe")
    s["2013-2026"] = bt.stats(net.loc["2013-01":]).get("sharpe")
    return s, net


def p_hasard(scores, R, ref, rng):
    v = scores.loc[bt.START:bt.END, model.CCY].values
    Rv = R.loc[bt.START:bt.END, model.CCY].values
    cost = np.array([bt.CCY_COST[c] for c in model.CCY])
    sims = []
    for _ in range(N_PERM):
        p = rng.permuted(v, axis=1)
        rk = np.argsort(np.argsort(p, axis=1), axis=1)
        W = np.where(rk >= 7, 1 / 3, np.where(rk < 3, -1 / 3, 0.0))
        net = np.nansum(W * Rv, axis=1) - np.abs(np.diff(W, axis=0, prepend=0.0)) @ cost / 1e4
        sims.append(net.mean() / net.std(ddof=1) * np.sqrt(12))
    return float((np.array(sims) >= ref).mean())


def composite(F, growth):
    f = dict(F); f["croissance"] = growth
    comp = sum(model.WEIGHTS[k] * f[k] for k in model.WEIGHTS)
    return (2 * model.xz(comp)).clip(-5, 5)


def main():
    d = model.load()
    S, F = model.scores(d)
    R = bt.currency_returns(d).loc[bt.START:bt.END]
    bci = telecharger()
    idx = S.index
    variantes = {"Actuel : chômage seul (20 %)": S}
    for lag in (1, 2):
        c = confiance(bci, idx, lag)
        variantes[f"Confiance seule (20 %), décalage {lag} mois"] = composite(F, c)
        variantes[f"Moitié chômage, moitié confiance, décalage {lag} mois"] = composite(F, model.xz(0.5 * F["croissance"] + 0.5 * c))
        variantes[f"Facteur confiance tout seul, décalage {lag} mois"] = c
    variantes["Facteur chômage tout seul (repère)"] = F["croissance"]
    rng = np.random.default_rng(7)
    rows, rets = [], {}
    base = None
    for name, sc in variantes.items():
        s, net = run(sc, R)
        s["nom"] = name
        s["p_hasard"] = p_hasard(sc, R, s["sharpe"], rng)
        if base is None:
            base = net
        diff = (net - base).dropna()
        s["t_vs_actuel"] = None if diff.abs().sum() == 0 else float(diff.mean() / diff.std() * np.sqrt(len(diff)))
        rows.append(s); rets[name] = net
    couverture = {c: bci[c].dropna().index[0].strftime("%Y-%m") for c in model.CCY}
    out = dict(periode=[bt.START[:7], bt.END[:7]], resultats=rows, debut_donnees_confiance=couverture,
               derniere_confiance={c: bci[c].dropna().index[-1].strftime("%Y-%m") for c in model.CCY})
    with open(OUT / "experience_confiance.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1, default=float)
    return out


if __name__ == "__main__":
    o = main()
    T = pd.DataFrame(o["resultats"]).set_index("nom")
    pd.set_option("display.width", 250)
    print(T[["sharpe", "reussite", "rend_annuel", "dd_max", "2000-2012", "2013-2026", "p_hasard", "t_vs_actuel"]].round(3).to_string())
    print("Début des données de confiance :", o["debut_donnees_confiance"])
