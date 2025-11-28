from backend.data_processing.parser_cdc import extract_cdc_tests
from backend.data_processing.parser_mesure import extraire_mesures_formatees, get_synonymes_from_cdc
import json

def lancer_comparaison(file_cdc, file_mesure, fichier_mapping):
    

    with open(fichier_mapping, "r", encoding="utf-8") as f:
        mapping = json.load(f)

    cdc_data = extract_cdc_tests(file_cdc)
    synonymes = get_synonymes_from_cdc(file_cdc, fichier_mapping)
    mesures_data = extraire_mesures_formatees(file_mesure, synonymes, mapping)
    
    resultat = comparer_toutes_les_mesures(cdc_data, mesures_data, mapping)
    return resultat

def comparer_toutes_les_mesures(cdc_data, mesure_data, mapping):
    resultat = {}

    for test_cdc, infos_cdc in cdc_data.items():
        if test_cdc not in mapping["test_name_mapping"]:
            resultat[test_cdc] = {}
            for mesure_cdc, limites_cdc in infos_cdc.get("measures", {}).items():
                resultat[test_cdc][mesure_cdc] = {
                    "valeur": None,
                    "min attendu": limites_cdc.get("min"),
                    "max attendu": limites_cdc.get("max"),
                    "unit": (limites_cdc.get("unit") or "").strip(),
                    "statut": "test manquant du dictionnaire"
                }
            continue
            
        test_equivalents = mapping["test_name_mapping"].get(test_cdc)
         # Cas 1 : test_cdc non mappé dans mapping.json
        if not test_equivalents:
            resultat[test_cdc] = {}
            for mesure_cdc, limites_cdc in infos_cdc.get("measures", {}).items():
                resultat[test_cdc][mesure_cdc] = {
                    "valeur": None,
                    "min attendu": limites_cdc.get("min"),
                    "max attendu": limites_cdc.get("max"),
                    "unit": (limites_cdc.get("unit") or "").strip(),
                    "statut": "test non mappe"
                }
            continue
        # Cas test_equivalents simple ou liste
        if not isinstance(test_equivalents, list):
            # Cas simple (string) — résultat plat
            mesures_reelles = mesure_data.get(test_equivalents)
            if not mesures_reelles:
                resultat[test_cdc] = {}
                for mesure_cdc, limites_cdc in infos_cdc.get("measures", {}).items():
                    resultat[test_cdc][mesure_cdc] = {
                        "valeur": None,
                        "min attendu": limites_cdc.get("min"),
                        "max attendu": limites_cdc.get("max"),
                        "unit": (limites_cdc.get("unit") or "").strip(),
                        "statut": "test reel non trouvee"
                    }
                continue

            mesures_mapping = mapping["measurement_mapping"].get(test_equivalents, {})
            print(mesures_mapping,"\n")

            resultat[test_cdc] = {}

            for mesure_cdc, limites_cdc in infos_cdc["measures"].items():
                if mesure_cdc not in mesures_mapping:
                     resultat[test_cdc][mesure_cdc] = {
                        "valeur": None,
                        "min attendu": limites_cdc.get("min"),
                        "max attendu": limites_cdc.get("max"),
                        "unit": (limites_cdc.get("unit") or "").strip(),
                        "statut": "mesure manquante du dictionnaire"
                    }
                     continue
               
                equiv_mesure = mesures_mapping.get(mesure_cdc)
                if not equiv_mesure:
                    resultat[test_cdc][mesure_cdc] = {
                        "valeur": None,
                        "min attendu": limites_cdc.get("min"),
                        "max attendu": limites_cdc.get("max"),
                        "unit": (limites_cdc.get("unit") or "").strip(),
                        "statut": "mesure non mappee"
                    }
                    continue

                if not isinstance(equiv_mesure, list):
                    equiv_mesure = [equiv_mesure]

                valeur = None
                min_mesure = None
                max_mesure = None
                statut = "mesure reelle non trouvee"

                for nom_mesure in equiv_mesure:
                    mesure_reelle = mesures_reelles.get(nom_mesure)
                    if mesure_reelle:
                        valeur = mesure_reelle.get("Valeur")
                        min_mesure = mesure_reelle.get("Low Limit")
                        max_mesure = mesure_reelle.get("High Limit")
                        min_attendu = limites_cdc.get("min")
                        max_attendu = limites_cdc.get("max")
                        unite = (limites_cdc.get("unit") or "").strip()

                        if valeur is None or min_attendu is None or max_attendu is None:
                            statut = "Donnees manquantes"
                        else:
                            dans_intervalle = min_attendu <= valeur <= max_attendu
                            bornes_egales = (min_mesure == min_attendu) and (max_mesure == max_attendu)
                            statut = "ok" if (dans_intervalle and bornes_egales) else "Not ok"
                        break

                resultat[test_cdc][mesure_cdc] = {
                    "valeur": valeur,
                    "min attendu": min_attendu,
                    "min": min_mesure,
                    "max attendu": max_attendu,
                    "max": max_mesure,
                    "unit": unite,
                    "statut": statut
                }

        else:
            # Cas liste de tests réels → sous-dictionnaire par test réel
            resultat[test_cdc] = {}

            for test_eq in test_equivalents:
                mesures_reelles = mesure_data.get(test_eq)
                if not mesures_reelles:
                    resultat[test_cdc][test_eq] = {}
                    for mesure_cdc, limites_cdc in infos_cdc.get("measures", {}).items():
                        resultat[test_cdc][test_eq][mesure_cdc] = {
                            "valeur": None,
                            "min attendu": limites_cdc.get("min"),
                            "max attendu": limites_cdc.get("max"),
                            "unit": (limites_cdc.get("unit") or "").strip(),
                            "statut": "test reel non trouvee"
                        }
                    continue
        
                mesures_mapping = mapping["measurement_mapping"].get(test_eq, {})
                resultat[test_cdc][test_eq] = {}
                for mesure_cdc, limites_cdc in infos_cdc["measures"].items():
                    if mesure_cdc not in mesures_mapping:
                        resultat[test_cdc][test_eq][mesure_cdc] = {
                            "valeur": None,
                            "min attendu": limites_cdc.get("min"),
                            "max attendu": limites_cdc.get("max"),
                            "unit": (limites_cdc.get("unit") or "").strip(),
                            "statut": "mesure manquante du dictionnaire"
                        }
                        continue
 
                for mesure_cdc, limites_cdc in infos_cdc["measures"].items():
                    equiv_mesure = mesures_mapping.get(mesure_cdc)
                    if not equiv_mesure:
                        resultat[test_cdc][test_eq][mesure_cdc] = {
                            "valeur": None,
                            "min attendu": limites_cdc.get("min"),
                            "max attendu": limites_cdc.get("max"),
                            "unit": (limites_cdc.get("unit") or "").strip(),
                            "statut": "mesure non mappee"
                        }
                        continue

                    if not isinstance(equiv_mesure, list):
                        equiv_mesure = [equiv_mesure]

                    valeur = None
                    min_mesure = None
                    max_mesure = None
                    statut = "mesure reelle non trouvee"

                    for nom_mesure in equiv_mesure:
                        mesure_reelle = mesures_reelles.get(nom_mesure)
                        if mesure_reelle:
                            valeur = mesure_reelle.get("Valeur")
                            min_mesure = mesure_reelle.get("Low Limit")
                            max_mesure = mesure_reelle.get("High Limit")
                            min_attendu = limites_cdc.get("min")
                            max_attendu = limites_cdc.get("max")
                            unite = (limites_cdc.get("unit") or "").strip()

                            if valeur is None or min_attendu is None or max_attendu is None:
                                statut = "Donnees manquantes"
                            else:
                                dans_intervalle = min_attendu <= valeur <= max_attendu
                                bornes_egales = (min_mesure == min_attendu) and (max_mesure == max_attendu)
                                statut = "ok" if (dans_intervalle and bornes_egales) else "Not ok"
                            break

                    resultat[test_cdc][test_eq][mesure_cdc] = {
                        "valeur": valeur,
                        "min attendu": min_attendu,
                        "min": min_mesure,
                        "max attendu": max_attendu,
                        "max": max_mesure,
                        "unit": unite,
                        "statut": statut
                    }

    return resultat


