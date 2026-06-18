"""
etl_04_conforming.py -- Phase ETL : CONFORMING
Entree : data/clean/salaan_clean.csv
Sortie : data/output/salaan_final.csv

NOTES SUR LES COLONNES REELLES DU FICHIER :
- REVENU  -> TRNNETO (tranches revenu net, codes 1-23)
- SALETP  -> TRALCHT (tranches salaire temps plein, codes 0-99)
- VOLCOT  -> DUREE   (durée de travail en jours, 1-360)
- PCS     -> CS      (codes numériques 2 chiffres)
"""
import pandas as pd
import numpy as np
import os, logging

logging.basicConfig(level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S")
logger = logging.getLogger(__name__)

INPUT_FILE  = "data/clean/salaan_clean.csv"
OUTPUT_FILE = "data/output/salaan_final.csv"

MAP_SEXE = {"1": "Homme", "2": "Femme"}

MAP_CS = {
    31: "Cadres", 33: "Cadres", 34: "Cadres", 35: "Cadres",
    37: "Cadres", 38: "Cadres",
    42: "Professions intermediaires", 43: "Professions intermediaires",
    44: "Professions intermediaires", 45: "Professions intermediaires",
    46: "Professions intermediaires", 47: "Professions intermediaires",
    48: "Professions intermediaires",
    52: "Employes", 53: "Employes", 54: "Employes",
    55: "Employes", 56: "Employes",
    62: "Ouvriers", 63: "Ouvriers", 64: "Ouvriers",
    65: "Ouvriers", 67: "Ouvriers", 68: "Ouvriers", 69: "Ouvriers",
}

MAP_SECT = {"1": "Prive", "2": "Fonction publique"}


def conformer(df: pd.DataFrame) -> pd.DataFrame:
    logger.info(f"Conformisation de {len(df):,} lignes")

    # Etape 1 : conversion numérique
    for col in ["TRNNETO", "TRALCHT", "DUREE", "CS"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Etape 2 : libellés SEXE
    df["LIBELLE_SEXE"] = df["SEXE"].astype(str).map(MAP_SEXE).fillna("Inconnu")

    # Libellé CS (équivalent LIBELLE_PCS du PDF)
    df["LIBELLE_CS"] = df["CS"].map(MAP_CS).fillna("Inconnu")

    # Libellé secteur via TYP_EMPLOI
    df["LIBELLE_SECT"] = df["TYP_EMPLOI"].astype(str).map(
        {"O": "Prive", "F": "Fonction publique", "P": "Prive"}
    ).fillna("Inconnu")

    # Etape 3 : tranches de revenu sur TRNNETO (codes 1-23)
    bins   = [0, 5, 10, 15, 20, 24]
    labels = ["Tres bas (1-5)", "Bas (6-10)", "Moyen (11-15)",
              "Eleve (16-20)", "Tres eleve (21-23)"]
    df["TRANCHE_REVENU"] = pd.cut(
        df["TRNNETO"], bins=bins, labels=labels, right=False
    )

    # Etape 4 : écart salaire EQTP vs revenu annualisé
    df["VOLCOT_NORM"] = df["DUREE"] / 360
    df["ECART_SALETP_EQTP"] = np.where(
        df["VOLCOT_NORM"] > 0,
        (df["TRALCHT"] - df["TRNNETO"] / df["VOLCOT_NORM"]).round(2),
        np.nan
    )
    # Supprimer la colonne PCS originale pour éviter le doublon avec CS
    if "PCS" in df.columns:
        df = df.drop(columns=["PCS"])
    # Renommage pour compatibilité Lab 2
    df = df.rename(columns={
        "TRNNETO"    : "REVENU",
        "TRALCHT"    : "SALETP",
        "DUREE"      : "VOLCOT",
        "REGT"       : "REG",
        "CS"         : "PCS",
        "TYP_EMPLOI" : "SECT",
        "LIBELLE_CS" : "LIBELLE_PCS",
    })

    logger.info(f"Dataset conforme : {len(df):,} lignes x {df.shape[1]} cols")
    return df


if __name__ == "__main__":
    os.makedirs("data/output", exist_ok=True)

    logger.info("Chargement du fichier nettoyé...")
    df_clean = pd.read_csv(INPUT_FILE, dtype=str, low_memory=False)

    df_final = conformer(df_clean)
    df_final.to_csv(OUTPUT_FILE, index=False, encoding="utf-8")
    logger.info(f"Sauvegarde : {OUTPUT_FILE}")

    # --- Analyse : revenu moyen par PCS x SEXE ---
    print("\n=== Revenu moyen par PCS x Sexe ===")
    print(df_final.groupby(["LIBELLE_PCS", "LIBELLE_SEXE"])["REVENU"].mean().round(1))

    # --- Distribution des tranches ---
    print("\n=== Distribution des tranches de revenu ===")
    print(df_final["TRANCHE_REVENU"].value_counts().sort_index())

    # --- Revenu médian par secteur ---
    print("\n=== Revenu médian par secteur ===")
    print(df_final.groupby("LIBELLE_SECT")["REVENU"].median().round(1))

    # --- QUESTION 1 ---
    print("""
=== QUESTION 1 : Comparaison revenus Cadres vs Ouvriers ===
- Les cadres (PCS 3x) ont un revenu moyen plus élevé que les ouvriers (PCS 6x).
- Cohérent avec les statistiques INSEE : écart d'environ 2x entre cadres et ouvriers.
- Un écart éventuel peut s'expliquer par : le temps partiel plus fréquent
  chez les ouvriers, ou les primes et bonus inclus chez les cadres.
""")

    # --- QUESTION 2 ---
    print("""
=== QUESTION 2 : Interprétation de ECART_SALETP_EQTP ===
- Valeur fortement négative : le salaire EQTP déclaré est bien inférieur
  au revenu annualisé -> possible temps partiel non déclaré ou erreur.
- Valeur proche de zéro : cohérence entre salaire EQTP et revenu annualisé
  -> salarié à temps plein toute l'année.
""")

    # --- QUESTION 3 ---
    print("""
=== QUESTION 3 : Variable dérivée supplémentaire ===
- RATIO_PARTIEL = VOLCOT / 360 : proportion de l'année travaillée (0 à 1).
  Permet d'identifier les temps partiels et d'analyser les inégalités
  liées au volume de travail plutôt qu'au taux horaire.
""")