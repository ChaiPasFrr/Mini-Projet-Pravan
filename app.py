"""Services web REST de l'observatoire du trafic aerien.

Ce fichier ne contient QUE des routes : la collecte vit dans collecte/,
les analyses dans traitement/. Les resultats des trois hypotheses sont lus
depuis des fichiers JSON pre-calcules, jamais recalcules a la volee.
"""
import json
import os

from flask import Flask, jsonify, make_response, render_template, request

from noyau import db

app = Flask(__name__)

DOSSIER_RESULTATS = os.path.join("traitement", "resultats")


def _entier_positif(nom, defaut, maximum):
    """Lit un parametre entier de la requete, ou leve ValueError."""
    brut = request.args.get(nom)
    if brut is None:
        return defaut
    valeur = int(brut)          # leve ValueError si ce n'est pas un entier
    if valeur <= 0 or valeur > maximum:
        raise ValueError(f"{nom} doit etre compris entre 1 et {maximum}")
    return valeur


def _lire_resultat(nom):
    """Relit un resultat d'analyse pre-calcule."""
    chemin = os.path.join(DOSSIER_RESULTATS, f"{nom}.json")
    if not os.path.exists(chemin):
        return None
    with open(chemin, encoding="utf-8") as fichier:
        return json.load(fichier)


@app.errorhandler(ValueError)
def parametre_invalide(erreur):
    return make_response(jsonify({"erreur": str(erreur)}), 400)


@app.route("/")
def index():
    """Unique page HTML : c'est une Single Page Application."""
    return render_template("index.html")


@app.route("/api/stats/overview", methods=["GET"])
def overview():
    vols = db.query(
        "SELECT COUNT(*) AS total, "
        "       SUM(is_valid) AS valides, "
        "       MIN(first_seen) AS debut, MAX(first_seen) AS fin FROM flight"
    )[0]
    total = vols["total"] or 0
    valides = int(vols["valides"] or 0)
    motifs = db.query(
        "SELECT reject_reason, COUNT(*) AS n FROM flight "
        "WHERE is_valid = 0 GROUP BY reject_reason ORDER BY n DESC"
    )
    return make_response(jsonify({
        "nb_vols": total,
        "nb_vols_valides": valides,
        "taux_rejet": round(100 * (total - valides) / total, 2) if total else 0,
        "nb_aeroports": db.query(
            "SELECT COUNT(*) AS n FROM agg_airport_traffic")[0]["n"],
        "nb_pays": db.query(
            "SELECT COUNT(DISTINCT origin_country) AS n FROM agg_country_pair")[0]["n"],
        "nb_routes": db.query("SELECT COUNT(*) AS n FROM agg_route")[0]["n"],
        "periode_debut": str(vols["debut"]) if vols["debut"] else None,
        "periode_fin": str(vols["fin"]) if vols["fin"] else None,
        "motifs_rejet": motifs,
    }), 200)


@app.route("/api/stats/top-airports", methods=["GET"])
def top_airports():
    limite = _entier_positif("limit", 20, 200)
    lignes = db.query(
        "SELECT a.airport_ident, ap.name, ap.iso_country, ap.latitude, ap.longitude, "
        "       a.nb_departures, a.nb_arrivals, a.nb_total, a.share, a.rank_traffic "
        "FROM agg_airport_traffic a JOIN airport ap ON ap.ident = a.airport_ident "
        "ORDER BY a.nb_total DESC LIMIT %s",
        (limite,),
    )
    return make_response(jsonify(lignes), 200)


@app.route("/api/stats/concentration", methods=["GET"])
def concentration():
    resultat = _lire_resultat("h1")
    if resultat is None:
        return make_response(
            jsonify({"erreur": "analyse H1 non calculee, lancer traitement.h1_concentration"}),
            404)
    return make_response(jsonify(resultat), 200)


@app.route("/api/stats/hourly", methods=["GET"])
def hourly():
    mode = request.args.get("mode", "local")
    if mode not in ("utc", "local"):
        raise ValueError("mode doit valoir 'utc' ou 'local'")

    resultat = _lire_resultat("h2")
    if resultat is None:
        return make_response(
            jsonify({"erreur": "analyse H2 non calculee, lancer traitement.h2_rythme"}),
            404)
    reponse = dict(resultat[mode])
    reponse["mode"] = mode
    reponse["comparaison"] = {
        "cv_utc": resultat["utc"]["cv"],
        "cv_local": resultat["local"]["cv"],
        "gain_contraste": resultat["gain_contraste"],
        "validee": resultat["validee"],
    }
    return make_response(jsonify(reponse), 200)


