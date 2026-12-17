"""Verifie que la couche d'acces a la base fonctionne et que le schema est en place."""
from noyau import db


def test_connexion_fonctionne():
    conn = db.get_connection()
    assert conn.open
    conn.close()


def test_les_tables_du_schema_existent():
    noms = {ligne["nom"] for ligne in db.query(
        "SELECT table_name AS nom FROM information_schema.tables "
        "WHERE table_schema = %s", ("db_observatoire",)
    )}
    attendues = {
        "airport", "country", "airline", "airport_traffic", "flight",
        "collect_log", "annotation", "agg_airport_traffic", "agg_hourly",
        "agg_country_pair", "agg_route", "agg_monthly",
    }
    assert attendues.issubset(noms)


def test_query_renvoie_des_dictionnaires():
    lignes = db.query("SELECT 42 AS reponse")
    assert lignes == [{"reponse": 42}]


def test_log_collecte_insere_une_ligne():
    avant = db.query("SELECT COUNT(*) AS n FROM collect_log")[0]["n"]
    db.log_collecte("test", None, None, 7, "ok", "essai")
    apres = db.query("SELECT COUNT(*) AS n FROM collect_log")[0]["n"]
    assert apres == avant + 1
    db.execute("DELETE FROM collect_log WHERE source = %s", ("test",))
