# 02_04_consolidation.py -- Consolidation Lab 1 + Sources 2 et 3
# Entree : salaan_final.csv + source2_ref_diplome.csv + source3_regions_api.csv
# Sortie : data/output/salaan_enrichi.csv
import pandas as pd
import os, logging

logging.basicConfig(level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

DIR      = "data/output"
IN_MAIN  = f"{DIR}/salaan_final.csv"
IN_DIP   = f"{DIR}/source2_ref_diplome.csv"
IN_REG   = f"{DIR}/source3_regions_api.csv"
OUT_FILE = f"{DIR}/salaan_enrichi.csv"

DTYPE = {"SEXE": str, "AGE": str, "PCS": str,
         "DIPLOME": str, "TPPRED": str, "SECT": str, "REG": str}


def charger_sources() -> tuple:
    logger.info("Chargement des sources...")
    df     = pd.read_csv(IN_MAIN, dtype=DTYPE, low_memory=False)
    df_dip = pd.read_csv(IN_DIP,  dtype={"code_diplome": str})
    df_reg = pd.read_csv(IN_REG,  dtype={"code_reg": str})
    for col in ["REVENU", "SALETP", "VOLCOT"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    if "REG" in df.columns:
        df["REG"] = df["REG"].str.strip()
    logger.info(f"salaan_final : {len(df):,} | dip : {len(df_dip)} | reg : {len(df_reg)}")
    return df, df_dip, df_reg


def consolider(df, df_dip, df_reg) -> pd.DataFrame:
    # Etape 1 : jointure sur DIPLOME
    logger.info("Etape 1 : jointure sur DIPLOME")
    if "DIPLOME" in df.columns and df["DIPLOME"].notna().sum() > 0:
        df_dip2 = df_dip.rename(columns={
            "code_diplome": "DIPLOME",
            "libelle"     : "libelle_diplome"
        })
        df  = pd.merge(df, df_dip2, on="DIPLOME", how="left")
        tx1 = df["libelle_diplome"].notna().mean() * 100
        logger.info(f"Taux couverture DIPLOME : {tx1:.1f}%")
    else:
        # DIPLOME absent -> on crée la colonne vide
        df["libelle_diplome"] = None
        logger.warning("DIPLOME absent du fichier -> libelle_diplome = None")

    # Etape 2 : jointure sur REG
    logger.info("Etape 2 : jointure sur REG")
    df_reg2 = df_reg.rename(columns={"code_reg": "REG"})
    df      = pd.merge(df, df_reg2, on="REG", how="left")
    tx2     = df["nom_region_api"].notna().mean() * 100
    logger.info(f"Taux couverture REG : {tx2:.1f}%")

    logger.info(f"Dataset enrichi : {len(df):,} lignes x {df.shape[1]} cols")
    return df


def aggreger_par_region_diplome(df: pd.DataFrame) -> pd.DataFrame:
    return (
        df.groupby(["nom_region_api", "LIBELLE_PCS"])
        .agg(
            nb_individus = ("REVENU", "count"),
            revenu_moyen = ("REVENU", "mean")
        )
        .round(2).reset_index()
        .sort_values(["nom_region_api", "LIBELLE_PCS"])
    )


if __name__ == "__main__":
    os.makedirs(DIR, exist_ok=True)
    df, df_dip, df_reg = charger_sources()
    df_enrichi         = consolider(df, df_dip, df_reg)

    # Export
    df_enrichi.to_csv(OUT_FILE, index=False)
    logger.info(f"Export : {OUT_FILE}")

    print("\nValeurs manquantes après enrichissement :")
    print(df_enrichi[["libelle_diplome", "nom_region_api"]].isnull().sum())

    df_agg = aggreger_par_region_diplome(df_enrichi)
    print(f"\nExtrait agrégation région x PCS ({len(df_agg)} combos) :")
    print(df_agg.head(12).to_string(index=False))

    # Revenu moyen par région et sexe
    print("\nRevenu moyen par région et sexe :")
    print(
        df_enrichi.groupby(["nom_region_api", "LIBELLE_SEXE"])["REVENU"]
        .mean().round(1).to_string()
    )

    # =============================================================
    # REPONSES AUX QUESTIONS DE LA PHASE 02_04
    # =============================================================

    print("""
=== QUESTION 10 : Pourquoi how="left" plutôt que how="inner" ? ===
- how="left" conserve TOUTES les lignes du dataset principal
  (salaan_final.csv) même si elles n'ont pas de correspondance
  dans le référentiel (ex: REG=99 ou DIPLOME absent).
- how="inner" ne garderait que les lignes avec correspondance
  dans LES DEUX sources -> on perdrait :
  * Les 2,764 individus avec REG=99 (travail à l'étranger)
  * Les 57 individus avec REG=NaN
  * Tous les individus si DIPLOME est absent (notre cas !)
- En ETL, on préfère toujours "left" pour ne pas perdre de données
  et détecter les orphelins dans le rapport qualité.
""")

    print("""
=== QUESTION 11 : Taux de couverture DIPLOME à 85% ? ===
- 15% non joints signifient que des codes DIPLOME dans SALAAN
  n'existent pas dans le référentiel SQLite.
- Comment investiguer :
  1. Identifier les codes orphelins :
     df[df["libelle_diplome"].isna()]["DIPLOME"].value_counts()
  2. Vérifier si ce sont des codes valides INSEE non listés
     (ex: code "8" ou "9" non prévu dans notre référentiel).
  3. Mettre à jour le référentiel SQLite avec les codes manquants.
  4. Ou contacter la source pour obtenir le dictionnaire complet.
""")

    print("""
=== QUESTION 12 : Ecart de revenu hommes/femmes par région et diplôme ===
Ligne pandas :
df_enrichi.groupby(["nom_region_api", "libelle_diplome", "LIBELLE_SEXE"])["REVENU"].mean().unstack("LIBELLE_SEXE").assign(ecart=lambda x: x["Homme"] - x["Femme"]).round(2)
""")