@app.route("/api/stats/gravity", methods=["GET"])
def gravity():
    resultat = _lire_resultat("h3")
    if resultat is None:
        return make_response(
            jsonify({"erreur": "analyse H3 non calculee, lancer traitement.h3_gravite"}),
            404)
    return make_response(jsonify(resultat), 200)


@app.route("/api/stats/monthly", methods=["GET"])
def monthly():
    """Parts mensuelles. On expose des PARTS et non des volumes : la couverture
    du reseau OpenSky a evolue, les volumes bruts ne sont pas comparables."""
    aeroport = request.args.get("airport")
    if aeroport:
        lignes = db.query(
            "SELECT ym, airport_ident, nb_flights, share FROM agg_monthly "
            "WHERE airport_ident = %s ORDER BY ym", (aeroport,)
        )
    else:
        lignes = db.query(
            "SELECT ym, SUM(nb_flights) AS nb_flights FROM agg_monthly "
            "GROUP BY ym ORDER BY ym"
        )
    return make_response(jsonify(lignes), 200)


@app.route("/api/routes", methods=["GET"])
def routes():
    limite = _entier_positif("limit", 200, 2000)
    lignes = db.query(
        "SELECT r.dep_airport, r.arr_airport, r.nb_flights, r.distance_km, "
        "       d.latitude AS dep_lat, d.longitude AS dep_lon, "
        "       a.latitude AS arr_lat, a.longitude AS arr_lon "
        "FROM agg_route r "
        "JOIN airport d ON d.ident = r.dep_airport "
        "JOIN airport a ON a.ident = r.arr_airport "
        "ORDER BY r.nb_flights DESC LIMIT %s",
        (limite,),
    )
    return make_response(jsonify(lignes), 200)


@app.route("/api/airports", methods=["GET"])
def airports():
    limite = _entier_positif("limit", 100, 2000)
    pays = request.args.get("country")
    if pays:
        lignes = db.query(
            "SELECT ident, iata_code, name, iso_country, latitude, longitude, type "
            "FROM airport WHERE iso_country = %s ORDER BY name LIMIT %s",
            (pays.upper(), limite),
        )
    else:
        lignes = db.query(
            "SELECT ident, iata_code, name, iso_country, latitude, longitude, type "
            "FROM airport ORDER BY name LIMIT %s", (limite,)
        )
    return make_response(jsonify(lignes), 200)


@app.route("/api/live", methods=["GET"])
def live():
    """Positions instantanees des avions. Le serveur fait l'appel a OpenSky :
    le navigateur n'a ainsi jamais connaissance des identifiants."""
    from collecte import opensky
    try:
        donnees = opensky.etats_temps_reel()
    except Exception as erreur:
        return make_response(jsonify({"erreur": f"OpenSky indisponible : {erreur}"}), 503)

    avions = [
        {"icao24": e[0], "callsign": (e[1] or "").strip(),
         "pays": e[2], "longitude": e[5], "latitude": e[6],
         "altitude": e[7], "cap": e[10]}
        for e in (donnees.get("states") or [])
        if e[5] is not None and e[6] is not None
    ]
    return make_response(jsonify({"time": donnees.get("time"), "avions": avions}), 200)


@app.route("/api/collect-log", methods=["GET"])
def collect_log():
    limite = _entier_positif("limit", 50, 500)
    lignes = db.query(
        "SELECT source, window_begin, window_end, nb_rows, status, message, collected_at "
        "FROM collect_log ORDER BY collected_at DESC LIMIT %s", (limite,)
    )
    for ligne in lignes:
        for cle in ("window_begin", "window_end", "collected_at"):
            if ligne[cle] is not None:
                ligne[cle] = str(ligne[cle])
    return make_response(jsonify(lignes), 200)


SCOPES_VALIDES = ("airport", "country", "period")


def _lire_formulaire_annotation():
    """Valide et normalise les champs d'une annotation."""
    scope = request.form.get("scope", "").strip()
    if scope not in SCOPES_VALIDES:
        raise ValueError(f"scope doit valoir l'un de {SCOPES_VALIDES}")
    texte = request.form.get("texte", "").strip()
    if not texte:
        raise ValueError("texte est obligatoire")
    return (
        scope,
        (request.form.get("target") or "").strip()[:16] or None,
        request.form.get("date_debut") or None,
        request.form.get("date_fin") or None,
        (request.form.get("auteur") or "anonyme").strip()[:64],
        texte,
    )


