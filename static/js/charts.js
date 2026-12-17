'use strict';

/* Graphiques du tableau de bord.

   Regles appliquees partout :
   - deux series au maximum, toujours bleu (serie-1) puis orange (serie-2)
   - une seule echelle par axe, jamais deux axes y
   - les droites de reference sont en gris pointille : ce sont des reperes,
     pas des series de donnees
   - legende des deux series, aucune pour une serie unique
   - grille discrete, marques fines, infobulles au survol partout
*/

const instances = {};

/* Detruit le graphique precedent attache a ce canevas.
   Sans cela, revenir sur un onglet empilerait des graphiques invisibles
   qui continueraient de repondre au survol. */
function remplacer(idCanevas, configuration) {
    if (instances[idCanevas]) {
        instances[idCanevas].destroy();
    }
    const contexte = document.getElementById(idCanevas).getContext('2d');
    instances[idCanevas] = new Chart(contexte, configuration);
    return instances[idCanevas];
}

/* Options communes : grille effacee, textes en couleur de texte,
   infobulle active au survol. */
function optionsCommunes(options = {}) {
    const texte = couleur('text-secondary');
    const grille = couleur('grille');
    return {
        responsive: true,
        maintainAspectRatio: false,
        interaction: { mode: 'nearest', intersect: false },
        plugins: {
            legend: {
                display: options.legende === true,
                position: 'top',
                align: 'end',
                labels: { color: texte, boxWidth: 12, usePointStyle: true }
            },
            tooltip: { callbacks: options.tooltip || {} }
        },
        scales: {
            x: {
                title: { display: !!options.titreX, text: options.titreX, color: texte },
                ticks: { color: texte },
                grid: { color: grille, drawTicks: false },
                border: { display: false }
            },
            y: {
                title: { display: !!options.titreY, text: options.titreY, color: texte },
                ticks: { color: texte },
                grid: { color: grille, drawTicks: false },
                border: { display: false }
            }
        }
    };
}

