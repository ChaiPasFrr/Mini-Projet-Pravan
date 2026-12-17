"""H3 - Modele gravitaire du trafic aerien.

Par analogie avec la gravitation : le flux entre deux pays croit avec leur
"masse" economique et decroit avec la distance qui les separe.

    log(F_ij) = k + a*log(PIB_i) + b*log(PIB_j) - c*log(d_ij)

Le passage au logarithme transforme un modele multiplicatif en modele lineaire,
resoluble par moindres carres ordinaires.
"""
import json
import os

import numpy as np

from noyau import db

DOSSIER_RESULTATS = os.path.join("traitement", "resultats")
MIN_VOLS = 10            # en deca, le bruit domine
MIN_OBSERVATIONS = 10


def regression_gravitaire(observations):
    """Resout la regression log-log par moindres carres."""
    retenues = [
        o for o in observations
        if o.get("nb_flights") and o["nb_flights"] > 0
        and o.get("gdp_i") and o["gdp_i"] > 0
        and o.get("gdp_j") and o["gdp_j"] > 0
        and o.get("distance_km") and o["distance_km"] > 0
    ]

    if len(retenues) < MIN_OBSERVATIONS:
        return {"k": 0.0, "a": 0.0, "b": 0.0, "c": 0.0, "r2": 0.0,
                "nb_observations": len(retenues), "points": [],
                "message": "trop peu d'observations exploitables"}

    y = np.log(np.array([float(o["nb_flights"]) for o in retenues]))
    # Matrice de conception : [constante, log(PIB_i), log(PIB_j), -log(distance)]
    # Le signe negatif sur la distance fait que c > 0 signifie "la distance freine".
    X = np.column_stack([
        np.ones(len(retenues)),
        np.log([float(o["gdp_i"]) for o in retenues]),
        np.log([float(o["gdp_j"]) for o in retenues]),
        -np.log([float(o["distance_km"]) for o in retenues]),
    ])

    coefficients, *_ = np.linalg.lstsq(X, y, rcond=None)
    k, a, b, c = (float(v) for v in coefficients)

    predits = X @ coefficients
    residus = float(np.sum((y - predits) ** 2))
    total = float(np.sum((y - y.mean()) ** 2))
    r2 = 1 - residus / total if total > 0 else 0.0

    # Nuage observe/predit, echantillonne pour le navigateur
    pas = max(1, len(retenues) // 500)
    points = [
        {"observe": round(float(y[i]), 3), "predit": round(float(predits[i]), 3),
         "origine": retenues[i].get("origin_country"),
         "destination": retenues[i].get("dest_country")}
        for i in range(0, len(retenues), pas)
    ]

    return {"k": k, "a": a, "b": b, "c": c, "r2": float(r2),
            "nb_observations": len(retenues), "points": points}


def analyser():
    """Execute H3 sur les paires de pays reelles."""
    observations = db.query(
        "SELECT p.origin_country, p.dest_country, p.nb_flights, p.distance_km, "
        "       ci.gdp_usd AS gdp_i, cj.gdp_usd AS gdp_j "
        "FROM agg_country_pair p "
        "JOIN country ci ON ci.iso2 = p.origin_country "
        "JOIN country cj ON cj.iso2 = p.dest_country "
        "WHERE p.nb_flights >= %s AND p.origin_country <> p.dest_country",
        (MIN_VOLS,),
    )
    resultat = regression_gravitaire(observations)
    resultat["validee"] = bool(
        resultat["r2"] > 0.5 and resultat["c"] > 0
        and resultat["a"] > 0 and resultat["b"] > 0
    )
    resultat["seuils"] = {"r2_min": 0.5, "min_vols_par_paire": MIN_VOLS}
    resultat["formule"] = "log(F) = k + a*log(PIB_i) + b*log(PIB_j) - c*log(d)"

    os.makedirs(DOSSIER_RESULTATS, exist_ok=True)
    with open(os.path.join(DOSSIER_RESULTATS, "h3.json"), "w", encoding="utf-8") as f:
        json.dump(resultat, f)
    return resultat


if __name__ == "__main__":
    r = analyser()
    print(f"Observations      : {r['nb_observations']} paires de pays")
    print(f"k = {r['k']:.3f}")
    print(f"a (PIB origine)   = {r['a']:.3f}")
    print(f"b (PIB destination) = {r['b']:.3f}")
    print(f"c (frein distance)  = {r['c']:.3f}")
    print(f"R2                = {r['r2']:.3f}")
    print(f"H3 validee        : {r['validee']}")
