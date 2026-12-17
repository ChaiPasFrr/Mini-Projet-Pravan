'use strict';

/* Orchestration du tableau de bord : navigation par onglets, chargement
   des donnees a la demande, formulaire d'annotations.

   Chaque onglet charge ses donnees au PREMIER affichage seulement : inutile
   de rappeler le serveur a chaque aller-retour entre deux onglets. */

const dejaCharge = {};
let minuterieLive = null;

function tuile(libelle, valeur) {
    return `<div class="tuile"><span class="valeur">${valeur}</span>`
         + `<span class="libelle">${libelle}</span></div>`;
}

function afficherErreur(idConteneur, erreur) {
    document.getElementById(idConteneur).innerHTML =
        `<p class="erreur">Impossible de charger les données : ${erreur.message}</p>`;
}

/* ---- Onglet : vue d'ensemble ---- */
async function chargerApercu() {
    try {
        const vue = await API.get('/api/stats/overview');
        document.getElementById('tuiles').innerHTML = [
            tuile('vols collectés', nombreFr(vue.nb_vols)),
            tuile('vols exploitables', nombreFr(vue.nb_vols_valides)),
            tuile('aéroports actifs', nombreFr(vue.nb_aeroports)),
            tuile('pays reliés', nombreFr(vue.nb_pays)),
            tuile('liaisons distinctes', nombreFr(vue.nb_routes)),
            tuile('taux de rejet', `${vue.taux_rejet} %`)
        ].join('');

        const top = await API.get('/api/stats/top-airports?limit=20');
        Graphiques.top20(top);

        const routes = await API.get('/api/routes?limit=150');
        Cartes.routes(routes);

        const pourCarte = await API.get('/api/stats/top-airports?limit=200');
        Cartes.monde(pourCarte);
    } catch (erreur) {
        afficherErreur('tuiles', erreur);
    }
}

/* ---- Onglet : H1 ---- */
async function chargerH1() {
    try {
        const h1 = await API.get('/api/stats/concentration');
        Graphiques.lorenz(h1);
        Graphiques.zipf(h1);

        const verdict = document.getElementById('verdict-h1');
        verdict.className = `verdict ${h1.validee ? 'validee' : 'refutee'}`;
        verdict.innerHTML =
            `Indice de Gini <strong>${h1.gini}</strong>. Les 10 % d'aéroports les plus `
            + `actifs concentrent <strong>${(h1.part_top_10pct * 100).toFixed(1)} %</strong> `
            + `du trafic. Pente de Zipf <strong>${h1.zipf.pente.toFixed(2)}</strong> `
            + `(R² = ${h1.zipf.r2.toFixed(3)}). `
            + `Hypothèse <strong>${h1.validee ? 'validée' : 'non validée'}</strong>.`;

        document.getElementById('table-h1').innerHTML = construireTable(
            [
                { cle: 'rang', titre: 'Rang', nombre: true },
                { cle: 'nom', titre: 'Aéroport' },
                { cle: 'pays', titre: 'Pays' },
                { cle: 'nb', titre: 'Mouvements', nombre: true }
            ],
            h1.top20.map((a, index) => ({
                rang: index + 1, nom: a.nom, pays: a.pays, nb: nombreFr(a.nb)
            }))
        );
    } catch (erreur) {
        afficherErreur('verdict-h1', erreur);
    }
}

/* ---- Onglet : H2 ---- */
async function chargerH2() {
    try {
        const utc = await API.get('/api/stats/hourly?mode=utc');
        const local = await API.get('/api/stats/hourly?mode=local');
        Graphiques.horaire({ utc: utc.effectifs, local: local.effectifs });

        const comparaison = local.comparaison;
        const verdict = document.getElementById('verdict-h2');
        verdict.className = `verdict ${comparaison.validee ? 'validee' : 'refutee'}`;
        verdict.innerHTML =
            `Contraste de la distribution horaire : <strong>${comparaison.cv_utc}</strong> `
            + `en temps universel contre <strong>${comparaison.cv_local}</strong> en heure `
            + `locale, soit un gain de <strong>×${comparaison.gain_contraste}</strong>. `
            + `Hypothèse <strong>${comparaison.validee ? 'validée' : 'non validée'}</strong>.`;

        document.getElementById('table-h2').innerHTML = construireTable(
            [
                { cle: 'heure', titre: 'Heure' },
                { cle: 'utc', titre: 'Départs (UTC)', nombre: true },
                { cle: 'local', titre: 'Départs (heure locale)', nombre: true }
            ],
            utc.effectifs.map((valeur, heure) => ({
                heure: `${heure} h`,
                utc: nombreFr(valeur),
                local: nombreFr(local.effectifs[heure])
            }))
        );
    } catch (erreur) {
        afficherErreur('verdict-h2', erreur);
    }
}