const Graphiques = {

    /* Les 20 aeroports les plus actifs : barres horizontales, serie unique.
       Les barres horizontales laissent la place d'ecrire les noms d'aeroports
       en entier, ce que des barres verticales obligeraient a incliner. */
    top20(donnees) {
        remplacer('graphe-top20', {
            type: 'bar',
            data: {
                labels: donnees.map((a) => a.iata_code || a.airport_ident),
                datasets: [{
                    data: donnees.map((a) => a.nb_total),
                    backgroundColor: couleur('serie-1'),
                    borderRadius: 4,
                    borderSkipped: 'start',
                    barPercentage: 0.8
                }]
            },
            options: Object.assign(optionsCommunes({
                titreX: 'Mouvements (départs + arrivées)',
                tooltip: {
                    title: (items) => donnees[items[0].dataIndex].name,
                    label: (item) => `${nombreFr(item.raw)} mouvements`
                }
            }), { indexAxis: 'y' })
        });
    },

    /* Courbe de Lorenz. La diagonale d'egalite parfaite est un REPERE
       (gris pointille), pas une serie : l'ecart entre les deux est
       exactement ce que mesure l'indice de Gini. */
    lorenz(h1) {
        remplacer('graphe-lorenz', {
            type: 'line',
            data: {
                datasets: [
                    {
                        label: 'Répartition observée',
                        data: h1.lorenz,
                        borderColor: couleur('serie-1'),
                        borderWidth: 2,
                        pointRadius: 0,
                        fill: false,
                        tension: 0
                    },
                    {
                        label: 'Égalité parfaite',
                        data: [{ x: 0, y: 0 }, { x: 1, y: 1 }],
                        borderColor: couleur('grille'),
                        borderWidth: 2,
                        borderDash: [5, 5],
                        pointRadius: 0,
                        fill: false
                    }
                ]
            },
            options: optionsCommunes({
                legende: true,
                titreX: "Part cumulée des aéroports",
                titreY: 'Part cumulée des vols',
                tooltip: {
                    label: (item) =>
                        `${(item.parsed.x * 100).toFixed(0)} % des aéroports `
                        + `→ ${(item.parsed.y * 100).toFixed(1)} % des vols`
                }
            })
        });
    },

    /* Rang contre frequence en echelles logarithmiques.
       Une loi de puissance s'y lit comme une droite : c'est tout l'interet
       du passage au logarithme. */
    zipf(h1) {
        const points = h1.zipf.points.map((p) => ({ x: p.rang, y: p.nb }));
        const premier = points[0] ? points[0].x : 1;
        const dernier = points.length ? points[points.length - 1].x : 1;
        const ajustee = [premier, dernier].map((rang) => ({
            x: rang,
            y: Math.exp(h1.zipf.ordonnee + h1.zipf.pente * Math.log(rang))
        }));

        remplacer('graphe-zipf', {
            type: 'scatter',
            data: {
                datasets: [
                    {
                        label: 'Aéroports',
                        data: points,
                        backgroundColor: couleur('serie-1'),
                        pointRadius: 4
                    },
                    {
                        label: `Ajustement (pente ${h1.zipf.pente.toFixed(2)})`,
                        data: ajustee,
                        type: 'line',
                        borderColor: couleur('serie-2'),
                        borderWidth: 2,
                        pointRadius: 0
                    }
                ]
            },
            options: Object.assign(optionsCommunes({
                legende: true,
                titreX: 'Rang (log)',
                titreY: 'Nombre de vols (log)',
                tooltip: {
                    label: (item) => `rang ${item.parsed.x} : ${nombreFr(item.parsed.y)} vols`
                }
            }), {
                scales: {
                    x: { type: 'logarithmic', title: { display: true, text: 'Rang (log)',
                         color: couleur('text-secondary') },
                         ticks: { color: couleur('text-secondary') },
                         grid: { color: couleur('grille') }, border: { display: false } },
                    y: { type: 'logarithmic', title: { display: true,
                         text: 'Nombre de vols (log)', color: couleur('text-secondary') },
                         ticks: { color: couleur('text-secondary') },
                         grid: { color: couleur('grille') }, border: { display: false } }
                }
            })
        });
    },

    /* Les deux distributions horaires sur UN SEUL axe y : elles comptent
       la meme chose (des departs), donc elles sont directement comparables.
       C'est precisement la superposition qui rend l'hypothese lisible. */
    horaire(h2) {
        remplacer('graphe-horaire', {
            type: 'line',
            data: {
                labels: Array.from({ length: 24 }, (_, h) => `${h} h`),
                datasets: [
                    {
                        label: 'Heure UTC',
                        data: h2.utc,
                        borderColor: couleur('serie-1'),
                        borderWidth: 2,
                        pointRadius: 0,
                        tension: 0.3,
                        fill: false
                    },
                    {
                        label: 'Heure locale',
                        data: h2.local,
                        borderColor: couleur('serie-2'),
                        borderWidth: 2,
                        pointRadius: 0,
                        tension: 0.3,
                        fill: false
                    }
                ]
            },
            options: optionsCommunes({
                legende: true,
                titreX: 'Heure de départ',
                titreY: 'Nombre de départs',
                tooltip: { label: (item) => `${item.dataset.label} : ${nombreFr(item.raw)}` }
            })
        });
    },

    /* Nuage observe contre predit. La droite y = x est un REPERE :
       un point qui tombe dessus est parfaitement predit par le modele.
       La dispersion autour de cette droite, c'est le R2 rendu visible. */
    gravite(h3) {
        const points = h3.points.map((p) => ({ x: p.predit, y: p.observe,
                                               origine: p.origine, destination: p.destination }));
        const valeurs = points.flatMap((p) => [p.x, p.y]);
        const minimum = Math.min(...valeurs);
        const maximum = Math.max(...valeurs);

        remplacer('graphe-gravite', {
            type: 'scatter',
            data: {
                datasets: [
                    {
                        label: 'Paires de pays',
                        data: points,
                        backgroundColor: couleur('serie-1'),
                        pointRadius: 4
                    },
                    {
                        label: 'Prédiction parfaite',
                        data: [{ x: minimum, y: minimum }, { x: maximum, y: maximum }],
                        type: 'line',
                        borderColor: couleur('grille'),
                        borderWidth: 2,
                        borderDash: [5, 5],
                        pointRadius: 0
                    }
                ]
            },
            options: optionsCommunes({
                legende: true,
                titreX: 'log(vols) prédit par le modèle',
                titreY: 'log(vols) observé',
                tooltip: {
                    label: (item) => {
                        const p = points[item.dataIndex];
                        const paire = p.origine ? `${p.origine} → ${p.destination}` : 'paire';
                        return `${paire} — observé ${p.y}, prédit ${p.x}`;
                    }
                }
            })
        });
    }
};
