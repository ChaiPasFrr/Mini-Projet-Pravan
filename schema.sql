CREATE DATABASE IF NOT EXISTS db_observatoire
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE db_observatoire;

-- Referentiel

CREATE TABLE airport (
    ident             VARCHAR(8) PRIMARY KEY,   -- code ICAO
    iata_code         VARCHAR(4),
    name              VARCHAR(255),
    type              VARCHAR(32),              -- large_airport, medium_airport...
    latitude          DOUBLE,
    longitude         DOUBLE,
    elevation_ft      INT,
    continent         VARCHAR(4),
    iso_country       VARCHAR(2),
    municipality      VARCHAR(128),
    scheduled_service VARCHAR(8),
    INDEX idx_country (iso_country),
    INDEX idx_type (type)
);

CREATE TABLE country (
    iso2           VARCHAR(2) PRIMARY KEY,
    name           VARCHAR(128),
    continent      VARCHAR(4),
    population     BIGINT,
    gdp_usd        DOUBLE,
    gdp_per_capita DOUBLE,
    area_km2       DOUBLE,
    centroid_lat   DOUBLE,   -- barycentre des aeroports du pays
    centroid_lon   DOUBLE
);

CREATE TABLE airline (
    icao_prefix VARCHAR(3) PRIMARY KEY,   -- 3 premieres lettres du callsign
    iata_code   VARCHAR(3),
    name        VARCHAR(128),
    country     VARCHAR(128)
);

CREATE TABLE airport_traffic (
    airport_ident VARCHAR(8),
    year          SMALLINT,
    passengers    BIGINT,
    rank_world    SMALLINT,
    PRIMARY KEY (airport_ident, year)
);

-- Faits

CREATE TABLE flight (
    id             BIGINT AUTO_INCREMENT PRIMARY KEY,
    icao24         VARCHAR(8)  NOT NULL,
    callsign       VARCHAR(16),
    airline_prefix VARCHAR(3),
    dep_airport    VARCHAR(8),
    arr_airport    VARCHAR(8),
    first_seen     DATETIME NOT NULL,
    last_seen      DATETIME,
    duration_s     INT,
    distance_km    DOUBLE,
    is_valid       TINYINT(1) DEFAULT 1,
    reject_reason  VARCHAR(32),
    UNIQUE KEY uq_flight (icao24, first_seen),
    INDEX idx_dep (dep_airport),
    INDEX idx_arr (arr_airport),
    INDEX idx_first_seen (first_seen),
    INDEX idx_valid (is_valid)
);

CREATE TABLE collect_log (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    source       VARCHAR(32),
    window_begin DATETIME NULL,
    window_end   DATETIME NULL,
    nb_rows      INT,
    status       VARCHAR(16),     -- ok | erreur | vide
    message      VARCHAR(255),
    collected_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE annotation (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    scope      VARCHAR(16),       -- airport | country | period
    target     VARCHAR(16),
    date_debut DATE,
    date_fin   DATE,
    auteur     VARCHAR(64),
    texte      TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- Agregats

CREATE TABLE agg_airport_traffic (
    airport_ident VARCHAR(8) PRIMARY KEY,
    nb_departures INT, nb_arrivals INT, nb_total INT,
    rank_traffic  INT, share DOUBLE
);

CREATE TABLE agg_hourly (
    mode       VARCHAR(8),   -- utc | local
    hour       TINYINT,
    nb_flights INT,
    PRIMARY KEY (mode, hour)
);

CREATE TABLE agg_country_pair (
    origin_country VARCHAR(2), dest_country VARCHAR(2),
    nb_flights     INT, distance_km DOUBLE,
    PRIMARY KEY (origin_country, dest_country)
);

CREATE TABLE agg_route (
    dep_airport VARCHAR(8), arr_airport VARCHAR(8),
    nb_flights  INT, distance_km DOUBLE,
    PRIMARY KEY (dep_airport, arr_airport)
);

CREATE TABLE agg_monthly (
    ym            CHAR(7),      -- AAAA-MM
    airport_ident VARCHAR(8),
    nb_flights    INT,
    share         DOUBLE,       -- part du mois, immunisee au biais de couverture
    PRIMARY KEY (ym, airport_ident)
);
