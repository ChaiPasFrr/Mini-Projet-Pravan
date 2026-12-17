"""Tests des regles de qualite des donnees."""
from datetime import datetime
from traitement import nettoyage

AEROPORTS = {"DAAG", "LFPG", "OMDB"}


def vol(**surcharges):
    base = {
        "dep_airport": "DAAG", "arr_airport": "LFPG",
        "first_seen": datetime(2026, 12, 16, 8, 0),
        "last_seen": datetime(2026, 12, 16, 10, 0),
        "duration_s": 7200,
    }
    base.update(surcharges)
    return base


def test_un_vol_normal_nest_pas_rejete():
    assert nettoyage.motif_rejet(vol(), AEROPORTS) is None


def test_rejet_sans_aeroport_de_depart():
    assert nettoyage.motif_rejet(vol(dep_airport=None), AEROPORTS) == "sans_depart"


def test_rejet_sans_aeroport_darrivee():
    assert nettoyage.motif_rejet(vol(arr_airport=None), AEROPORTS) == "sans_arrivee"


def test_rejet_des_boucles():
    assert nettoyage.motif_rejet(vol(arr_airport="DAAG"), AEROPORTS) == "boucle"


def test_rejet_duree_trop_courte():
    # Moins de 5 minutes : ce n'est pas un vol, c'est un artefact de detection
    assert nettoyage.motif_rejet(vol(duration_s=120), AEROPORTS) == "duree_courte"


def test_rejet_duree_trop_longue():
    # Plus de 20 h : aucun vol commercial, c'est un suivi errone
    assert nettoyage.motif_rejet(vol(duration_s=80000), AEROPORTS) == "duree_longue"


def test_rejet_aeroport_hors_referentiel():
    assert nettoyage.motif_rejet(vol(arr_airport="ZZZZ"), AEROPORTS) == "aeroport_inconnu"


def test_une_duree_limite_acceptable_passe():
    assert nettoyage.motif_rejet(vol(duration_s=300), AEROPORTS) is None
    assert nettoyage.motif_rejet(vol(duration_s=72000), AEROPORTS) is None
