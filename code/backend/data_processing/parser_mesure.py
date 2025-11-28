import xlrd
import json
from backend.data_processing.parser_cdc import extract_cdc_tests  # ta fonction déjà existante

def get_synonymes_from_cdc(cdc_file_path, mapping_file_path):
    # Extrait les tests du CDC puis retourne la liste des synonymes correspondants dans le mapping JSON
    cdc_tests = extract_cdc_tests(cdc_file_path)
    with open(mapping_file_path, "r", encoding="utf-8") as f:
        mapping = json.load(f)
    test_name_mapping = mapping.get("test_name_mapping", {})

    synonymes = []
    for test in cdc_tests.keys():
        synonyme = test_name_mapping.get(test)
        if synonyme:
            if isinstance(synonyme, list):
                synonymes.extend(synonyme)
            else:
                synonymes.append(synonyme)
    return synonymes



def extraire_mesures_formatees(fichier_xls, measurements_cibles, mapping):
    workbook = xlrd.open_workbook(fichier_xls)
    resultat_global = {}

    for measurement_cible in measurements_cibles:
        descs_bruts = mapping["measurement_mapping"].get(measurement_cible, {}).values()

        # Aplatir les valeurs (liste ou chaîne)
        descs_attendus = []
        for v in descs_bruts:
            if isinstance(v, list):
                descs_attendus.extend(v)
            elif isinstance(v, str) and v.strip() != "":
                descs_attendus.append(v.strip())

        # Supprimer les doublons
        descs_attendus = list(dict.fromkeys(descs_attendus))
        resultat_test = {}

        for sheet in workbook.sheets():
            row = 0
            current_bloc_nom = None

            while row < sheet.nrows:
                ligne = [str(cell).strip() for cell in sheet.row_values(row)]

                if any(mot.startswith("TEST_") for mot in ligne if isinstance(mot, str)):
                    current_bloc_nom = next((mot for mot in ligne if mot.startswith("TEST_")), f"Bloc_{row+1}")
                    row += 1
                    continue

                if "Measurement" in ligne and "Desc" in ligne and "Valeur" in ligne:
                    header_map = {val: idx for idx, val in enumerate(ligne)}
                    row += 1

                    while row < sheet.nrows:
                        data_row = sheet.row_values(row)
                        if all(str(cell).strip() == "" for cell in data_row):
                            break

                        if "Measurement" in header_map:
                            val_mesure = str(data_row[header_map["Measurement"]]).strip()
                            if measurement_cible.replace(" ", "") in val_mesure.replace(" ", ""):
                                def lire(nom_col):
                                    idx = header_map.get(nom_col)
                                    if idx is not None and idx < len(data_row):
                                        try:
                                            return float(data_row[idx])
                                        except:
                                            return str(data_row[idx]).strip()
                                    return None

                                val_desc = str(lire("Desc")).strip()
                                if val_desc in descs_attendus:
                                    #print(f"✅ Mesure '{val_desc}' trouvée dans {sheet.name}")
                                    resultat_test[val_desc] = {
                                        "Valeur": lire("Valeur"),
                                        "High Limit": lire("High Limit"),
                                        "Low Limit": lire("Low Limit")
                                    }
                        row += 1
                else:
                    row += 1

        if resultat_test:
            resultat_global[measurement_cible] = resultat_test

     
    if resultat_global:
        print("\n✅ Résultats extraits :")
        print(json.dumps(resultat_global, indent=4, ensure_ascii=False))
    else:
        print("❌ Aucune mesure trouvée.")
  
    return resultat_global


