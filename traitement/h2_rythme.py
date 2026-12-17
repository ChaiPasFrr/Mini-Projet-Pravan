"""H2 - Le rythme journalier du trafic obeit a l'heure LOCALE, pas a l'heure UTC.

Intuition : a l'echelle du globe, le pic du matin de Tokyo tombe en pleine nuit
UTC tandis que celui de New York tombe l'apres-midi. Agregees en UTC, ces pointes
se compensent et la courbe s'aplatit. Realignees sur l'heure locale de chaque
aeroport de depart, elles se superposent et le double pic journalier apparait.
"""
import json
import os

import numpy as np

from noyau import db

DOSSIER_RESULTATS = os.path.join("traitement", "resultats")


def coefficient_variation(effectifs):
    """Ecart-type rapporte a la moyenne : mesure le contraste d'une distribution,
    independamment du volume total (donc comparable entre UTC et heure locale)."""
    v = np.array(effectifs, dtype=float)
    moyenne = v.mean()
    if moyenne == 0:
        return 0.0
    return float(v.std() / moyenne)


def khi2_uniforme(effectifs):
    """Khi-deux d'ecart a une repartition uniforme sur 24 h.

    Plus il est eleve, plus la distribution s'ecarte du hasard.
    Valeur critique a 5 % pour 23 degres de liberte : 35,17.
    """
    v = np.array(effectifs, dtype=float)
    total = v.sum()
    if total == 0:
        return {"khi2": 0.0, "ddl": len(v) - 1, "critique_5pct": 35.17,
                "significatif": False}
    attendu = total / v.size
    khi2 = float(np.sum((v - attendu) ** 2 / attendu))
    return {"khi2": khi2, "ddl": int(v.size - 1), "critique_5pct": 35.17,
            "significatif": khi2 > 35.17}


def _effectifs(mode):
    lignes = db.query(
        "SELECT hour, nb_flights FROM agg_hourly WHERE mode = %s ORDER BY hour", (mode,)
    )
    par_heure = {l["hour"]: l["nb_flights"] for l in lignes}
    return [par_heure.get(h, 0) for h in range(24)]


def analyser():
    """Compare les deux referentiels horaires et tranche l'hypothese."""
    utc = _effectifs("utc")
    local = _effectifs("local")

    cv_utc = coefficient_variation(utc)
    cv_local = coefficient_variation(local)

    resultat = {
        "utc": {"effectifs": utc, "cv": round(cv_utc, 4), "khi2": khi2_uniforme(utc)},
        "local": {"effectifs": local, "cv": round(cv_local, 4),
                  "khi2": khi2_uniforme(local)},
        "gain_contraste": round(cv_local / cv_utc, 3) if cv_utc > 0 else None,
        "heure_pic_utc": int(np.argmax(utc)),
        "heure_pic_local": int(np.argmax(local)),
        "heure_creux_local": int(np.argmin(local)),
        "validee": bool(cv_local > cv_utc * 1.2),
    }

    os.makedirs(DOSSIER_RESULTATS, exist_ok=True)
    with open(os.path.join(DOSSIER_RESULTATS, "h2.json"), "w", encoding="utf-8") as f:
        json.dump(resultat, f)
    return resultat


if __name__ == "__main__":
    r = analyser()
    print(f"CV en UTC          : {r['utc']['cv']}")
    print(f"CV en heure locale : {r['local']['cv']}")
    print(f"Gain de contraste  : x{r['gain_contraste']}")
    print(f"Pic local a {r['heure_pic_local']} h, creux a {r['heure_creux_local']} h")
    print(f"H2 validee         : {r['validee']}")
