'use strict';

/* Couche d'appel aux services web REST.
   On utilise fetch plutot que XMLHttpRequest : c'est la meme technique AJAX,
   dans sa forme moderne, en nettement plus lisible. */

const API = {
    async get(chemin) {
        const reponse = await fetch(chemin);
        if (!reponse.ok) {
            throw new Error(`GET ${chemin} a echoue (HTTP ${reponse.status})`);
        }
        return reponse.json();
    },

    // Les trois methodes d'ecriture envoient un formulaire encode,
    // comme au TP8, ce que Flask lit dans request.form
    async post(chemin, donnees) {
        const reponse = await fetch(chemin, {
            method: 'POST',
            body: new URLSearchParams(donnees)
        });
        if (!reponse.ok) {
            throw new Error(`POST ${chemin} a echoue (HTTP ${reponse.status})`);
        }
        return reponse.json();
    },

    async put(chemin, donnees) {
        const reponse = await fetch(chemin, {
            method: 'PUT',
            body: new URLSearchParams(donnees)
        });
        if (!reponse.ok) {
            throw new Error(`PUT ${chemin} a echoue (HTTP ${reponse.status})`);
        }
        return reponse.json();
    },

    async delete(chemin) {
        const reponse = await fetch(chemin, { method: 'DELETE' });
        if (!reponse.ok && reponse.status !== 204) {
            throw new Error(`DELETE ${chemin} a echoue (HTTP ${reponse.status})`);
        }
        return true;
    }
};

/* Lit une couleur du systeme visuel depuis le CSS.
   Les graphiques suivent ainsi automatiquement le mode clair ou sombre,
   sans dupliquer les valeurs hexadecimales dans le JavaScript. */
function couleur(nom) {
    return getComputedStyle(document.body).getPropertyValue(`--${nom}`).trim();
}

/* Formate un entier a la francaise : 1234567 -> "1 234 567" */
function nombreFr(valeur) {
    return Number(valeur || 0).toLocaleString('fr-FR');
}

/* Echappe les caracteres HTML dangereux. A appliquer sur tout contenu
   provenant de l'utilisateur (annotations) ou d'une source externe
   (donnees scrapees) avant insertion dans le DOM via innerHTML. */
function echapper(texte) {
    const div = document.createElement('div');
    div.textContent = String(texte ?? '');
    return div.innerHTML;
}

/* Construit une table HTML, alternative accessible aux graphiques. */
function construireTable(colonnes, lignes) {
    const entetes = colonnes
        .map((c) => `<th class="${c.nombre ? 'nombre' : ''}">${c.titre}</th>`)
        .join('');
    const corps = lignes.map((ligne) => {
        const cellules = colonnes
            .map((c) => `<td class="${c.nombre ? 'nombre' : ''}">${echapper(ligne[c.cle] ?? '')}</td>`)
            .join('');
        return `<tr>${cellules}</tr>`;
    }).join('');
    return `<table><thead><tr>${entetes}</tr></thead><tbody>${corps}</tbody></table>`;
}