/* ---- Onglet : H3 ---- */
async function chargerH3() {
    try {
        const h3 = await API.get('/api/stats/gravity');
        Graphiques.gravite(h3);

        document.getElementById('coefficients').innerHTML = [
            tuile('a — PIB d\'origine', h3.a.toFixed(3)),
            tuile('b — PIB de destination', h3.b.toFixed(3)),
            tuile('c — frein de la distance', h3.c.toFixed(3)),
            tuile('R² — variance expliquée', h3.r2.toFixed(3)),
            tuile('paires de pays', nombreFr(h3.nb_observations))
        ].join('');

        const verdict = document.getElementById('verdict-h3');
        verdict.className = `verdict ${h3.validee ? 'validee' : 'refutee'}`;
        verdict.innerHTML = h3.validee
            ? `Le modèle explique <strong>${(h3.r2 * 100).toFixed(1)} %</strong> de la `
              + `variance. Doubler la distance divise le trafic par `
              + `<strong>${Math.pow(2, h3.c).toFixed(2)}</strong>. Hypothèse validée.`
            : `Le modèle n'explique que <strong>${(h3.r2 * 100).toFixed(1)} %</strong> de `
              + `la variance : hypothèse non validée sur ces données. `
              + `Un résultat négatif reste un résultat.`;
    } catch (erreur) {
        afficherErreur('verdict-h3', erreur);
    }
}

/* ---- Onglet : temps réel ---- */
async function rafraichirLive() {
    try {
        const donnees = await API.get('/api/live');
        Cartes.live(donnees.avions);
        document.getElementById('info-live').textContent =
            `${nombreFr(donnees.avions.length)} avions localisés — `
            + `dernière mise à jour à ${new Date().toLocaleTimeString('fr-FR')}`;
    } catch (erreur) {
        document.getElementById('info-live').innerHTML =
            `<span class="erreur">Flux temps réel indisponible : ${erreur.message}</span>`;
    }
}

function demarrerLive() {
    rafraichirLive();
    // On ne rafraichit que pendant que l'onglet est visible :
    // inutile de solliciter OpenSky quand personne ne regarde la carte.
    minuterieLive = setInterval(rafraichirLive, 10000);
}

function arreterLive() {
    if (minuterieLive) {
        clearInterval(minuterieLive);
        minuterieLive = null;
    }
}

