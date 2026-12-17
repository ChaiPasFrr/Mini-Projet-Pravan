"""Pre-calcul des agregats servis au tableau de bord.

Idempotent : chaque table est videe puis reconstruite. Relancer apres chaque
nouvelle collecte.
"""
from noyau import db


def _recalculer(table, sql_insertion):
    db.execute(f"TRUNCATE TABLE {table}")
    return db.execute(sql_insertion)


def agreger_aeroports():
    """Departs, arrivees et part de chaque aeroport dans le trafic total."""
    nb = _recalculer(
        "agg_airport_traffic",
        "INSERT INTO agg_airport_traffic (airport_ident, nb_departures, nb_arrivals, nb_total) "
        "SELECT ident, "
        "  COALESCE(d.nb, 0), COALESCE(a.nb, 0), COALESCE(d.nb, 0) + COALESCE(a.nb, 0) "
        "FROM airport ap "
        "LEFT JOIN (SELECT dep_airport AS i, COUNT(*) AS nb FROM flight "
        "           WHERE is_valid = 1 GROUP BY dep_airport) d ON d.i = ap.ident "
        "LEFT JOIN (SELECT arr_airport AS i, COUNT(*) AS nb FROM flight "
        "           WHERE is_valid = 1 GROUP BY arr_airport) a ON a.i = ap.ident "
        "WHERE COALESCE(d.nb, 0) + COALESCE(a.nb, 0) > 0"
    )
    total = db.query("SELECT SUM(nb_total) AS n FROM agg_airport_traffic")[0]["n"] or 1
    db.execute("UPDATE agg_airport_traffic SET share = CAST(nb_total AS DOUBLE) / %s", (total,))
    # Classement par trafic decroissant, necessaire a la loi de Zipf (H1)
    # On evite les variables de session MySQL (@r) : elles sont scopees a la
    # connexion, or db.execute() ouvre une nouvelle connexion a chaque appel
    # et la referme ensuite. Le "SET @r := 0" d'un premier appel n'a donc
    # aucun effet sur la connexion utilisee par l'UPDATE suivant, ce qui
    # laissait rank_traffic entierement NULL. On utilise a la place une
    # fonction fenetre SQL (ROW_NUMBER), calculee et appliquee en un seul
    # UPDATE ... JOIN, independant de toute variable de session.
    db.execute(
        "UPDATE agg_airport_traffic a "
        "JOIN (SELECT airport_ident, "
        "             ROW_NUMBER() OVER (ORDER BY nb_total DESC) AS rg "
        "      FROM agg_airport_traffic) r ON r.airport_ident = a.airport_ident "
        "SET a.rank_traffic = r.rg"
    )
    return nb


def agreger_horaires():
    """Distribution horaire des departs, en UTC et en heure locale (H2).

    L'heure locale est deduite de la longitude de l'aeroport de depart :
    la Terre tourne de 15 degres par heure.
    """
    db.execute("TRUNCATE TABLE agg_hourly")
    nb = db.execute(
        "INSERT INTO agg_hourly (mode, hour, nb_flights) "
        "SELECT 'utc', HOUR(first_seen), COUNT(*) FROM flight "
        "WHERE is_valid = 1 GROUP BY HOUR(first_seen)"
    )
    nb += db.execute(
        "INSERT INTO agg_hourly (mode, hour, nb_flights) "
        "SELECT 'local', MOD(ROUND(HOUR(f.first_seen) + MINUTE(f.first_seen)/60 "
        "                          + d.longitude/15) + 24, 24), COUNT(*) "
        "FROM flight f JOIN airport d ON d.ident = f.dep_airport "
        "WHERE f.is_valid = 1 "
        "GROUP BY MOD(ROUND(HOUR(f.first_seen) + MINUTE(f.first_seen)/60 "
        "                   + d.longitude/15) + 24, 24)"
    )
    # Les heures sans aucun vol doivent exister pour que les courbes soient continues
    for mode in ("utc", "local"):
        for heure in range(24):
            db.execute(
                "INSERT IGNORE INTO agg_hourly (mode, hour, nb_flights) VALUES (%s, %s, 0)",
                (mode, heure),
            )
    return nb


def agreger_paires_pays():
    """Flux entre pays, avec la distance entre centroides (support de H3)."""
    return _recalculer(
        "agg_country_pair",
        "INSERT INTO agg_country_pair (origin_country, dest_country, nb_flights, distance_km) "
        "SELECT d.iso_country, a.iso_country, COUNT(*), AVG(f.distance_km) "
        "FROM flight f "
        "JOIN airport d ON d.ident = f.dep_airport "
        "JOIN airport a ON a.ident = f.arr_airport "
        "WHERE f.is_valid = 1 AND d.iso_country IS NOT NULL AND a.iso_country IS NOT NULL "
        "GROUP BY d.iso_country, a.iso_country"
    )


def agreger_routes():
    """Les liaisons aeroport a aeroport, pour les arcs de la carte."""
    return _recalculer(
        "agg_route",
        "INSERT INTO agg_route (dep_airport, arr_airport, nb_flights, distance_km) "
        "SELECT dep_airport, arr_airport, COUNT(*), AVG(distance_km) FROM flight "
        "WHERE is_valid = 1 GROUP BY dep_airport, arr_airport"
    )


def agreger_mensuel():
    """Part de chaque aeroport dans le total de son mois.

    On stocke une PART et non un volume : la couverture du reseau OpenSky
    s'est densifiee au fil des mois, donc les volumes bruts ne sont pas
    comparables d'un mois a l'autre.
    """
    nb = _recalculer(
        "agg_monthly",
        "INSERT INTO agg_monthly (ym, airport_ident, nb_flights) "
        "SELECT DATE_FORMAT(first_seen, '%%Y-%%m'), dep_airport, COUNT(*) FROM flight "
        "WHERE is_valid = 1 GROUP BY DATE_FORMAT(first_seen, '%%Y-%%m'), dep_airport"
    )
    db.execute(
        "UPDATE agg_monthly m "
        "JOIN (SELECT ym, SUM(nb_flights) AS total FROM agg_monthly GROUP BY ym) t "
        "  ON t.ym = m.ym "
        "SET m.share = CAST(m.nb_flights AS DOUBLE) / t.total"
    )
    return nb


def calculer_tous():
    resultat = {
        "airport_traffic": agreger_aeroports(),
        "hourly": agreger_horaires(),
        "country_pair": agreger_paires_pays(),
        "route": agreger_routes(),
        "monthly": agreger_mensuel(),
    }
    db.log_collecte("agregats", None, None, sum(resultat.values()), "ok", str(resultat))
    return resultat


if __name__ == "__main__":
    import json
    print(json.dumps(calculer_tous(), indent=2))
