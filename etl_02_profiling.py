"""
02_profiling.py -- Phase ETL : DATA DISCOVERY
Entree : data/raw/salaan_raw.csv
Sortie : data/profiling/rapport_profiling.csv

NOTES SUR LES COLONNES REELLES DU FICHIER :
- REVENU  -> TRNNETO (tranches de revenu net, codes 0-23)
- SALETP  -> TRALCHT (tranches salaire temps plein, codes 0-99)
- PCS     -> CS      (catégorie socioprofessionnelle, codes numériques)
- VOLCOT  -> DUREE   (durée de travail en jours, 1-360)
- SECT    -> A38     (secteur d'activité, codes lettres)
- DIPLOME -> absent dans ce fichier
"""
import pandas as pd
import numpy as np
import os, logging

logging.basicConfig(level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S")
logger = logging.getLogger(__name__)

INPUT_FILE = "data/raw/salaan_raw.csv"
PROFIL_DIR = "data/profiling"


def profiler(df: pd.DataFrame) -> pd.DataFrame:
    """Cree un rapport de profilage colonne par colonne."""
    rapport = []
    n = len(df)
    for col in df.columns:
        serie = df[col]
        # Calcul des métriques de base
        nulls   = serie.isnull().sum()
        uniques = serie.nunique()
        entry = {
            "colonne"    : col,
            "dtype"      : str(serie.dtype),
            "nb_nulls"   : int(nulls),
            "pct_nulls"  : round(nulls / n * 100, 2),
            "nb_uniques" : int(uniques),
            "pct_uniques": round(uniques / n * 100, 2),
        }
        # Si la colonne est numérique à plus de 50%, on ajoute les stats
        num = pd.to_numeric(serie, errors="coerce")
        if num.notna().sum() / n >= 0.5:
            entry["min"]    = round(num.min(), 2)
            entry["max"]    = round(num.max(), 2)
            entry["mean"]   = round(num.mean(), 2)
            entry["median"] = round(num.median(), 2)
            entry["std"]    = round(num.std(), 2)
        else:
            # Sinon on indique la valeur la plus fréquente
            vc = serie.value_counts()
            entry["valeur_plus_frequente"] = vc.index[0] if len(vc) > 0 else None
        rapport.append(entry)
    return pd.DataFrame(rapport)


def analyser_distribution(df: pd.DataFrame, col: str, top_n: int = 10) -> None:
    """Affiche la distribution d'une variable categorielle."""
    print(f"\n--- Distribution de {col} ---")
    print(df[col].value_counts().head(top_n))
    print(f"Nombre total de modalités : {df[col].nunique()}")


if __name__ == "__main__":
    os.makedirs(PROFIL_DIR, exist_ok=True)

    # Chargement du fichier brut en UTF-8 (déjà converti par 01_extraction.py)
    df = pd.read_csv(INPUT_FILE, dtype=str, low_memory=False)
    logger.info(f"{len(df):,} lignes x {df.shape[1]} colonnes")

    # --- RAPPORT DE PROFILAGE ---
    rapport = profiler(df)
    rapport.to_csv(os.path.join(PROFIL_DIR, "rapport_profiling.csv"), index=False)
    logger.info(f"Rapport sauvegardé dans {PROFIL_DIR}")
    print("\n=== RAPPORT DE PROFILAGE ===")
    print(rapport.to_string())

    # --- QUESTION 1 ---
    # Quelles colonnes présentent des valeurs manquantes ?
    # Stratégie : suppression si trop de nulls, flag sinon
    print("\n=== QUESTION 1 : Colonnes avec valeurs manquantes ===")
    cols_nulls = rapport[rapport["nb_nulls"] > 0][["colonne", "nb_nulls", "pct_nulls"]]
    print(cols_nulls.to_string(index=False))
    print("""
Stratégie de traitement :
- A6, A17, CPFD, DATDEB, DATFIN, DOMEMPL, DOMEMPL_EM, DUREE (~3.4%) :
  colonnes liées entre elles (même taux) -> flag NaN ou suppression des lignes
- DEPT, REGT (~0%) : très peu de nulls -> suppression des lignes concernées
- PCS, CS (~0.04%) : très peu de nulls -> suppression des lignes concernées
- CONV_COLL (~3.41%) : convention collective souvent non renseignée -> flag NaN
- NBHEUR (~3.39%) : heures non renseignées -> flag NaN
- TREFF (~3.39%) : lié à DUREE, même traitement -> flag NaN
""")

    # --- QUESTION 2 ---
    # La distribution de PCS est-elle uniforme ?
    # Code 3 (cadres) vs code 6 (ouvriers)
    print("\n=== QUESTION 2 : Distribution de CS (PCS numérique) ===")
    # CS contient les codes PCS numériques (ex: 31=ingénieurs, 62=ouvriers qualifiés)
    analyser_distribution(df, "CS", top_n=10)
    print("""
Analyse :
- La distribution de CS n'est PAS uniforme.
- Les codes 5x (Employés) et 6x (Ouvriers) sont les plus représentés.
- Code 3x = Cadres et professions intellectuelles supérieures (revenus élevés).
- Code 6x = Ouvriers (revenus plus faibles).
- Implication : une analyse représentative doit pondérer les résultats
  ou stratifier l'échantillon pour ne pas sur-représenter certaines catégories.
""")

    # Distribution de PCS (codes 4 caractères)
    analyser_distribution(df, "PCS", top_n=10)

    # --- df.describe() sur les colonnes numériques ---
    print("\n=== QUESTION 3 : df.describe() sur TRNNETO et TRALCHT ===")
    # TRNNETO = tranches de revenu net (0-23), TRALCHT = tranches salaire EQTP (0-99)
    for col in ["TRNNETO", "TRALCHT"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    print(df[["TRNNETO", "TRALCHT"]].describe().round(2))
    print("""
Analyse :
- df.describe() donne : count, mean, std, min, quartiles, max.
- Il montre la dispersion globale et détecte les valeurs extrêmes.
- Le rapport de profilage apporte en plus :
  * Le taux de valeurs manquantes (pct_nulls)
  * Le nombre de modalités uniques (nb_uniques)
  * La valeur la plus fréquente pour les colonnes catégorielles
  Ces infos sont absentes de describe() qui ne traite que le numérique.
""")

    # Distributions des variables clés demandées par le PDF
    print("\n=== Distributions SEXE, CS, A38 (secteur) ===")
    analyser_distribution(df, "SEXE")
    # DIPLOME absent du fichier -> on le signale
    print("\n--- DIPLOME : absent de ce fichier (non collecté dans SALAAN 2022) ---")
    # SECT -> A38 dans ce fichier
    analyser_distribution(df, "A38", top_n=10)

    # --- ALERTE colonnes > 10% de nulls ---
    print("\n=== ALERTE : Colonnes dépassant 10% de valeurs manquantes ===")
    alerte = rapport[rapport["pct_nulls"] > 10][["colonne", "pct_nulls"]]
    if not alerte.empty:
        print(alerte.to_string(index=False))
    else:
        print(" Aucune colonne ne dépasse 10% de valeurs manquantes.")