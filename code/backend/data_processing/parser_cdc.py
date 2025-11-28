import pandas as pd
import openpyxl
import re
import json

def extract_cdc_tests(file_path):
    # Charger le style avec openpyxl
    wb = openpyxl.load_workbook(file_path, data_only=True)
    ws = wb["BWC"]

    # Charger aussi le contenu avec pandas
    df = pd.read_excel(file_path, sheet_name="BWC", header=None)

    result = {}
    current_test = None

    for i, row in df.iterrows():
        row_values = row.dropna().astype(str).tolist()

        #  Détection du nom du test
        if row_values and "Test" in row_values[0]:
            match = re.search(r'(Test.*)', row_values[0])
            if match:
                current_test = match.group(1).strip()
                result[current_test] = {"measures": {}}
            continue

        # Vérification si la cellule mesure est en gras
        cell = ws.cell(row=i+1, column=1)  # +1 car openpyxl indexe depuis 1
        if cell.font and cell.font.bold:
            continue  #  Ignore si texte en gras

        #  Ajout des mesures
        if current_test and isinstance(row[0], str) and row[0].strip() not in ["", "Activation driver BT"]:
            measure_name = row[0].strip()

            #  Ignorer titres de section et autres
            if not measure_name:
                continue
            if re.match(r"^\[.*\]$", measure_name):
                continue
            if measure_name.lower().startswith("activation driver"):
                continue
            if measure_name.lower().startswith("test "):
                continue

            try:
                min_val = row[3]
                max_val = row[4]
                unit = row[5]
            except IndexError:
                min_val = max_val = unit = None

            result[current_test]["measures"][measure_name] = {
                "min": float(min_val) if pd.notna(min_val) else None,
                "max": float(max_val) if pd.notna(max_val) else None,
                "unit": str(unit) if pd.notna(unit) else None
            }

    return result
#data=extract_cdc_tests("C:/Users/ASUS/OneDrive/Bureau/Nouveau dossier/CDC.xlsx")
#print(json.dumps(data, indent=4, ensure_ascii=False, sort_keys=True))
