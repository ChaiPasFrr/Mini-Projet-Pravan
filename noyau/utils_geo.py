"""Calculs geographiques et temporels partages par le traitement."""
import math

RAYON_TERRE_KM = 6371.0


def haversine_km(lat1, lon1, lat2, lon2):
    """Distance orthodromique entre deux points, en kilometres.

    La formule de haversine suit la courbure de la Terre : une difference
    de longitude ne vaut pas la meme distance a l'equateur et pres des poles.
    """
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (math.sin(d_phi / 2) ** 2
         + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2)
    return 2 * RAYON_TERRE_KM * math.asin(math.sqrt(a))


def heure_locale(dt_utc, longitude):
    """Heure solaire locale (0 a 23) deduite de la longitude.

    La Terre tourne de 15 degres par heure : la longitude donne donc un
    decalage horaire approche, sans dependre d'une base de fuseaux horaires.
    C'est le support de l'hypothese H2.
    """
    decalage = longitude / 15.0
    return int(round(dt_utc.hour + dt_utc.minute / 60.0 + decalage)) % 24
