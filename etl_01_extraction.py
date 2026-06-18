"""
01_extraction.py -- Phase ETL : EXTRACTION
Source : FD_SALAAN_2022.csv (fichier local)
Sortie : data/raw/salaan_raw.csv (UTF-8)
"""
import os, zipfile, logging, urllib.request
import pandas as pd

logging.basicConfig(level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S")
logger = logging.getLogger(__name__)

SOURCE_URL  = "https://www.insee.fr/fr/statistiques/fichier/8287396/FD_SALAAN_2022_csv.zip"
SOURCE_ZIP  = "sources/FD_SALAAN_2022_csv.zip"
EXTRACT_DIR = "sources/"
OUTPUT_FILE = "data/raw/salaan_raw.csv"


def telecharger_si_absent(url: str, dest: str) -> None:
    """Telecharge l'archive ZIP si elle n'est pas deja presente."""
    if not os.path.exists(dest):
        logger.info(f"Téléchargement depuis {url}...")
        urllib.request.urlretrieve(url, dest)
        logger.info(f"Sauvegarde : {dest}")
    else:
        logger.info(f"Fichier déjà présent : {dest}")


def extraire_zip(zip_path: str, extract_dir: str) -> str:
    """Dezippe l'archive et retourne le chemin du CSV extrait."""
    with zipfile.ZipFile(zip_path, 'r') as z:
        membres = z.namelist()
        csv_membre = next(m for m in membres if m.endswith(".csv"))
        z.extract(csv_membre, extract_dir)
        chemin = os.path.join(extract_dir, csv_membre)
        logger.info(f"CSV extrait : {chemin}")
        return chemin


def charger_csv(csv_path: str, output: str) -> pd.DataFrame:
    """Lit le CSV INSEE et le sauvegarde en UTF-8 pour les etapes suivantes."""
    os.makedirs(os.path.dirname(output), exist_ok=True)
    df = pd.read_csv(csv_path, sep=";", encoding="latin-1", dtype=str, low_memory=False)
    logger.info(f"{len(df):,} lignes x {df.shape[1]} colonnes chargées")
    logger.info(f"Colonnes : {list(df.columns)}")
    df.to_csv(output, index=False, encoding="utf-8")
    logger.info(f"Sauvegarde : {output}")
    return df


if __name__ == "__main__":
    os.makedirs("sources", exist_ok=True)

    # Comme tu as déjà le CSV, on l'utilise directement
    df_raw = charger_csv("FD_SALAAN_2022.csv", OUTPUT_FILE)

    print(df_raw.head())
    print(df_raw.shape)
    print(df_raw.dtypes)
    print(df_raw.sample(3))



# REPONSES AUX QUESTIONS DE LA PHASE 1 - EXTRACTION


# QUESTION 1 :
# Pourquoi charger toutes les colonnes avec dtype=str à l'extraction
# plutôt que de laisser pandas inférer les types ?
# Quel risque évite-t-on pour les codes comme REG ou PCS ?

# Réponse :
# - Si on laisse pandas inférer les types, il convertit automatiquement
#   les colonnes qui ressemblent à des nombres en int ou float.
# - Or des codes comme REG ("11", "24", "93") ou PCS ("03", "06") sont
#   des identifiants textuels, pas des nombres.
# - Exemple : REG="11" chargé en int devient 11, on perd le zéro initial
#   et les comparaisons de chaînes comme df["REG"] == "11" échouent.
# - Avec dtype=str, on préserve exactement ce qui est dans le fichier
#   et on évite toute perte d'information lors de l'extraction.
#   La conversion de type se fait uniquement à l'étape Transform,
#   de façon explicite et contrôlée.

# QUESTION 2 :
# Quelle différence fondamentale y a-t-il entre ce dataset (SALAAN)
# et une statistique agrégée par commune ?
# Quel phénomène peut-on étudier qu'on ne pouvait pas étudier
# avec des statistiques communales ?
#
# Réponse :
# - Une statistique agrégée par commune donne une valeur résumée
#   (ex: revenu moyen de la commune) -> on perd l'information individuelle.
# - SALAAN contient des microdata : chaque ligne = un salarié anonymisé.
#   On conserve toute la variabilité individuelle.
# - Avec SALAAN on peut étudier :
#   * Les inégalités de revenus au sein d'une même catégorie (dispersion)
#   * Les écarts de salaire hommes/femmes à poste équivalent
#   * L'effet du temps partiel sur le revenu annuel
#   * La distribution des salaires par tranche d'âge et diplôme
#   Ces analyses sont impossibles avec des données agrégées car
#   l'agrégation efface la variabilité individuelle (paradoxe de Simpson).

# QUESTION 3 :
# Que fait df.sample(3) par rapport à df.head(3) ?
# Dans quel cas préférer l'un ou l'autre pour vérifier
# la qualité d'une extraction ?
#
# Réponse :
# - df.head(3) retourne toujours les 3 PREMIERES lignes du fichier.
#   Problème : les premières lignes peuvent être non représentatives
#   (ex: dans SALAAN, les premières lignes ont beaucoup de NaN).
# - df.sample(3) retourne 3 lignes choisies ALEATOIREMENT dans tout
#   le dataset -> bien plus représentatif de l'ensemble des données.
# - On préfère df.head(3) pour vérifier que les en-têtes et les
#   premiers enregistrements sont bien lus (format, séparateur).
# - On préfère df.sample(3) pour vérifier la qualité globale
#   de l'extraction : types, valeurs manquantes, diversité des données.