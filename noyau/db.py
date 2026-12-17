"""Acces MySQL partage par la collecte, le traitement et l'API.

On utilise pymysql directement plutot que flask-mysql : les scripts de collecte
s'executent hors contexte Flask, alors que flask-mysql exige une application
Flask initialisee.
"""
import pymysql
import config


def get_connection():
    """Ouvre une connexion MySQL. Les resultats sortent sous forme de dictionnaires."""
    return pymysql.connect(
        host=config.MYSQL_HOST,
        port=config.MYSQL_PORT,
        user=config.MYSQL_USER,
        password=config.MYSQL_PASSWORD,
        database=config.MYSQL_DB,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=False,
    )


def query(sql, params=None):
    """Execute un SELECT et renvoie la liste des lignes."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params or ())
            return cur.fetchall()
    finally:
        conn.close()


def execute(sql, params=None):
    """Execute un INSERT / UPDATE / DELETE et renvoie le nombre de lignes touchees."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            nb = cur.execute(sql, params or ())
        conn.commit()
        return nb
    finally:
        conn.close()


def executemany(sql, seq):
    """Insertion par lots : indispensable pour les ~1,6 M de vols.
    Inserer ligne par ligne prendrait des heures la ou un lot prend des minutes."""
    if not seq:
        return 0
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            nb = cur.executemany(sql, seq)
        conn.commit()
        return nb
    finally:
        conn.close()


def log_collecte(source, debut, fin, nb_rows, status, message=""):
    """Trace un appel de collecte. Cette table documente la chaine de collecte
    exigee par le README du mini-projet."""
    execute(
        "INSERT INTO collect_log (source, window_begin, window_end, nb_rows, status, message) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (source, debut, fin, nb_rows, status, message[:255]),
    )
