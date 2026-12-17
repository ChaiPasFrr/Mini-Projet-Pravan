"""Orchestrateur de la collecte.

Ordre impose : les referentiels d'abord (les vols y font reference), les vols ensuite.
"""
import time

from collecte import opensky, ourairports, wikipedia_scraper, worldbank

JOUR = 86400


def fenetres_saisonnieres(maintenant, nb_mois=12):
    """Une journee complete par mois sur les 12 derniers mois.

    Sert a observer la variation annuelle. Attention : a cause du biais de
    couverture d'OpenSky (reseau de recepteurs en croissance), ces journees ne
    se comparent qu'en PARTS, jamais en volumes absolus.
    """
    fenetres = []
    for mois in range(1, nb_mois + 1):
        debut = maintenant - mois * 30 * JOUR
        debut = debut - (debut % JOUR)      # cale sur minuit UTC
        fenetres.append((debut, debut + JOUR))
    return fenetres


def collecter_referentiels():
    print("== Referentiels ==")
    print(f"  aeroports (open data)    : {ourairports.charger_aeroports()}")
    print(f"  pays (API World Bank)    : {worldbank.charger_pays()}")
    print(f"  centroides               : {worldbank.calculer_centroides()}")
    print(f"  trafic pax (scraping)    : {wikipedia_scraper.charger_trafic()}")
    print(f"  compagnies (scraping)    : {wikipedia_scraper.charger_compagnies()}")


def tout_collecter(jours_denses=7):
    """Referentiels, puis fenetre dense, puis echantillon saisonnier."""
    maintenant = int(time.time())
    collecter_referentiels()

    print(f"\n== Fenetre dense ({jours_denses} jours) ==")
    stats_dense = opensky.collecter(maintenant - jours_denses * JOUR, maintenant - 7200)

    stats_saison = {"fenetres": 0, "vols": 0, "erreurs": 0, "ignorees": 0,
                    "quota_epuise": False}
    if not stats_dense["quota_epuise"]:
        print("\n== Echantillon saisonnier (12 mois) ==")
        for debut, fin in fenetres_saisonnieres(maintenant):
            partiel = opensky.collecter(debut, fin)
            for cle in ("fenetres", "vols", "erreurs", "ignorees"):
                stats_saison[cle] += partiel[cle]
            if partiel["quota_epuise"]:
                stats_saison["quota_epuise"] = True
                break
    else:
        print("\nQuota epuise sur la fenetre dense : relancer demain pour le saisonnier.")

    return {"dense": stats_dense, "saisonnier": stats_saison}


if __name__ == "__main__":
    resultat = tout_collecter()
    print(f"\nTotal : {resultat['dense']['vols'] + resultat['saisonnier']['vols']} vols")
