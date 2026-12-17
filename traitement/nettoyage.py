"""Qualite des donnees : marquage des vols inexploitables et calcul des distances.

Les vols rejetes sont conserves avec leur motif plutot que supprimes : le taux
de rejet devient une statistique publiable, et le jeu brut reste auditable.
"""
from noyau import db

DUREE_MIN_S = 300        # 5 min
DUREE_MAX_S = 72000      # 20 h


def motif_rejet(vol, aeroports):
    """Renvoie le motif de rejet, ou None si le vol est exploitable."""
    if not vol.get("dep_airport"):
        return "sans_depart"
    if not vol.get("arr_airport"):
        return "sans_arrivee"
    if vol["dep_airport"] == vol["arr_airport"]:
        return "boucle"
    if vol["dep_airport"] not in aeroports or vol["arr_airport"] not in aeroports:
        return "aeroport_inconnu"

    duree = vol.get("duration_s")
    if duree is None:
        return "duree_inconnue"
    if duree < DUREE_MIN_S:
        return "duree_courte"
    if duree > DUREE_MAX_S:
        return "duree_longue"
    return None


def nettoyer():
    """Marque les vols invalides et calcule distance_km pour les valides.

    Tout se fait en SQL : parcourir 1,6 M de lignes en Python prendrait des
    dizaines de minutes la ou MySQL le fait en quelques secondes.
    """
    db.execute("UPDATE flight SET is_valid = 1, reject_reason = NULL")

    regles = [
        ("sans_depart", "dep_airport IS NULL"),
        ("sans_arrivee", "arr_airport IS NULL"),
        ("boucle", "dep_airport = arr_airport"),
        ("duree_inconnue", "duration_s IS NULL"),
        ("duree_courte", "duration_s < %s" % DUREE_MIN_S),
        ("duree_longue", "duration_s > %s" % DUREE_MAX_S),
    ]
    compteurs = {}
    for motif, condition in regles:
        # reject_reason IS NULL : on garde le PREMIER motif rencontre,
        # pour que la somme des motifs egale le nombre de vols rejetes.
        compteurs[motif] = db.execute(
            f"UPDATE flight SET is_valid = 0, reject_reason = %s "
            f"WHERE reject_reason IS NULL AND ({condition})",
            (motif,),
        )

    compteurs["aeroport_inconnu"] = db.execute(
        "UPDATE flight f LEFT JOIN airport d ON d.ident = f.dep_airport "
        "LEFT JOIN airport a ON a.ident = f.arr_airport "
        "SET f.is_valid = 0, f.reject_reason = %s "
        "WHERE f.reject_reason IS NULL AND (d.ident IS NULL OR a.ident IS NULL)",
        ("aeroport_inconnu",),
    )

    # Distance orthodromique, calculee directement en SQL par la formule de haversine
    db.execute(
        "UPDATE flight f "
        "JOIN airport d ON d.ident = f.dep_airport "
        "JOIN airport a ON a.ident = f.arr_airport "
        "SET f.distance_km = 6371 * 2 * ASIN(SQRT("
        "  POWER(SIN(RADIANS(a.latitude - d.latitude) / 2), 2) "
        "  + COS(RADIANS(d.latitude)) * COS(RADIANS(a.latitude)) "
        "  * POWER(SIN(RADIANS(a.longitude - d.longitude) / 2), 2))) "
        "WHERE f.is_valid = 1"
    )

    total = db.query("SELECT COUNT(*) AS n FROM flight")[0]["n"]
    valides = db.query("SELECT COUNT(*) AS n FROM flight WHERE is_valid = 1")[0]["n"]
    rapport = {
        "total": total,
        "valides": valides,
        "rejetes": total - valides,
        "taux_rejet": round(100 * (total - valides) / total, 2) if total else 0,
        "motifs": compteurs,
    }
    db.log_collecte("nettoyage", None, None, valides, "ok",
                    f"{rapport['taux_rejet']}% rejetes")
    return rapport


if __name__ == "__main__":
    import json
    print(json.dumps(nettoyer(), indent=2))
