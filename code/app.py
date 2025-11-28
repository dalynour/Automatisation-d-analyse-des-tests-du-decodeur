from flask import Flask, render_template, request,  send_file, jsonify, make_response
import os
from werkzeug.utils import secure_filename
import json
import io
import numpy as np
import matplotlib.pyplot as plt
from backend.data_processing.comparaison import lancer_comparaison
app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = './uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

MAPPING_PATH = "./code/backend/data_processing/mapping.json"
last_resultat = None
path_cdc = None
path_mesure = None
@app.route('/', methods=['GET', 'POST'])

def upload_and_analyze():
    resultat = None
    erreur = None
    global path_cdc, path_mesure

    if request.method == 'POST':
        f_cdc = request.files.get('cahier_charges')
        f_mesure = request.files.get('mesures')

        if not f_cdc or not f_mesure:
            erreur = "Merci d'uploader les deux fichiers."
        else:
            path_cdc = os.path.join(app.config['UPLOAD_FOLDER'], secure_filename(f_cdc.filename))
            path_mesure = os.path.join(app.config['UPLOAD_FOLDER'], secure_filename(f_mesure.filename))

            f_cdc.save(path_cdc)
            f_mesure.save(path_mesure)

            try:
                resultat = lancer_comparaison(path_cdc, path_mesure, MAPPING_PATH)
                global last_resultat
                last_resultat = resultat

            except Exception as e:
                erreur = f"Erreur lors du traitement : {e}"

            # Optionnel : nettoyer fichiers temporaires
            # os.remove(path_cdc)
            # os.remove(path_mesure)

    return render_template('index.html', data=resultat, erreur=erreur)

@app.route("/courbe_gaussienne")
def courbe_gaussienne():
    global last_resultat
    if not last_resultat:
        return "Aucune donnée disponible", 400

    test = request.args.get("test")
    subtest = request.args.get("subtest", "")
    mesure = request.args.get("mesure")

    valeurs = []
    labels = []

    test_data = last_resultat.get(test, {})

    def est_sous_test(v):
        return isinstance(v, dict) and v is not None and len(v) > 0 and isinstance(list(v.values())[0], dict) and "valeur" in list(v.values())[0]

    if isinstance(test_data, dict):
        if subtest:  
            mesures = test_data.get(subtest, {})
            if mesure in mesures and mesures[mesure]["valeur"] is not None:
                valeurs.append(mesures[mesure]["valeur"])
                labels.append(subtest)
        else:
            if all(est_sous_test(v) for v in test_data.values()):
                for st, mesures in test_data.items():
                    if mesure in mesures and mesures[mesure]["valeur"] is not None:
                        valeurs.append(mesures[mesure]["valeur"])
                        labels.append(st)
            else:
                if mesure in test_data and test_data[mesure]["valeur"] is not None:
                    valeurs.append(test_data[mesure]["valeur"])
                    labels.append(test)

    if len(valeurs) == 0:
        return jsonify({"error": "aucune valeur à représenter"}), 200

    arr = np.array(valeurs, dtype=float)
    mu = np.mean(arr)
    sigma = np.std(arr) if np.std(arr) > 0 else 1e-6

    x_vals = np.linspace(min(arr) - 1, max(arr) + 1, 200)
    gaussian_curve = (1 / (sigma * np.sqrt(2 * np.pi))) * np.exp(-((x_vals - mu) ** 2) / (2 * sigma ** 2))

    fig, ax = plt.subplots(figsize=(6, 4))
    ax.hist(arr, bins=5, density=True, alpha=0.6, color='skyblue')
    ax.plot(x_vals, gaussian_curve, 'r-', linewidth=2, label="Courbe Gaussienne")

    for val, label in zip(arr, labels):
        ax.annotate(label, (val, 0.01), rotation=45, fontsize=8)

    ax.set_title(f"{mesure} - {test}", fontsize=12, wrap=True)
    ax.set_xlabel(mesure)
    ax.set_ylabel("Densité")
    ax.legend()
    plt.subplots_adjust(top=0.88)
    output = io.BytesIO()
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    plt.savefig(output, format="png", bbox_inches="tight")
    plt.close(fig)
    output.seek(0)
    return send_file(output, mimetype="image/png")

def load_mapping():
    if os.path.exists(MAPPING_PATH):
        with open(MAPPING_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"test_name_mapping": {}, "measurement_mapping": {}}

