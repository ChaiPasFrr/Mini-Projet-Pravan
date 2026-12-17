"""H1 - Le trafic aerien est tres inegalement reparti entre les aeroports.

Trois mesures complementaires :
  - l'indice de Gini resume l'inegalite en un nombre
  - la courbe de Lorenz la donne a voir
  - la loi de Zipf teste si cette inegalite suit une loi de puissance
"""
import json
import os

import numpy as np

from noyau import db

DOSSIER_RESULTATS = os.path.join("traitement", "resultats")
SEUIL_GINI = 0.7


def indice_gini(valeurs):
    """Indice de Gini : 0 = parfaite egalite, 1 = concentration totale.

    Calcule par la formule de la moyenne des differences absolues, exprimee
    sous sa forme triee qui evite la double boucle.
    """
    v = np.sort(np.array([x for x in valeurs if x is not None], dtype=float))
    n = v.size
    if n == 0 or v.sum() == 0:
        return 0.0
    rangs = np.arange(1, n + 1)
    return float((2 * np.sum(rangs * v)) / (n * np.sum(v)) - (n + 1) / n)


def courbe_lorenz(valeurs, nb_points=100):
    """Points (part cumulee des aeroports, part cumulee des vols).

    La diagonale y = x representerait une repartition parfaitement egalitaire ;
    plus la courbe s'en ecarte, plus le trafic est concentre.
    """
    v = np.sort(np.array([x for x in valeurs if x is not None], dtype=float))
    if v.size == 0 or v.sum() == 0:
        return [{"x": 0.0, "y": 0.0}, {"x": 1.0, "y": 1.0}]

    cumul = np.concatenate([[0.0], np.cumsum(v) / v.sum()])
    abscisses = np.linspace(0.0, 1.0, cumul.size)

    # On echantillonne pour ne pas envoyer 10 000 points au navigateur
    pas = max(1, cumul.size // nb_points)
    indices = list(range(0, cumul.size, pas))
    if indices[-1] != cumul.size - 1:
        indices.append(cumul.size - 1)
    return [{"x": round(float(abscisses[i]), 4), "y": round(float(cumul[i]), 4)}
            for i in indices]


def pente_zipf(valeurs):
    """Regression log(frequence) ~ log(rang).

    Une loi de Zipf pure donne une pente de -1 : le deuxieme aeroport recoit
    la moitie du trafic du premier, le troisieme un tiers, et ainsi de suite.
    """
    v = np.sort(np.array([x for x in valeurs if x and x > 0], dtype=float))[::-1]
    if v.size < 3:
        return {"pente": 0.0, "ordonnee": 0.0, "r2": 0.0, "points": []}

    log_rang = np.log(np.arange(1, v.size + 1))
    log_freq = np.log(v)
    pente, ordonnee = np.polyfit(log_rang, log_freq, 1)

    predits = pente * log_rang + ordonnee
    residus = np.sum((log_freq - predits) ** 2)
    total = np.sum((log_freq - log_freq.mean()) ** 2)
    r2 = float(1 - residus / total) if total > 0 else 0.0

    pas = max(1, v.size // 200)
    points = [{"rang": int(i + 1), "nb": float(v[i])} for i in range(0, v.size, pas)]
    return {"pente": float(pente), "ordonnee": float(ordonnee), "r2": r2,
            "points": points}


def analyser():
    """Execute H1 sur les donnees reelles et serialise le resultat."""
    lignes = db.query(
        "SELECT a.airport_ident, ap.name, ap.iso_country, a.nb_total "
        "FROM agg_airport_traffic a JOIN airport ap ON ap.ident = a.airport_ident "
        "ORDER BY a.nb_total DESC"
    )
    valeurs = [l["nb_total"] for l in lignes]
    gini = indice_gini(valeurs)
    zipf = pente_zipf(valeurs)

    # Part du trafic captee par les 1 % et les 10 % d'aeroports les plus actifs
    total = sum(valeurs) or 1
    n = len(valeurs)
    part_1pct = sum(valeurs[:max(1, n // 100)]) / total
    part_10pct = sum(valeurs[:max(1, n // 10)]) / total

    resultat = {
        "nb_aeroports": n,
        "nb_vols": total,
        "gini": round(gini, 4),
        "part_top_1pct": round(part_1pct, 4),
        "part_top_10pct": round(part_10pct, 4),
        "lorenz": courbe_lorenz(valeurs),
        "zipf": zipf,
        "top20": [
            {"ident": l["airport_ident"], "nom": l["name"],
             "pays": l["iso_country"], "nb": l["nb_total"]}
            for l in lignes[:20]
        ],
        "validee": bool(gini > SEUIL_GINI and abs(zipf["pente"] + 1) < 0.5),
        "seuils": {"gini_min": SEUIL_GINI, "pente_zipf_attendue": -1.0},
    }

    os.makedirs(DOSSIER_RESULTATS, exist_ok=True)
    with open(os.path.join(DOSSIER_RESULTATS, "h1.json"), "w", encoding="utf-8") as f:
        json.dump(resultat, f)
    return resultat


if __name__ == "__main__":
    r = analyser()
    print(f"Gini             : {r['gini']}")
    print(f"Top 1%  du trafic: {r['part_top_1pct']:.1%}")
    print(f"Top 10% du trafic: {r['part_top_10pct']:.1%}")
    print(f"Pente de Zipf    : {r['zipf']['pente']:.3f} (R2 = {r['zipf']['r2']:.3f})")
    print(f"H1 validee       : {r['validee']}")
