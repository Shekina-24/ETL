# 02_05_quality.py -- Rapport de qualite inter-sources
# Entree : data/output/salaan_enrichi.csv
# Sortie : data/output/rapport_qualite.csv
import pandas as pd
import os, logging

logging.basicConfig(level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

INPUT_FILE  = "data/output/salaan_enrichi.csv"
OUTPUT_FILE = "data/output/rapport_qualite.csv"

COLONNES_ENRICHISSEMENT = {
    "libelle_diplome" : "Source2_SQLite",
    "nom_region_api"  : "Source3_API",
}


def calcul_completude(df: pd.DataFrame) -> pd.DataFrame:
    n      = len(df)
    lignes = []
    for col, source in COLONNES_ENRICHISSEMENT.items():
        nb = int(df[col].notna().sum()) if col in df.columns else 0
        lignes.append({
            "colonne"       : col,
            "source"        : source,
            "nb_renseignes" : nb,
            "pct_completude": round(nb / n * 100, 2) if n > 0 else 0,
        })
    return pd.DataFrame(lignes)


def detecter_orphelins(df: pd.DataFrame,
                        col_cle: str,
                        col_label: str,
                        nom_source: str) -> pd.DataFrame:
    # Vérifier que les deux colonnes existent
    if col_label not in df.columns:
        return pd.DataFrame()
    if col_cle not in df.columns:
        logger.warning(f"Colonne clé '{col_cle}' absente du fichier")
        return pd.DataFrame()
    return (
        df[df[col_label].isna()][[col_cle]]
        .drop_duplicates()
        .assign(source_manquante=nom_source)
    )


def score_global(df_comp: pd.DataFrame) -> float:
    return df_comp["pct_completude"].mean()


if __name__ == "__main__":
    os.makedirs("data/output", exist_ok=True)

    DTYPE = {"DIPLOME": str, "REG": str, "SEXE": str,
             "PCS": str, "SECT": str, "TPPRED": str}
    df = pd.read_csv(INPUT_FILE, dtype=DTYPE, low_memory=False)
    for col in ["REVENU", "SALETP", "VOLCOT"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    logger.info(f"{len(df):,} lignes chargées")

    # Complétude
    df_comp = calcul_completude(df)
    print("\n=== COMPLETUDE DES ENRICHISSEMENTS ===")
    print(df_comp.to_string(index=False))

    # Orphelins DIPLOME
    orp_dip = detecter_orphelins(df, "DIPLOME", "libelle_diplome", "Source2_SQLite")
    print("\n=== CLES ORPHELINES DIPLOME ===")
    if not orp_dip.empty:
        print(orp_dip.to_string(index=False))
    else:
        print("Aucune clé orpheline DIPLOME.")

    # Orphelins REG
    orp_reg = detecter_orphelins(df, "REG", "nom_region_api", "Source3_API")
    print("\n=== CLES ORPHELINES REG ===")
    if not orp_reg.empty:
        print(orp_reg.to_string(index=False))
    else:
        print("Aucune clé orpheline REG.")

    # Score global
    score = score_global(df_comp)
    print(f"\n>>> SCORE GLOBAL D'ENRICHISSEMENT : {score:.1f}/100")
    if score >= 95:
        print("-> Enrichissement EXCELLENT")
    elif score >= 80:
        print("-> Enrichissement ACCEPTABLE")
    else:
        print("-> Enrichissement INSUFFISANT -- investiguer les orphelins")

    # Export rapport
    rapport = pd.concat([
        df_comp.assign(section="completude"),
        orp_dip.assign(section="orphelins_diplome") if not orp_dip.empty else pd.DataFrame(),
        orp_reg.assign(section="orphelins_reg")     if not orp_reg.empty else pd.DataFrame(),
    ], ignore_index=True)
    rapport.to_csv(OUTPUT_FILE, index=False)
    logger.info(f"Rapport exporté : {OUTPUT_FILE}")

    # =============================================================
    # REPONSES AUX QUESTIONS DE LA PHASE 02_05
    # =============================================================

    print(f"""
=== QUESTION 13 : Score global d'enrichissement ? ===
- Score obtenu : {score:.1f}/100
- libelle_diplome : 0% car DIPLOME absent de notre fichier source SALAAN.
  Ce n'est pas un problème de référentiel mais une limite de la source.
- nom_region_api : ~99.9% car seuls REG=99 (étranger) et NaN
  n'ont pas de correspondance dans l'API.
- Un taux inférieur à 80% signifierait que le référentiel est incomplet
  ou que les clés de jointure sont mal formatées (espaces, zéros manquants).
""")

    print("""
=== QUESTION 14 : Code DIPLOME dans SALAAN absent du référentiel ? ===
Actions correctives :
1. IDENTIFIER : df[df["libelle_diplome"].isna()]["DIPLOME"].value_counts()
   -> Lister tous les codes sans correspondance.
2. VERIFIER : consulter le dictionnaire officiel INSEE (Varmod_SALAAN)
   pour voir si ces codes sont valides ou erronés.
3. CORRIGER le référentiel SQLite :
   INSERT INTO diplome_ref VALUES ("8", "Autre diplome")
4. DOCUMENTER : noter dans le rapport qualité les codes ajoutés
   et leur source de définition.
5. RELANCER le pipeline de consolidation après correction.
""")

    # QUESTIONS DE SYNTHESE


    print("""
=== SYNTHESE S1 : Les 3 sources, formats et jointures ===
Source 1 : salaan_final.csv (CSV)
  -> Clé REG    : jointure LEFT sur REG avec Source 3
  -> Clé DIPLOME: jointure LEFT sur DIPLOME avec Source 2
  -> LEFT car on veut garder tous les individus même sans correspondance

Source 2 : salaires.db / source2_ref_diplome.csv (SQLite/CSV)
  -> Format : table relationnelle SQLite
  -> Clé    : code_diplome -> DIPLOME
  -> Type   : LEFT JOIN (préserve tous les individus)

Source 3 : source3_regions_api.csv (API REST -> CSV)
  -> Format : JSON normalisé en CSV via requests
  -> Clé    : code_reg -> REG
  -> Type   : LEFT JOIN (préserve tous les individus)
""")

    print("""
=== SYNTHESE S2 : Architecture ETL couches Raw/Clean/Gold ===
- Lab 1 = couche RAW -> CLEAN -> SILVER :
  * Raw    : données brutes INSEE (latin-1, types string)
  * Clean  : données filtrées (doublons, valeurs aberrantes)
  * Silver : données conformées avec libellés (salaan_final.csv)

- Lab 2 = couche SILVER -> GOLD :
  * On enrichit les données conformées avec des référentiels externes
  * Le fichier salaan_enrichi.csv est la couche GOLD
  * Prêt pour l'analyse (Lab 3) sans transformation supplémentaire

- Ce découpage illustre la medallion architecture :
  chaque couche ajoute de la valeur sans modifier les couches précédentes.
""")

    print("""
=== SYNTHESE S3 : SQLite vs API en production ===
SQLite (Source 2) :
  + Disponible hors-ligne, pas de dépendance réseau
  + Très rapide (lecture locale)
  + Contrôle total sur les données
  - Figé à sa création, nécessite une mise à jour manuelle
  - Ne reflète pas les changements officiels automatiquement
  -> Utiliser pour : référentiels stables (codes postaux, catégories)

API REST (Source 3) :
  + Toujours à jour (noms officiels, nouvelles régions)
  + Maintenu par une autorité externe (gouvernement)
  - Dépend de la disponibilité réseau
  - Peut changer sans préavis (breaking changes)
  - Limites de requêtes (rate limiting)
  -> Utiliser pour : données dynamiques (prix, météo, géographie)
""")

    print("""
=== SYNTHESE S4 : Jointure qui préserve tout ? ===
Une jointure OUTER (how="outer") préserve tous les individus
ET tous les codes du référentiel, même sans correspondance.

Ligne pandas :
df_outer = pd.merge(df, df_reg2, on="REG", how="outer")

Résultat : les lignes sans correspondance auront des NaN
dans les colonnes de l'autre source.
""")

    print("""
=== SYNTHESE S5 : Troisième source d'enrichissement proposée ===
Source proposée : Indice du coût de la vie par département (INSEE)
   Format : CSV ou API
   Clé de jointure : DEPT (département de l'établissement)
  - Intérêt : calculer le REVENU_CORRIGE = REVENU / indice_vie
    permettant de comparer les salaires réels entre Paris et province.
  
""")