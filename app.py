from flask import Flask, render_template, request, jsonify, send_file
import json
import os
import re
import unicodedata
from datetime import datetime
from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

EMAIL_LOUEUR = "jefhai74@gmail.com"
app = Flask(__name__)

MOT_DE_PASSE = "LVP/26"

with open("faq.json", "r", encoding="utf-8") as f:
    faq = json.load(f)

with open("vehicules.json", "r", encoding="utf-8") as f:
    vehicules = json.load(f)

dernier_devis = {}

def normaliser(texte):
    texte = texte.lower()
    texte = unicodedata.normalize("NFD", texte)
    texte = "".join(c for c in texte if unicodedata.category(c) != "Mn")
    return texte

def contient_mot_entier(message, mot_cle):
    message = normaliser(message)
    mot_cle = normaliser(mot_cle)
    pattern = r"(^|[^a-zA-Z0-9])" + re.escape(mot_cle) + r"([^a-zA-Z0-9]|$)"
    return re.search(pattern, message) is not None

@app.route("/")
def home():
    return render_template("index.html", faq=faq, vehicules=vehicules)

@app.route("/verifier-mdp", methods=["POST"])
def verifier_mdp():
    mdp = request.json["password"]
    return jsonify({"success": mdp == MOT_DE_PASSE})

@app.route("/chat", methods=["POST"])
def chat():
    message = request.json["message"]

    for item in faq:
        for mot in item["mots_cles"]:
            if contient_mot_entier(message, mot):
                return jsonify({"reply": item["reponse"]})

    return jsonify({
        "reply": "Je n'ai pas compris votre question. Pouvez-vous reformuler ou contacter le loueur directement ?"
    })

@app.route("/devis", methods=["POST"])
def devis():
    global dernier_devis

    data = request.json

    voiture = data["voiture"].lower()
    jours = int(data["jours"])
    livraison = data["livraison"].lower()

    if voiture not in vehicules:
        return jsonify({"error": "Véhicule introuvable."})

    vehicule = vehicules[voiture]

    prix_location = vehicule["prix_jour"] * jours
    prix_livraison = 20 if livraison == "oui" else 0
    total = prix_location + prix_livraison
    acompte = total / 2
    reste = total - acompte

    devis_texte = f"""
DEVIS PERSONNALISÉ

Véhicule : {vehicule["nom"]}
Durée : {jours} jour(s)

Prix location : {prix_location} €
Livraison : {prix_livraison} €

Total : {total} €

Caution : {vehicule["caution"]} €
Kilométrage inclus : {vehicule["kilometrage"]}

Acompte : {acompte:.0f} €
Reste à payer : {reste:.0f} €
"""

    dernier_devis = {
        "vehicule": vehicule["nom"],
        "jours": jours,
        "prix_location": prix_location,
        "prix_livraison": prix_livraison,
        "total": total,
        "caution": vehicule["caution"],
        "kilometrage": vehicule["kilometrage"],
        "acompte": round(acompte),
        "reste": round(reste)
    }

    return jsonify({
        "devis": devis_texte,
        "vehicule": vehicule["nom"],
        "jours": jours,
        "total": total,
        "acompte": round(acompte)
    })

@app.route("/devis-pdf")
def devis_pdf():
    if not dernier_devis:
        return "Aucun devis disponible.", 400

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)

    pdf.setTitle("Devis Location")

    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(70, 790, "DEVIS PERSONNALISÉ")

    pdf.setFont("Helvetica", 12)
    pdf.drawString(70, 750, f"Date : {datetime.now().strftime('%d/%m/%Y %H:%M')}")

    y = 700

    lignes = [
        f"Véhicule : {dernier_devis['vehicule']}",
        f"Durée : {dernier_devis['jours']} jour(s)",
        "",
        f"Prix location : {dernier_devis['prix_location']} €",
        f"Livraison : {dernier_devis['prix_livraison']} €",
        "",
        f"Total : {dernier_devis['total']} €",
        "",
        f"Caution : {dernier_devis['caution']} €",
        f"Kilométrage inclus : {dernier_devis['kilometrage']}",
        "",
        f"Acompte : {dernier_devis['acompte']} €",
        f"Reste à payer : {dernier_devis['reste']} €"
    ]

    for ligne in lignes:
        if ligne == "":
            y -= 18
        else:
            pdf.drawString(70, y, ligne)
            y -= 24

    pdf.setFont("Helvetica-Oblique", 10)
    pdf.drawString(70, 80, "Ce devis est généré automatiquement par Sophia Premium.")

    pdf.save()
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name="devis_location.pdf",
        mimetype="application/pdf"
    )

@app.route("/reservation", methods=["POST"])
def reservation():
    data = request.json

    nouvelle_reservation = {
        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "nom": data.get("nom"),
        "prenom": data.get("prenom"),
        "telephone": data.get("telephone"),
        "vehicule": data.get("vehicule"),
        "jours": data.get("jours"),
        "livraison": data.get("livraison"),
        "total": data.get("total"),
        "acompte": data.get("acompte")
    }

    fichier = "reservations.json"
    reservations = []

    if os.path.exists(fichier):
        with open(fichier, "r", encoding="utf-8") as f:
            reservations = json.load(f)

    reservations.append(nouvelle_reservation)

    with open(fichier, "w", encoding="utf-8") as f:
        json.dump(reservations, f, indent=4, ensure_ascii=False)

    return jsonify({"success": True})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)