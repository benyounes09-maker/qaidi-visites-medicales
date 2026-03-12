"""
modules/dimensionnement/calcul.py
Calcul dimensionnement depuis DataStore. Zéro hardcode.
"""
import math
from core.config import NIVEAUX_C, POTENTIELS
from core.logger import log


def calculer(store, params):
    pct_a_2v     = params['pct_a_2v'] / 100
    pct_c        = params['pct_c'] / 100
    tg           = params.get('taux_global', 1.0)
    nb_semaines  = params['nb_semaines']
    jours_semaine= params.get('jours_semaine', 5)
    visites_jour = params['visites_jour']
    capacite     = visites_jour * nb_semaines * jours_semaine  # ex: 12×6×5=360
    gammes       = params['gammes']
    spec_pct     = params.get('spec_pct', {s: 1.0 for s in store.specialites})
    exclus       = params.get('structures_exclues', set())

    specs_cibles = set()
    for g in gammes:
        specs_cibles |= g['specs']

    # Utiliser uniquement les structures exclues par l'utilisateur (depuis Tkinter)
    data = store.agreger(specs_filtre=specs_cibles, structures_exclues=exclus)

    def visites_g(dsm_data, specs, pc):
        t = 0
        for spec in specs:
            sp = spec_pct.get(spec, 1.0) * tg
            # A visité 1x ou 2x selon pct_a_2v
            nb_a = dsm_data['A'].get(spec, 0) * sp
            t += nb_a * (1 + pct_a_2v)   # (1-pct)*1v + pct*2v = 1 + pct_a_2v
            t += dsm_data['Ad'].get(spec, 0) * sp
            t += dsm_data['B'].get(spec, 0)  * sp
            t += dsm_data['C'].get(spec, 0)  * pc * sp
        return t

    def med_vis(dsm_data, specs, pc):
        t = 0
        for spec in specs:
            sp = spec_pct.get(spec, 1.0) * tg
            t += dsm_data['A'].get(spec, 0)  * sp
            t += dsm_data['Ad'].get(spec, 0) * sp
            t += dsm_data['B'].get(spec, 0)  * sp
            t += dsm_data['C'].get(spec, 0)  * pc * sp
        return t

    def med_tot(dsm_data, specs):
        return sum(dsm_data.get(p, {}).get(s, 0) for s in specs for p in POTENTIELS)

    results = {}
    for dsm in store.dsms:
        dd = data.get(dsm, {p: {} for p in POTENTIELS})

        gammes_r = []
        t_exact = t_ceil = 0
        for g in gammes:
            v = visites_g(dd, g['specs'], pct_c)
            d = v / capacite if capacite else 0
            gammes_r.append({'nom': g['nom'], 'visites': round(v),
                             'del_exact': round(d, 2), 'del_ceil': math.ceil(d)})
            t_exact += d
            t_ceil  += math.ceil(d)

        mt   = med_tot(dd, specs_cibles)
        mv   = med_vis(dd, specs_cibles, pct_c)
        taux = (mv / mt * 100) if mt > 0 else 0

        pot_data = {p: sum(dd.get(p, {}).get(s, 0) for s in specs_cibles) for p in POTENTIELS}

        # Scénarios C
        scenarios = {}
        for niv in NIVEAUX_C:
            p  = niv / 100
            sg = []
            st = 0
            for g in gammes:
                va = visites_g(dd, g['specs'], p)
                da = math.ceil(va / capacite) if capacite else 0
                sg.append({'nom': g['nom'], 'del_ceil': da})
                st += da
            mvi = med_vis(dd, specs_cibles, p)
            t   = (mvi / mt * 100) if mt > 0 else 0
            scenarios[niv] = {'gammes': sg, 'total': st, 'taux': round(t, 1),
                              'med_visites': mvi, 'med_total': mt}

        results[dsm] = {
            'gammes':          gammes_r,
            'total_exact':     t_exact,
            'total_ceil':      t_ceil,
            'taux_couverture': round(taux, 1),
            'med_visites':     mv,
            'med_total':       mt,
            'potentiel':       pot_data,
            'scenarios':       scenarios,
            'gammes_def':      gammes,
        }

    # Stocker infos utiles pour Tournée
    for dsm in results:
        results[dsm]['capacite']      = capacite
        results[dsm]['visites_jour']  = visites_jour
        results[dsm]['nb_semaines']   = nb_semaines
        results[dsm]['jours_semaine'] = jours_semaine
        results[dsm]['gammes_def']    = gammes

    store.results_dim = results

    total_del = sum(r['total_ceil'] for r in results.values())
    log.info(
        f"Dimensionnement OK — {len(results)} DSM(s) | "
        f"{total_del} délégués au total | "
        f"capacite={capacite} visites/délégué"
    )
    return results