def save_mapping(mapping):
    with open(MAPPING_PATH, "w", encoding="utf-8") as f:
        json.dump(mapping, f, indent=2, ensure_ascii=False)

# Ajouter un test standardisé
@app.route("/add_test", methods=["POST"])
def add_test():
    data = request.json
    nom_brut = data.get("nom_brut")
    nom_standardise = data.get("nom_standardise")

    if not nom_brut or not nom_standardise:
        return jsonify({"status": "error", "message": "Champs manquants"}), 400

    mapping = load_mapping()
    mapping.setdefault("test_name_mapping", {})

    existing = mapping["test_name_mapping"].get(nom_brut)

    if existing is None or existing == "":
        # Premier ajout ou ancien vide → stocker directement
        mapping["test_name_mapping"][nom_brut] = nom_standardise
    elif isinstance(existing, str):
        # Ancien non vide → créer une liste avec ancien + nouveau
        if nom_standardise != existing:
            mapping["test_name_mapping"][nom_brut] = [existing, nom_standardise]
    elif isinstance(existing, list):
        # Déjà une liste → ajouter si pas déjà présent
        if nom_standardise not in existing:
            existing.append(nom_standardise)
            mapping["test_name_mapping"][nom_brut] = existing

    save_mapping(mapping)
    return jsonify({"status": "success", "message": "Test ajouté ou déjà présent"})


# Ajouter des synonymes pour une mesure
@app.route("/add_test_and_synonyms", methods=["POST"])
def add_test_and_synonyms():
    data = request.json
    test_standardise = data.get("test_standardise")
    mesures_synonymes = data.get("mesures_synonymes")  # dictionnaire {"mesure1": "synonyme1", ...}

    if not test_standardise or not mesures_synonymes:
        return jsonify({"status": "error", "message": "Champs manquants"}), 400

    mapping = load_mapping()
    mapping.setdefault("measurement_mapping", {})
    mapping["measurement_mapping"].setdefault(test_standardise, {})

    for mesure, syn in mesures_synonymes.items():
        existing = mapping["measurement_mapping"][test_standardise].get(mesure)

        if existing is None or existing == "":
            # Premier ajout ou ancien vide → stocker directement
            mapping["measurement_mapping"][test_standardise][mesure] = syn
        elif isinstance(existing, str):
            # Ancien non vide → créer une liste avec ancien + nouveau
            if syn and syn != existing:
                mapping["measurement_mapping"][test_standardise][mesure] = [existing, syn]
        elif isinstance(existing, list):
            # Déjà une liste → ajouter si pas déjà présent
            if syn and syn not in existing:
                existing.append(syn)
                mapping["measurement_mapping"][test_standardise][mesure] = existing

    save_mapping(mapping)
    return jsonify({"status": "success", "message": "Mesures ajoutées/actualisées"})


@app.route("/add_measure_synonym", methods=["POST"])
def add_measure_synonym():
    data = request.json
    test_brut = data.get("test_brut")
    mesure = data.get("mesure")
    synonyme = data.get("synonyme", "").strip()  # enlever espaces

    if not test_brut or not mesure or not synonyme:
        return jsonify({"status": "error", "message": "Champs manquants"}), 400

    mapping = load_mapping()

    # Chercher le nom standardisé du test
    test_standardise = mapping.get("test_name_mapping", {}).get(test_brut)
    if not test_standardise:
        return jsonify({"status": "error", "message": f"Test brut '{test_brut}' non trouvé"}), 404

    mapping.setdefault("measurement_mapping", {})
    mapping["measurement_mapping"].setdefault(test_standardise, {})

    existing = mapping["measurement_mapping"][test_standardise].get(mesure)

    if existing is None or existing == "":
        # Premier synonyme ou ancien vide → stocker directement comme string
        mapping["measurement_mapping"][test_standardise][mesure] = synonyme
    elif isinstance(existing, str):
        # Créer une liste uniquement si ancien synonyme différent du nouveau
        if synonyme != existing:
            mapping["measurement_mapping"][test_standardise][mesure] = [existing, synonyme]
    elif isinstance(existing, list):
        # Ajouter uniquement si le synonyme n'existe pas déjà
        if synonyme not in existing:
            existing.append(synonyme)
            mapping["measurement_mapping"][test_standardise][mesure] = existing

    save_mapping(mapping)
    return jsonify({"status": "success", "message": f"Synonyme ajouté pour {mesure}"})

if __name__ == "__main__":
    app.run(debug=True)