/* ---- Onglet : méthodologie ---- */
async function chargerMethodo() {
    try {
        const vue = await API.get('/api/stats/overview');
        document.getElementById('qualite').innerHTML = [
            tuile('vols bruts collectés', nombreFr(vue.nb_vols)),
            tuile('vols retenus', nombreFr(vue.nb_vols_valides)),
            tuile('taux de rejet', `${vue.taux_rejet} %`),
            tuile('période couverte', `${vue.periode_debut} → ${vue.periode_fin}`)
        ].join('');

        document.getElementById('table-motifs-rejet').innerHTML = construireTable(
            [
                { cle: 'motif', titre: 'Motif de rejet' },
                { cle: 'nb', titre: 'Nombre de vols', nombre: true }
            ],
            vue.motifs_rejet.map((m) => ({
                motif: m.reject_reason,
                nb: nombreFr(m.n)
            }))
        );

        const journal = await API.get('/api/collect-log?limit=100');
        document.getElementById('journal').innerHTML = construireTable(
            [
                { cle: 'source', titre: 'Source' },
                { cle: 'fenetre', titre: 'Fenêtre' },
                { cle: 'nb_rows', titre: 'Lignes', nombre: true },
                { cle: 'status', titre: 'État' },
                { cle: 'collected_at', titre: 'Horodatage' }
            ],
            journal.map((l) => ({
                source: l.source,
                fenetre: l.window_begin ? `${l.window_begin} → ${l.window_end}` : '—',
                nb_rows: nombreFr(l.nb_rows),
                status: l.status,
                collected_at: l.collected_at
            }))
        );

        const validation = await API.get('/api/stats/validation');
        const verdictValidation = document.getElementById('verdict-validation');
        verdictValidation.className =
            `verdict ${validation.correlation_rangs > 0.4 ? 'validee' : 'refutee'}`;
        verdictValidation.innerHTML =
            `Notre classement, reconstruit à partir des vols observés, est comparé au `
            + `classement officiel du trafic passagers (source : Wikipedia). `
            + `Corrélation des rangs sur ${validation.nb_aeroports_compares} aéroports : `
            + `<strong>${validation.correlation_rangs}</strong> `
            + `(${validation.interpretation}).`;

        document.getElementById('table-validation').innerHTML = construireTable(
            [
                { cle: 'name', titre: 'Aéroport' },
                { cle: 'rang_observe', titre: 'Rang observé', nombre: true },
                { cle: 'rang_officiel', titre: 'Rang officiel', nombre: true },
                { cle: 'passagers', titre: 'Passagers/an', nombre: true }
            ],
            validation.comparaison.map((l) => ({
                name: l.name,
                rang_observe: l.rang_observe,
                rang_officiel: l.rang_officiel,
                passagers: nombreFr(l.passagers)
            }))
        );

        const compagnies = await API.get('/api/stats/top-airlines?limit=20');
        document.getElementById('table-compagnies').innerHTML = construireTable(
            [
                { cle: 'airline_prefix', titre: 'Code OACI' },
                { cle: 'nom', titre: 'Compagnie' },
                { cle: 'country', titre: 'Pays' },
                { cle: 'nb_vols', titre: 'Vols', nombre: true }
            ],
            compagnies.map((c) => ({
                airline_prefix: c.airline_prefix,
                nom: c.nom,
                country: c.country || '—',
                nb_vols: nombreFr(c.nb_vols)
            }))
        );
    } catch (erreur) {
        afficherErreur('qualite', erreur);
    }
}

/* ---- Onglet : annotations (CRUD) ---- */
async function chargerAnnotations() {
    try {
        const annotations = await API.get('/api/annotations');
        const conteneur = document.getElementById('liste-annotations');

        if (annotations.length === 0) {
            conteneur.innerHTML = '<p class="sous-titre">Aucune annotation pour le moment.</p>';
            return;
        }

        conteneur.innerHTML =
            '<table><thead><tr><th>Portée</th><th>Cible</th><th>Période</th>'
            + '<th>Auteur</th><th>Observation</th><th></th></tr></thead><tbody>'
            + annotations.map((a) => `
                <tr>
                    <td>${echapper(a.scope)}</td>
                    <td>${echapper(a.target || '—')}</td>
                    <td>${echapper(a.date_debut || '—')} → ${echapper(a.date_fin || '—')}</td>
                    <td>${echapper(a.auteur)}</td>
                    <td>${echapper(a.texte)}</td>
                    <td>
                        <button class="bouton-discret" data-modifier="${a.id}">Modifier</button>
                        <button class="bouton-discret" data-supprimer="${a.id}">Supprimer</button>
                    </td>
                </tr>`).join('')
            + '</tbody></table>';

        conteneur.querySelectorAll('[data-supprimer]').forEach((bouton) => {
            bouton.onclick = async () => {
                if (window.confirm('Supprimer cette annotation ?')) {
                    await API.delete(`/api/annotations/${bouton.dataset.supprimer}`);
                    chargerAnnotations();
                }
            };
        });

        conteneur.querySelectorAll('[data-modifier]').forEach((bouton) => {
            bouton.onclick = () => {
                const a = annotations.find(
                    (x) => String(x.id) === bouton.dataset.modifier);
                document.getElementById('annotation-id').value = a.id;
                document.getElementById('annotation-scope').value = a.scope;
                document.getElementById('annotation-target').value = a.target || '';
                document.getElementById('annotation-debut').value = a.date_debut || '';
                document.getElementById('annotation-fin').value = a.date_fin || '';
                document.getElementById('annotation-auteur').value = a.auteur || '';
                document.getElementById('annotation-texte').value = a.texte;
                document.getElementById('btn-annuler').hidden = false;
                document.getElementById('btn-enregistrer').textContent = 'Mettre à jour';
            };
        });
    } catch (erreur) {
        afficherErreur('liste-annotations', erreur);
    }
}

