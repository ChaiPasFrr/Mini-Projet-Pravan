"""Canal API : vols reels (OpenSky Network).

Mesures du 16/12/2026 :
  - /api/flights/all accepte des fenetres de 2 h maximum
  - un appel coute 30 credits, le quota est de 4 000/jour (soit ~133 appels)
  - l'historique authentifie remonte a 1 an
  - le quota restant se lit dans l'en-tete X-Rate-Limit-Remaining
"""
import calendar
import time
from datetime import datetime, timezone

import requests

import config
from noyau import db

URL_TOKEN = ("https://auth.opensky-network.org/auth/realms/opensky-network"
             "/protocol/openid-connect/token")
URL_VOLS = "https://opensky-network.org/api/flights/all"
URL_ETATS = "https://opensky-network.org/api/states/all"

TAILLE_FENETRE = 7200       # 2 h, maximum accepte par l'API
COUT_APPEL = 30             # credits par appel, mesure
NB_TENTATIVES = 3

_token = {"valeur": None, "expire_a": 0}


def obtenir_token():
    """Jeton OAuth2 (client credentials), valable 1800 s. Renouvele avant expiration."""
    if _token["valeur"] and time.time() < _token["expire_a"] - 60:
        return _token["valeur"]

    reponse = requests.post(
        URL_TOKEN,
        data={
            "grant_type": "client_credentials",
            "client_id": config.OPENSKY_CLIENT_ID,
            "client_secret": config.OPENSKY_CLIENT_SECRET,
        },
        timeout=60,
    )
    reponse.raise_for_status()
    donnees = reponse.json()
    _token["valeur"] = donnees["access_token"]
    _token["expire_a"] = time.time() + donnees.get("expires_in", 1800)
    return _token["valeur"]


def decouper_fenetres(debut, fin, taille=TAILLE_FENETRE):
    """Decoupe un intervalle en fenetres de 2 h au plus."""
    fenetres = []
    courant = debut
    while courant < fin:
        fenetres.append((courant, min(courant + taille, fin)))
        courant += taille
    return fenetres


def quota_insuffisant(credits_restants):
    """Vrai s'il ne reste pas de quoi payer un appel de plus."""
    return credits_restants is not None and credits_restants < COUT_APPEL


def vol_vers_tuple(vol):
    """Convertit un vol de l'API en tuple pret pour l'insertion."""
    callsign = (vol.get("callsign") or "").strip() or None
    # Les 3 premieres lettres d'un callsign commercial identifient la compagnie
    # (DAH1234 -> DAH -> Air Algerie). Les immatriculations privees (N12AB)
    # ne suivent pas cette convention : on ne leur attribue pas de prefixe.
    prefixe = None
    if callsign and len(callsign) > 3 and callsign[:3].isalpha():
        prefixe = callsign[:3].upper()

    premier = vol.get("firstSeen")
    dernier = vol.get("lastSeen")
    duree = (dernier - premier) if (premier and dernier) else None

    return (
        vol.get("icao24"),
        callsign,
        prefixe,
        vol.get("estDepartureAirport"),
        vol.get("estArrivalAirport"),
        datetime.fromtimestamp(premier, tz=timezone.utc).replace(tzinfo=None) if premier else None,
        datetime.fromtimestamp(dernier, tz=timezone.utc).replace(tzinfo=None) if dernier else None,
        duree,
    )


def recuperer_vols(debut, fin):
    """Appelle l'API pour une fenetre. Renvoie (liste de vols, credits restants)."""
    entetes = {"Authorization": f"Bearer {obtenir_token()}"}
    reponse = requests.get(
        URL_VOLS, headers=entetes,
        params={"begin": debut, "end": fin}, timeout=180,
    )
    restants = reponse.headers.get("X-Rate-Limit-Remaining")
    restants = int(restants) if restants is not None else None
    if reponse.status_code == 404:
        return [], restants          # aucune donnee sur cette fenetre
    reponse.raise_for_status()
    return reponse.json() or [], restants


