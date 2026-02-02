import streamlit as st
import pandas as pd
from io import BytesIO
from fpdf import FPDF

st.set_page_config(page_title="Auditeur Master OHADA", layout="wide")

# --- CLASSE PDF PERSONNALISÉE ---
class RapportAudit(FPDF):
    def header(self):
        self.set_font('Arial', 'B', 14)
        self.cell(0, 10, 'RAPPORT D\'AUDIT ET DE CONFORMITÉ OHADA', 0, 1, 'C')
        self.ln(5)

    def ajouter_section(self, titre, anomalies):
        self.set_fill_color(230, 230, 230)
        self.set_font('Arial', 'B', 12)
        self.cell(0, 10, titre, 1, 1, 'L', 1)
        self.set_font('Arial', '', 10)
        if not anomalies:
            self.cell(0, 8, "  > Aucune anomalie majeure détectée.", 0, 1)
        for a in anomalies:
            risk_text = f"[{a['Risque']}] {a['Contrôle']}"
            self.set_font('Arial', 'B', 10)
            self.cell(0, 7, risk_text, 0, 1)
            self.set_font('Arial', '', 10)
            self.multi_cell(0, 5, a['Détail'])
        self.ln(5)

# --- MOTEUR D'AUDIT ---
def preparer_donnees(file):
    df = pd.read_excel(file)
    c_col = next((c for c in df.columns if "compte" in str(c).lower()), df.columns[0])
    d_col = next((c for c in df.columns if "débit" in str(c).lower()), df.columns[1])
    cr_col = next((c for c in df.columns if "crédit" in str(c).lower() or "credit" in str(c).lower()), df.columns[2])
    lib_col = next((c for c in df.columns if "libell" in str(c).lower()), None)
    
    df['compte'] = df[c_col].astype(str).str.strip()
    df['solde'] = pd.to_numeric(df[d_col], errors='coerce').fillna(0) - pd.to_numeric(df[cr_col], errors='coerce').fillna(0)
    df['libelle'] = df[lib_col] if lib_col else "N/A"
    return df

# --- INTERFACE ---
st.sidebar.title("⚙️ Paramètres d'Audit")
t_tva = st.sidebar.slider("Taux TVA (%)", 0.0, 20.0, 18.0) / 100
t_is = st.sidebar.slider("Taux IS (%)", 0.0, 35.0, 25.0) / 100
t_imf = st.sidebar.slider("Taux IMF (Minimum Perception) (%)", 0.0, 5.0, 2.0) / 100

f_n = st.sidebar.file_uploader("Charger Balance N", type=["xlsx"])

if f_n:
    df = preparer_donnees(f_n)
    st.title("🛡️ Analyse des Risques Comptables")
    
    anomalies = []

    # 1. Contrôle Fiscal (TVA & IS)
    ca = abs(df[df['compte'].str.startswith('70')]['solde'].sum())
    tva_c = abs(df[df['compte'].str.startswith('443')]['solde'].sum())
    diff_tva = abs(tva_c - (ca * t_tva))
    if diff_tva > 50000:
        anomalies.append({"Risque": "Fiscal", "Contrôle": "Cohérence TVA/CA", "Détail": f"Écart TVA de {diff_tva:,.0f} FCFA par rapport au CA déclaré."})

    res_av_impot = df[df['compte'].str.startswith('7')]['solde'].sum() + df[df['compte'].str.startswith('6')]['solde'].sum()
    is_theorique = max(ca * t_imf, abs(res_av_impot) * t_is if res_av_impot < 0 else 0)
    is_compta = abs(df[df['compte'].str.startswith('89')]['solde'].sum())
    if abs(is_compta - is_theorique) > 100000:
        anomalies.append({"Risque": "Élevé", "Contrôle": "Impôt sur le résultat", "Détail": f"L'impôt provisionné ({is_compta:,.0f}) diverge de l'estimation fiscale théorique ({is_theorique:,.0f})."})

    # 2. Qualité des données (Doublons & Attente)
    attente = df[df['compte'].str.startswith('47')]['solde'].sum()
    if abs(attente) > 0:
        anomalies.append({"Risque": "Élevé", "Contrôle": "Suspends", "Détail": f"Comptes d'attente (47) non soldés pour {attente:,.0f} FCFA."})

    doublons = df[df.duplicated(subset=['solde', 'libelle'], keep=False) & (df['solde'] != 0)]
    if not doublons.empty:
        anomalies.append({"Risque": "Modéré", "Contrôle": "Doublons", "Détail": f"{len(doublons)} lignes présentent des montants et libellés identiques."})

    # AFFICHAGE
    col1, col2 = st.columns([2, 1])
    with col1:
        st.subheader("🚩 Points d'Audit Détectés")
        if anomalies:
            st.table(pd.DataFrame(anomalies))
        else:
            st.success("Aucune anomalie critique détectée sur ces cycles.")

    with col2:
        st.subheader("📄 Rapport de Synthèse")
        if st.button("Générer Rapport PDF"):
            pdf = RapportAudit()
            pdf.add_page()
            pdf.ajouter_section("SYNTHÈSE DES RISQUES DÉTECTÉS", anomalies)
            
            # Note sur le seuil de signification
            pdf.set_font('Arial', 'I', 9)
            pdf.multi_cell(0, 5, f"\nSeuil de calcul utilisé : TVA {t_tva*100}%, IS {t_is*100}%, IMF {t_imf*100}%.")
            
            pdf_bytes = pdf.output(dest='S').encode('latin-1', 'ignore')
            st.download_button("📥 Télécharger le PDF", pdf_bytes, "Audit_OHADA.pdf", "application/pdf")

    # Visualisation des masses
    
    
else:
    st.info("👋 Bienvenue ! Veuillez charger une balance comptable pour lancer l'audit automatisé.")