function reinitialiserFormulaire() {
    document.getElementById('form-annotation').reset();
    document.getElementById('annotation-id').value = '';
    document.getElementById('btn-annuler').hidden = true;
    document.getElementById('btn-enregistrer').textContent = 'Enregistrer';
}

async function soumettreAnnotation(evenement) {
    evenement.preventDefault();
    const donnees = {
        scope: document.getElementById('annotation-scope').value,
        target: document.getElementById('annotation-target').value,
        date_debut: document.getElementById('annotation-debut').value,
        date_fin: document.getElementById('annotation-fin').value,
        auteur: document.getElementById('annotation-auteur').value,
        texte: document.getElementById('annotation-texte').value
    };
    const identifiant = document.getElementById('annotation-id').value;

    try {
        if (identifiant) {
            await API.put(`/api/annotations/${identifiant}`, donnees);
        } else {
            await API.post('/api/annotations', donnees);
        }
        reinitialiserFormulaire();
        chargerAnnotations();
    } catch (erreur) {
        window.alert(`Enregistrement impossible : ${erreur.message}`);
    }
}

/* ---- Navigation ---- */
const chargeurs = {
    apercu: chargerApercu,
    h1: chargerH1,
    h2: chargerH2,
    h3: chargerH3,
    live: demarrerLive,
    methodo: chargerMethodo,
    annotations: chargerAnnotations
};

const Dashboard = {
    afficherOnglet(nom) {
        document.querySelectorAll('.onglet').forEach((bouton) => {
            bouton.classList.toggle('actif', bouton.dataset.onglet === nom);
        });
        document.querySelectorAll('.panneau').forEach((panneau) => {
            panneau.classList.toggle('actif', panneau.id === `panneau-${nom}`);
        });

        if (nom !== 'live') {
            arreterLive();
        }
        // Les annotations et le temps reel se rechargent a chaque visite
        // (leur contenu change) ; les analyses sont figees, donc chargees une fois.
        if (!dejaCharge[nom] || nom === 'live' || nom === 'annotations') {
            dejaCharge[nom] = true;
            chargeurs[nom]();
        }
    }
};

function initialiser() {
    document.querySelectorAll('.onglet').forEach((bouton) => {
        bouton.onclick = () => Dashboard.afficherOnglet(bouton.dataset.onglet);
    });

    document.querySelectorAll('.bascule-table').forEach((bouton) => {
        bouton.onclick = () => {
            const cible = document.getElementById(bouton.dataset.cible);
            cible.hidden = !cible.hidden;
            bouton.textContent = cible.hidden ? 'Afficher les données'
                                              : 'Masquer les données';
        };
    });

    document.getElementById('form-annotation').onsubmit = soumettreAnnotation;
    document.getElementById('btn-annuler').onclick = reinitialiserFormulaire;

    document.getElementById('bascule-theme').onclick = () => {
        const sombre = document.documentElement.dataset.theme === 'dark';
        document.documentElement.dataset.theme = sombre ? 'light' : 'dark';
        document.getElementById('bascule-theme').textContent =
            sombre ? 'Mode sombre' : 'Mode clair';
        // Les graphiques lisent leurs couleurs dans le CSS : il faut les
        // reconstruire pour qu'ils adoptent les couleurs du nouveau theme.
        Object.keys(dejaCharge).forEach((nom) => { dejaCharge[nom] = false; });
        Dashboard.afficherOnglet(
            document.querySelector('.onglet.actif').dataset.onglet);
    };

    Dashboard.afficherOnglet('apercu');
}

document.addEventListener('DOMContentLoaded', initialiser);