def inserer_vols(vols):
    """Insere par lots. INSERT IGNORE + UNIQUE(icao24, first_seen) rendent
    la collecte idempotente : relancer une fenetre ne cree pas de doublon."""
    lignes = [vol_vers_tuple(v) for v in vols if v.get("icao24") and v.get("firstSeen")]
    return db.executemany(
        "INSERT IGNORE INTO flight (icao24, callsign, airline_prefix, dep_airport, "
        "arr_airport, first_seen, last_seen, duration_s) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
        lignes,
    )


def fenetres_deja_collectees():
    """Fenetres deja traitees avec succes, lues depuis collect_log.
    Permet de relancer la collecte sans repayer les appels deja effectues.

    L'epoch est recalcule en Python (calendar.timegm) plutot qu'avec la
    fonction SQL UNIX_TIMESTAMP() : celle-ci interprete le datetime stocke
    selon le fuseau horaire du serveur MySQL (ex: CET), alors que nos
    window_begin sont des datetimes naifs deja en UTC (voir utcfromtimestamp
    plus bas). Melanger les deux decale la comparaison d'une heure et rend
    la detection de fenetres deja collectees peu fiable."""
    lignes = db.query(
        "SELECT window_begin FROM collect_log "
        "WHERE source = %s AND status = %s", ("opensky", "ok")
    )
    return {
        calendar.timegm(l["window_begin"].timetuple())
        for l in lignes if l["window_begin"]
    }


def collecter(debut, fin):
    """Collecte tous les vols entre deux timestamps UNIX.

    S'arrete proprement a l'epuisement du quota plutot que d'enchainer des 429 :
    la reprise du lendemain repartira exactement d'ou on s'est arrete.
    """
    deja = fenetres_deja_collectees()
    stats = {"fenetres": 0, "ignorees": 0, "vols": 0, "erreurs": 0, "quota_epuise": False}

    for f_debut, f_fin in decouper_fenetres(debut, fin):
        if f_debut in deja:
            stats["ignorees"] += 1
            continue

        d_dt = datetime.utcfromtimestamp(f_debut)
        f_dt = datetime.utcfromtimestamp(f_fin)

        for tentative in range(1, NB_TENTATIVES + 1):
            try:
                vols, restants = recuperer_vols(f_debut, f_fin)
                nb = inserer_vols(vols)
                db.log_collecte("opensky", d_dt, f_dt, nb, "ok",
                                f"{len(vols)} recus, credits restants {restants}")
                stats["fenetres"] += 1
                stats["vols"] += nb
                print(f"  {d_dt} -> {f_dt} : {nb} vols (credits {restants})")

                if quota_insuffisant(restants):
                    print("Quota epuise, arret propre. Relancer demain.")
                    stats["quota_epuise"] = True
                    return stats
                break
            except Exception as erreur:
                if tentative == NB_TENTATIVES:
                    db.log_collecte("opensky", d_dt, f_dt, 0, "erreur", str(erreur))
                    stats["erreurs"] += 1
                    print(f"  {d_dt} : echec definitif ({erreur})")
                else:
                    time.sleep(5 * tentative)   # temporisation croissante
    return stats


def etats_temps_reel():
    """Positions instantanees des avions en vol, pour la carte live de la SPA."""
    entetes = {"Authorization": f"Bearer {obtenir_token()}"}
    reponse = requests.get(URL_ETATS, headers=entetes, timeout=60)
    reponse.raise_for_status()
    return reponse.json()


if __name__ == "__main__":
    import sys
    maintenant = int(time.time())
    jours = int(sys.argv[1]) if len(sys.argv) > 1 else 7
    # On s'arrete 2 h avant maintenant : les vols en cours ne sont pas encore consolides
    print(collecter(maintenant - jours * 86400, maintenant - 7200))
