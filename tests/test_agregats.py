"""Verifie que les agregats sont coherents avec les donnees sources."""
from noyau import db
from traitement import agregats


def test_calcul_renvoie_les_cinq_compteurs():
    resultat = agregats.calculer_tous()
    assert set(resultat) == {"airport_traffic", "hourly", "country_pair",
                             "route", "monthly"}
    assert all(isinstance(v, int) for v in resultat.values())


def test_le_total_des_departs_agreges_egale_le_nombre_de_vols_valides():
    agregats.calculer_tous()
    agrege = db.query("SELECT SUM(nb_departures) AS n FROM agg_airport_traffic")[0]["n"]
    reel = db.query("SELECT COUNT(*) AS n FROM flight WHERE is_valid = 1")[0]["n"]
    assert agrege == reel


def test_les_parts_horaires_couvrent_les_vingt_quatre_heures():
    agregats.calculer_tous()
    for mode in ("utc", "local"):
        heures = db.query("SELECT hour FROM agg_hourly WHERE mode = %s", (mode,))
        assert len(heures) == 24
        assert {h["hour"] for h in heures} == set(range(24))


def test_les_parts_mensuelles_somment_a_un_par_mois():
    agregats.calculer_tous()
    for ligne in db.query("SELECT ym, SUM(share) AS total FROM agg_monthly GROUP BY ym"):
        assert abs(float(ligne["total"]) - 1.0) < 0.01


def test_le_classement_rank_traffic_est_strictement_croissant_avec_le_rang():
    agregats.calculer_tous()
    lignes = db.query(
        "SELECT nb_total, rank_traffic FROM agg_airport_traffic "
        "WHERE rank_traffic IS NOT NULL ORDER BY rank_traffic"
    )
    assert len(lignes) == db.query("SELECT COUNT(*) AS n FROM agg_airport_traffic")[0]["n"], \
        "rank_traffic ne doit jamais etre NULL"
    for precedent, suivant in zip(lignes, lignes[1:]):
        assert precedent["nb_total"] >= suivant["nb_total"], \
            "le trafic doit decroitre (ou rester egal) quand le rang augmente"
