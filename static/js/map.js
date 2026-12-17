'use strict';

/* Cartes Leaflet.

   Le volume de trafic est une grandeur continue : on l'encode par la TAILLE
   des cercles et par une rampe d'une seule teinte (bleu, clair vers fonce),
   jamais par un arc-en-ciel de couleurs categorielles. */

const RAMPE_BLEUE = ['#cde2fb', '#9ec5f4', '#6da7ec', '#3987e5', '#256abf', '#104281'];

const cartes = {};

function creerCarte(idConteneur, vue) {
    if (cartes[idConteneur]) {
        return cartes[idConteneur];
    }
    const carte = L.map(idConteneur, { worldCopyJump: true }).setView(vue, 2);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '© OpenStreetMap',
        maxZoom: 10
    }).addTo(carte);
    cartes[idConteneur] = carte;
    return carte;
}

/* Rayon proportionnel a la RACINE du trafic : c'est l'AIRE du disque que
   l'oeil compare, pas son rayon. Un rayon proportionnel au volume
   exagererait massivement les plus gros hubs. */
function rayon(valeur, maximum) {
    return 3 + 14 * Math.sqrt(valeur / maximum);
}

function teinte(valeur, maximum) {
    const position = Math.sqrt(valeur / maximum);
    const index = Math.min(RAMPE_BLEUE.length - 1,
                           Math.floor(position * RAMPE_BLEUE.length));
    return RAMPE_BLEUE[index];
}

const Cartes = {

    /* Arcs origine->destination : dessines AVANT les cercles d'aeroports
       (appel a faire dans cet ordre cote dashboard) pour que les cercles
       restent visibles par-dessus les lignes. */
    routes(routes) {
        const carte = creerCarte('carte-monde', [25, 10]);
        if (carte.coucheRoutes) {
            carte.removeLayer(carte.coucheRoutes);
        }
        const maximum = Math.max(...routes.map((r) => r.nb_flights), 1);
        const groupe = L.layerGroup();

        routes.forEach((r) => {
            L.polyline(
                [[r.dep_lat, r.dep_lon], [r.arr_lat, r.arr_lon]],
                {
                    color: couleur('serie-2'),
                    weight: 1 + 3 * (r.nb_flights / maximum),
                    opacity: 0.35
                }
            )
            .bindTooltip(`${r.dep_airport} → ${r.arr_airport} : ${nombreFr(r.nb_flights)} vols`)
            .addTo(groupe);
        });

        groupe.addTo(carte);
        carte.coucheRoutes = groupe;
    },

    monde(aeroports) {
        const carte = creerCarte('carte-monde', [25, 10]);
        if (carte.coucheAeroports) {
            carte.removeLayer(carte.coucheAeroports);
        }
        const maximum = Math.max(...aeroports.map((a) => a.nb_total), 1);
        const groupe = L.layerGroup();

        aeroports.forEach((a) => {
            L.circleMarker([a.latitude, a.longitude], {
                radius: rayon(a.nb_total, maximum),
                fillColor: teinte(a.nb_total, maximum),
                color: '#ffffff',       // anneau de 2 px : separe les cercles qui se chevauchent
                weight: 2,
                fillOpacity: 0.85
            })
            .bindTooltip(
                `<strong>${a.name}</strong><br>${a.iso_country} — `
                + `${nombreFr(a.nb_total)} mouvements`,
                { direction: 'top' }
            )
            .addTo(groupe);
        });

        groupe.addTo(carte);
        carte.coucheAeroports = groupe;
        setTimeout(() => carte.invalidateSize(), 50);
    },

    live(avions) {
        const carte = creerCarte('carte-live', [25, 10]);
        if (carte.coucheAvions) {
            carte.removeLayer(carte.coucheAvions);
        }
        const groupe = L.layerGroup();

        avions.forEach((avion) => {
            L.circleMarker([avion.latitude, avion.longitude], {
                radius: 2,
                fillColor: couleur('serie-1'),
                color: couleur('serie-1'),
                weight: 0,
                fillOpacity: 0.7
            })
            .bindTooltip(
                `${avion.callsign || avion.icao24} — ${avion.pays}<br>`
                + `${avion.altitude ? Math.round(avion.altitude) + ' m' : 'au sol'}`,
                { direction: 'top' }
            )
            .addTo(groupe);
        });

        groupe.addTo(carte);
        carte.coucheAvions = groupe;
        setTimeout(() => carte.invalidateSize(), 50);
    }
};
