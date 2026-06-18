# 02_01_chargement.py -- Source 1 : chargement salaan_final (issu Lab 1)
# Sortie : data/output/agg_region.csv
#          data/output/agg_diplome.csv
import pandas as pd
import os, logging

logging.basicConfig(level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

INPUT_FILE = "data/output/salaan_final.csv"
OUTPUT_DIR = "data/output"

DTYPE_MAP = {"SEXE": str, "AGE": str, "PCS": str,
             "DIPLOME": str, "TPPRED": str, "SECT": str, "REG": str}
COLS_NUM  = ["REVENU", "SALETP", "VOLCOT"]


def charger_final(chemin: str) -> pd.DataFrame:
    df = pd.read_csv(chemin, dtype=DTYPE_MAP, low_memory=False)
    for col in COLS_NUM:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    for col in ["REG", "DIPLOME"]:
        if col in df.columns:
            df[col] = df[col].str.strip()
    logger.info(f"Dataset chargé : {df.shape[0]:,} lignes x {df.shape[1]} cols")
    print("\nDistribution REG :")
    print(df["REG"].value_counts().head(10))
    if "DIPLOME" in df.columns:
        print("\nDistribution DIPLOME :")
        print(df["DIPLOME"].value_counts(dropna=False))
    else:
        print("\nDIPLOME : absent de ce fichier (non collecté dans SALAAN 2022)")
    return df


def agreger_par_region(df: pd.DataFrame) -> pd.DataFrame:
    agg = df.groupby("REG").agg(
        nb_individus  = ("REVENU", "count"),
        revenu_moyen  = ("REVENU", "mean"),
        revenu_median = ("REVENU", "median"),
    )
    # pct_temps_partiel : absent car TPPRED non disponible dans ce fichier
    # pct_cadres : PCS == '3' -> dans notre fichier PCS contient codes 2 chiffres
    if "PCS" in df.columns:
        agg["pct_cadres"] = (
            df.groupby("REG")["PCS"]
            .apply(lambda s: s.astype(str).str.startswith("3").mean() * 100)
            .round(1)
        )
    return agg.round(2).reset_index()


def agreger_par_diplome(df: pd.DataFrame) -> pd.DataFrame:
    # DIPLOME absent -> on agrège par PCS à la place
    if "DIPLOME" in df.columns and df["DIPLOME"].notna().sum() > 0:
        col = "DIPLOME"
    else:
        col = "PCS"
        logger.warning("DIPLOME absent -> agrégation par PCS à la place")
    agg = df.groupby(col).agg(
        nb_individus  = ("REVENU", "count"),
        revenu_moyen  = ("REVENU", "mean"),
        revenu_median = ("REVENU", "median"),
    ).round(2).reset_index()
    return agg.sort_values(col)


if __name__ == "__main__":
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    df = charger_final(INPUT_FILE)

    # Agrégation par région
    df_reg = agreger_par_region(df)
    out_reg = os.path.join(OUTPUT_DIR, "agg_region.csv")
    df_reg.to_csv(out_reg, index=False)
    logger.info(f"Sauvegarde : {out_reg} ({len(df_reg)} régions)")
    print("\nAgrégation par région :")
    print(df_reg.sort_values("revenu_moyen", ascending=False).to_string(index=False))

    # Agrégation par diplôme (ou PCS si DIPLOME absent)
    df_dip = agreger_par_diplome(df)
    out_dip = os.path.join(OUTPUT_DIR, "agg_diplome.csv")
    df_dip.to_csv(out_dip, index=False)
    logger.info(f"Sauvegarde : {out_dip} ({len(df_dip)} niveaux)")
    print("\nAgrégation par diplôme/PCS :")
    print(df_dip.to_string(index=False))

    
    # REPONSES AUX QUESTIONS DE LA PHASE 02_01
    

    # QUESTION 1 :
    # Pourquoi normalise-t-on REG avec str.strip() alors que Lab 1
    # avait déjà nettoyé les données ?
    print("""
=== QUESTION 1 : Pourquoi str.strip() sur REG même après Lab 1 ? ===
- Entre deux pipelines, le fichier CSV peut introduire des espaces
  invisibles lors de l'écriture/lecture (ex: "11 " au lieu de "11").
- Un espace parasite brise silencieusement la jointure : "11" != "11 "
  sans aucun message d'erreur, juste des NaN dans les colonnes jointes.
- La règle est : toujours re-normaliser les clés de jointure au début
  de chaque pipeline, même si le pipeline précédent l'a déjà fait.
""")

    # QUESTION 2 :
    # Pourquoi afficher le revenu médian en plus du revenu moyen ?
    print("""
=== QUESTION 2 : Médiane vs Moyenne pour les salaires ? ===
- La moyenne est sensible aux valeurs extrêmes (très hauts salaires
  de quelques cadres dirigeants tirent la moyenne vers le haut).
- La médiane représente le revenu du salarié "au milieu" -> plus
  représentative de ce que gagne un salarié typique.
- Exemple : si 9 salariés gagnent 15k et 1 gagne 150k,
  moyenne = 24k (trompeuse), médiane = 15k (réaliste).
- Pour des données salariales très asymétriques, la médiane
  est toujours plus représentative que la moyenne.
""")

    # QUESTION 3 :
    # Quel avantage à agréger avant de joindre ?
    print("""
=== QUESTION 3 : Agréger avant de joindre ? ===
- Notre dataset a 2,385,504 lignes. Joindre sur 2.4M lignes
  est coûteux en mémoire et en temps de calcul.
- En agrégeant d'abord par REG (18 régions) ou DIPLOME (8 niveaux),
  on obtient des tables de 18 ou 8 lignes sur lesquelles valider
  les jointures rapidement.
- On peut ainsi vérifier la couverture (taux de jointure) sur
  les petites tables avant d'appliquer au dataset complet.
- Cela suit le principe ETL : transformer au plus tôt pour
  réduire le volume de données à traiter.
""")