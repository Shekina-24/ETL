"""
00_master.py -- Orchestrateur ETL - Pipeline SALAAN
Appelle les 4 etapes dans l'ordre et produit un rapport de synthese.
Usage : python 00_master.py [--nrows <n>]
"""
import argparse, logging, time, os
import pandas as pd

from etl_01_extraction import charger_csv
from etl_02_profiling  import profiler, analyser_distribution
from etl_03_cleaning   import nettoyer
from etl_04_conforming import conformer

logging.basicConfig(level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S")
logger = logging.getLogger("master")


def creer_arborescence():
    for d in ["sources", "data/raw", "data/profiling", "data/clean", "data/output"]:
        os.makedirs(d, exist_ok=True)


def pipeline_etl(nrows: int = None) -> dict:
    """Execute le pipeline ETL complet et retourne un rapport de synthese."""
    rapport = {}
    debut_global = time.time()
    creer_arborescence()

    # ETAPE 1 : EXTRACTION
    logger.info("=" * 55)
    logger.info("ETAPE 1/4 : EXTRACTION")
    t0 = time.time()
    df_raw = charger_csv("FD_SALAAN_2022.csv", "data/raw/salaan_raw.csv")
    if nrows:
        df_raw = df_raw.head(nrows)
    rapport["extraction"] = {
        "lignes"   : len(df_raw),
        "colonnes" : df_raw.shape[1],
        "duree_s"  : round(time.time() - t0, 2),
    }

    # ETAPE 2 : PROFILING
    logger.info("=" * 55)
    logger.info("ETAPE 2/4 : DATA DISCOVERY & PROFILING")
    t0 = time.time()
    rp = profiler(df_raw)
    rp.to_csv("data/profiling/rapport_profiling.csv", index=False)
    for col in ["SEXE", "CS", "A38"]:
        if col in df_raw.columns:
            analyser_distribution(df_raw, col)
    rapport["profiling"] = {
        "cols_avec_nulls" : int((rp["nb_nulls"] > 0).sum()),
        "duree_s"         : round(time.time() - t0, 2),
    }

    # ETAPE 3 : CLEANING
    logger.info("=" * 55)
    logger.info("ETAPE 3/4 : CLEANING")
    t0 = time.time()
    df_clean = nettoyer(df_raw)
    df_clean.to_csv("data/clean/salaan_clean.csv", index=False)
    rapport["cleaning"] = {
        "lignes_entree"  : len(df_raw),
        "lignes_sortie"  : len(df_clean),
        "taux_retention" : f"{len(df_clean)/len(df_raw)*100:.1f}%",
        "duree_s"        : round(time.time() - t0, 2),
    }

    # ETAPE 4 : CONFORMING
    logger.info("=" * 55)
    logger.info("ETAPE 4/4 : CONFORMING")
    t0 = time.time()
    df_final = conformer(df_clean)
    df_final.to_csv("data/output/salaan_final.csv", index=False)
    rapport["conforming"] = {
        "cols_ajoutees"  : df_final.shape[1] - df_clean.shape[1],
        "lignes_finales" : len(df_final),
        "duree_s"        : round(time.time() - t0, 2),
    }

    rapport["duree_totale_s"] = round(time.time() - debut_global, 2)
    return rapport


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Pipeline ETL SALAAN INSEE 2022")
    parser.add_argument("--nrows", type=int, default=None,
                        help="Nombre de lignes (mode test)")
    args = parser.parse_args()

    rapport = pipeline_etl(args.nrows)

    print("\n" + "=" * 55)
    print("RAPPORT DE SYNTHESE DU PIPELINE ETL - SALAAN")
    print("=" * 55)
    for etape, infos in rapport.items():
        if isinstance(infos, dict):
            print(f"\n[{etape.upper()}]")
            for k, v in infos.items():
                print(f"  {k:<28} {v}")
        else:
            print(f"\nDurée totale : {infos} secondes")
    print("=" * 55)