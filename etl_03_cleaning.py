"""
03_cleaning.py -- Phase ETL : CLEANING
Entree : data/raw/salaan_raw.csv
Sortie : data/clean/salaan_clean.csv

NOTES SUR LES COLONNES REELLES DU FICHIER :
- REVENU  -> TRNNETO (tranches revenu net, codes 0-23)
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

INPUT_FILE  = "data/raw/salaan_raw.csv"
OUTPUT_FILE = "data/clean/salaan_clean.csv"

# Adaptation au fichier réel : CS remplace PCS, premiers chiffres 3x/4x/5x/6x
COLS_NUM       = ["TRNNETO", "TRALCHT", "DUREE"]
CS_PREFIXES    = {"3", "4", "5", "6"}
SEXE_VALIDES   = {"1", "2"}


def nettoyer(df: pd.DataFrame) -> pd.DataFrame:
    n_initial = len(df)
    logger.info(f"Dataset initial : {n_initial:,} lignes")

    # Etape 1 : suppression doublons
    avant = len(df)
    df = df.drop_duplicates()
    logger.info(f"Doublons supprimés : -{avant - len(df)} lignes")

    # Etape 2 : conversion numérique AVANT les filtres
    df = df.copy()  # ← ajoute cette ligne juste avant la boucle
    for col in COLS_NUM:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Etape 3 : filtre TRNNETO > 0 (équivalent REVENU > 0 du PDF)
    if "TRNNETO" in df.columns:
        avant = len(df)
        df = df[df["TRNNETO"] > 0]
        logger.info(f"Filtre TRNNETO > 0 : -{avant - len(df)} lignes")

    # Etape 4 : filtre DUREE > 0 (uniquement si la colonne n'est pas trop vide)
    if "DUREE" in df.columns:
        avant = len(df)
    # On ne filtre que les lignes où DUREE est renseignée ET égale à 0
        df = df[(df["DUREE"].isna()) | (df["DUREE"] > 0)]
        logger.info(f"Filtre DUREE > 0 : -{avant - len(df)} lignes")

    # Etape 5 : filtre SEXE valide {1, 2}
    if "SEXE" in df.columns:
        avant = len(df)
        df = df[df["SEXE"].astype(str).isin(SEXE_VALIDES)]
        logger.info(f"Filtre SEXE valide : -{avant - len(df)} lignes")

    # Etape 6 : filtre CS valide (premier chiffre dans {3,4,5,6})
    # CS contient les codes PCS à 2 chiffres : 3x=Cadres, 4x=PI, 5x=Employés, 6x=Ouvriers
    if "CS" in df.columns:
        avant = len(df)
        df["CS"] = pd.to_numeric(df["CS"], errors="coerce")
        df = df[df["CS"].notna()]
        df = df[df["CS"].astype(int).astype(str).str[0].isin(CS_PREFIXES)]
        logger.info(f"Filtre CS valide (3x-6x) : -{avant - len(df)} lignes")

    # Etape 7 : normalisation texte
    for col in ["SEXE", "TYP_EMPLOI", "CONT_TRAV", "A38", "REGR", "REGT"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip().str.upper()

    logger.info(f"Dataset nettoyé : {len(df):,} lignes "
                f"(rétention {len(df)/n_initial*100:.1f}%)")

    # --- QUESTION 1 ---
    # Pourquoi filtre-t-on TRNNETO <= 0 plutôt que d'imputer ?
    print("""
=== QUESTION 1 : Pourquoi filtrer TRNNETO <= 0 plutôt qu'imputer ? ===
- TRNNETO = 0 signifie revenu nul ou non renseigné -> individu hors champ
  (stage, bénévolat, erreur de saisie). On ne peut pas deviner le vrai revenu.
- L'imputation (ex: remplacer par la moyenne) introduirait un biais car
  ces individus ne sont pas représentatifs des salariés classiques.
- L'imputation est justifiée uniquement si les données manquantes sont
  aléatoires (MCAR) et peu nombreuses. Ici c'est une incohérence métier.
""")

    # --- QUESTION 2 ---
    # Quel biais introduit le filtre CS {3x,4x,5x,6x} ?
    print("""
=== QUESTION 2 : Biais introduit par le filtre CS {3x,4x,5x,6x} ===
- On exclut les apprentis (codes 1x), stagiaires et élus (codes 7x+).
- Si ce filtre n'est pas documenté, on croira analyser TOUS les salariés
  alors qu'on en exclut une partie -> biais de sélection.
- Exemple : les apprentis ont des salaires très bas -> leur exclusion
  tire la moyenne vers le haut artificiellement.
""")

    # --- QUESTION 3 ---
    # Deux autres règles de validation métier pertinentes
    print("""
=== QUESTION 3 : Deux autres règles de validation métier ===
1. AGE entre 15 et 75 ans : un salarié de -1 an ou 121 ans (présents dans
   le fichier !) est une erreur de saisie -> filtre AGE >= 15 & AGE <= 75.
2. DUREE <= 360 jours : une durée supérieure à 360 jours sur une année
   est impossible -> filtre DUREE <= 360 (déjà respecté dans ce fichier).
""")

    return df.reset_index(drop=True)


if __name__ == "__main__":
    os.makedirs("data/clean", exist_ok=True)

    logger.info("Chargement du fichier brut...")
    df_raw = pd.read_csv(INPUT_FILE, dtype=str, low_memory=False)

    df_clean = nettoyer(df_raw)
    df_clean.to_csv(OUTPUT_FILE, index=False, encoding="utf-8")
    logger.info(f"Sauvegarde : {OUTPUT_FILE}")

    print("\n=== BILAN NETTOYAGE ===")
    print(f"Lignes finales     : {len(df_clean):,}")
    print(f"Colonnes           : {df_clean.shape[1]}")
    print(f"\nValeurs manquantes restantes :")
    print(df_clean.isnull().sum()[df_clean.isnull().sum() > 0])
    print(f"\nStats TRNNETO après nettoyage :")
    print(df_clean["TRNNETO"].describe().round(2))
    print(f"\nModalités CS restantes : {sorted(df_clean['CS'].unique())}")
    print(f"\nModalités SEXE         : {sorted(df_clean['SEXE'].unique())}")