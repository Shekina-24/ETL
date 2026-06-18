# 02_02_sql.py -- Source 2 : base SQLite de reference (diplomes, regions)
# Sortie : ref/salaires.db + data/output/source2_ref_diplome.csv
import sqlite3
import pandas as pd
import os, logging

logging.basicConfig(level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

DB_PATH    = "ref/salaires.db"
OUTPUT_DIR = "data/output"

# Referentiel DIPLOME (codes INSEE SALAAN 2022)
DIPLOME_DATA = [
    ("0", "Aucun diplome"),
    ("1", "CEP (certificat etudes primaires)"),
    ("2", "BEPC, brevet des colleges"),
    ("3", "CAP, BEP, brevet professionnel"),
    ("4", "Baccalaureat general ou technologique"),
    ("5", "Baccalaureat professionnel"),
    ("6", "BTS, DUT, Deug (bac+2)"),
    ("7", "Licence et superieur (bac+3 et plus)"),
]

# Referentiel REGION (codes INSEE regions)
REGION_DATA = [
    ("11", "Ile-de-France"),    ("24", "Centre-Val de Loire"),
    ("27", "Bourgogne-Franche-Comte"), ("28", "Normandie"),
    ("32", "Hauts-de-France"),  ("44", "Grand Est"),
    ("52", "Pays de la Loire"), ("53", "Bretagne"),
    ("75", "Nouvelle-Aquitaine"), ("76", "Occitanie"),
    ("84", "Auvergne-Rhone-Alpes"), ("93", "Provence-Alpes-Cote d'Azur"),
    ("94", "Corse"),            ("01", "Guadeloupe"),
    ("02", "Martinique"),       ("03", "Guyane"),
    ("04", "La Reunion"),       ("06", "Mayotte"),
]


def creer_base(conn: sqlite3.Connection) -> None:
    cursor = conn.cursor()
    # Création table diplome_ref
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS diplome_ref (
            code_diplome TEXT PRIMARY KEY,
            libelle      TEXT NOT NULL
        )""")
    # Création table region_ref
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS region_ref (
            code_reg   TEXT PRIMARY KEY,
            nom_region TEXT NOT NULL
        )""")
    # Insertion des données
    cursor.executemany(
        "INSERT OR REPLACE INTO diplome_ref VALUES (?,?)", DIPLOME_DATA)
    cursor.executemany(
        "INSERT OR REPLACE INTO region_ref VALUES (?,?)", REGION_DATA)
    conn.commit()
    logger.info("Base SQLite initialisée : diplome_ref et region_ref")


def lire_diplome_ref(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql(
        "SELECT * FROM diplome_ref ORDER BY code_diplome", conn)


def lire_region_ref(conn: sqlite3.Connection) -> pd.DataFrame:
    return pd.read_sql(
        "SELECT * FROM region_ref ORDER BY code_reg", conn)


def ecrire_dataframe_sql(df: pd.DataFrame,
                          conn: sqlite3.Connection,
                          table: str) -> None:
    df.to_sql(table, conn, if_exists="replace", index=False)
    logger.info(f"DataFrame écrit dans '{table}' ({len(df)} lignes)")


if __name__ == "__main__":
    os.makedirs("ref", exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    creer_base(conn)

    # Lire et afficher les référentiels
    df_dip = lire_diplome_ref(conn)
    print("\nRéférentiel DIPLOME :")
    print(df_dip.to_string(index=False))

    df_reg = lire_region_ref(conn)
    print("\nRéférentiel REGION (SQLite) :")
    print(df_reg.to_string(index=False))

    # Exporter en CSV
    df_dip.to_csv(os.path.join(OUTPUT_DIR, "source2_ref_diplome.csv"), index=False)
    df_reg.to_csv(os.path.join(OUTPUT_DIR, "source2_ref_region.csv"),  index=False)
    logger.info("Référentiels exportés en CSV")

    conn.close()
    logger.info("Connexion SQLite fermée.")

    
    # REPONSES AUX QUESTIONS DE LA PHASE 02_02
    

    # QUESTION 4 :
    # Différence entre if_exists="replace" et if_exists="append" ?
    print("""
=== QUESTION 4 : replace vs append dans df.to_sql() ? ===
- if_exists="replace" : supprime la table existante et la recrée
  entièrement avec les nouvelles données.
  RISQUE : si d'autres tables ont une clé étrangère vers cette table,
  elles se retrouvent avec des références invalides (intégrité brisée).

- if_exists="append" : ajoute les nouvelles lignes à la table existante
  sans supprimer les données précédentes.
  RISQUE : peut créer des doublons si on relance le script plusieurs fois.

- Pour un référentiel comme diplome_ref, on utilise "replace" car
  on veut toujours repartir d'un état propre et connu.
""")

    # QUESTION 5 :
    # Pourquoi SQLite plutôt qu'un dictionnaire Python ?
    print("""
=== QUESTION 5 : SQLite vs dictionnaire Python codé en dur ? ===
- Un dictionnaire Python est perdu à chaque exécution et ne peut pas
  être mis à jour sans modifier le code source.

- SQLite offre plusieurs avantages en production :
  * Persistance : les données survivent entre les exécutions
  * Modifiable sans toucher au code (UPDATE SQL direct)
  * Interrogeable avec des requêtes SQL complexes (JOIN, WHERE...)
  * Partageable entre plusieurs scripts et utilisateurs
  * Versionnable : on peut suivre l'historique des modifications
  * Scalable : peut contenir des millions de codes sans ralentir

- En production, un référentiel SQLite peut être remplacé par
  PostgreSQL ou MySQL sans changer la logique métier.
""")

    # QUESTION 6 :
    # Les DOM (REG 01 à 06) sont-ils dans salaan_final.csv ?
    print("""
=== QUESTION 6 : Les DOM (REG 01 à 06) dans salaan_final.csv ? ===
- D'après notre agrégation par région (agg_region.csv), on voit :
  * REG=01 (Guadeloupe)  : 11,696 individus  présent
  * REG=02 (Martinique)  : 11,937 individus  présent
  * REG=03 (Guyane)      :  6,513 individus  présent
  * REG=04 (La Réunion)  : 26,290 individus  présent
  * REG=06 (Mayotte)     : absent ou très peu
  * REG=99               :  2,764 individus (étranger, hors référentiel)

- Pour vérifier :
  df["REG"].value_counts(dropna=False)
  ou consulter agg_region.csv directement.

- Les DOM sont donc bien présents et seront joints correctement
  avec le référentiel region_ref de la base SQLite.
""")