@app.route("/api/annotations", methods=["GET"])
def lister_annotations():
    lignes = db.query(
        "SELECT id, scope, target, date_debut, date_fin, auteur, texte, created_at "
        "FROM annotation ORDER BY created_at DESC"
    )
    for ligne in lignes:
        for cle in ("date_debut", "date_fin", "created_at"):
            if ligne[cle] is not None:
                ligne[cle] = str(ligne[cle])
    return make_response(jsonify(lignes), 200)


@app.route("/api/annotations", methods=["POST"])
def creer_annotation():
    valeurs = _lire_formulaire_annotation()
    conn = db.get_connection()
    try:
        with conn.cursor() as curseur:
            curseur.execute(
                "INSERT INTO annotation (scope, target, date_debut, date_fin, auteur, texte) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                valeurs,
            )
            identifiant = curseur.lastrowid
        conn.commit()
    finally:
        conn.close()
    return make_response(jsonify({"id": identifiant}), 201)


@app.route("/api/annotations/<int:identifiant>", methods=["PUT"])
def modifier_annotation(identifiant):
    valeurs = _lire_formulaire_annotation()
    nb = db.execute(
        "UPDATE annotation SET scope = %s, target = %s, date_debut = %s, "
        "date_fin = %s, auteur = %s, texte = %s WHERE id = %s",
        valeurs + (identifiant,),
    )
    if nb == 0:
        # Aucune ligne touchee : soit l'id n'existe pas, soit rien n'a change.
        # On distingue les deux cas, sinon une modification a l'identique
        # renverrait un 404 trompeur.
        existe = db.query("SELECT id FROM annotation WHERE id = %s", (identifiant,))
        if not existe:
            return make_response(jsonify({"erreur": "annotation introuvable"}), 404)
    return make_response(jsonify({"id": identifiant}), 200)


@app.route("/api/annotations/<int:identifiant>", methods=["DELETE"])
def supprimer_annotation(identifiant):
    nb = db.execute("DELETE FROM annotation WHERE id = %s", (identifiant,))
    if nb == 0:
        return make_response(jsonify({"erreur": "annotation introuvable"}), 404)
    return make_response("", 204)


@app.route("/api/stats/validation", methods=["GET"])
def validation_croisee():
    """Confronte notre classement (vols observes) au classement officiel
    (trafic passagers scrape sur Wikipedia).

    Une forte correlation de rangs atteste que notre collecte reflete bien
    le trafic reel, malgre la couverture partielle du reseau OpenSky.
    """
    lignes = db.query(
        "SELECT a.airport_ident AS ident, ap.name, a.rank_traffic AS rang_observe, "
        "       t.rank_world AS rang_officiel, t.passengers AS passagers "
        "FROM agg_airport_traffic a "
        "JOIN airport ap ON ap.ident = a.airport_ident "
        "JOIN airport_traffic t ON t.airport_ident = a.airport_ident "
        "WHERE t.rank_world IS NOT NULL "
        "ORDER BY t.rank_world"
    )

    correlation = 0.0
    if len(lignes) >= 3:
        import numpy as np
        observes = np.array([l["rang_observe"] for l in lignes], dtype=float)
        officiels = np.array([l["rang_officiel"] for l in lignes], dtype=float)
        # Correlation de Pearson sur les RANGS, ce qui equivaut au rho de Spearman
        if observes.std() > 0 and officiels.std() > 0:
            correlation = float(np.corrcoef(observes, officiels)[0, 1])

    return make_response(jsonify({
        "nb_aeroports_compares": len(lignes),
        "correlation_rangs": round(correlation, 4),
        "interpretation": (
            "forte concordance" if correlation > 0.7
            else "concordance moderee" if correlation > 0.4
            else "faible concordance"
        ),
        "comparaison": lignes[:30],
    }), 200)


@app.route("/api/stats/top-airlines", methods=["GET"])
def top_airlines():
    """Compagnies les plus actives : le prefixe du callsign (3 lettres)
    est joint au referentiel scrape sur Wikipedia pour obtenir un vrai nom."""
    limite = _entier_positif("limit", 20, 200)
    lignes = db.query(
        "SELECT f.airline_prefix, COALESCE(al.name, f.airline_prefix) AS nom, "
        "       al.country, COUNT(*) AS nb_vols "
        "FROM flight f LEFT JOIN airline al ON al.icao_prefix = f.airline_prefix "
        "WHERE f.is_valid = 1 AND f.airline_prefix IS NOT NULL "
        "GROUP BY f.airline_prefix, al.name, al.country "
        "ORDER BY nb_vols DESC LIMIT %s",
        (limite,),
    )
    return make_response(jsonify(lignes), 200)


if __name__ == "__main__":
    # debug=True volontaire pour le developpement ; a desactiver en production
    app.run(debug=True, port=5050)
