# 02_03_api.py -- Source 3 : API geo.api.gouv.fr (regions)
# Sortie : data/output/source3_regions_api.csv
import requests
import pandas as pd
import sqlite3
import os, time, logging

logging.basicConfig(level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

BASE_URL   = "https://geo.api.gouv.fr"
DB_PATH    = "ref/salaires.db"
OUTPUT_DIR = "data/output"


def get_region(code_reg: str, session: requests.Session) -> dict:
    url    = f"{BASE_URL}/regions/{code_reg}"
    params = {"fields": "nom,code"}
    try:
        resp = session.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        logger.info(f"REG {code_reg} : {data.get('nom', '?')}")
        return data
    except requests.exceptions.Timeout:
        logger.error(f"REG {code_reg} : timeout")
        return {}
    except requests.exceptions.RequestException as e:
        logger.error(f"REG {code_reg} : erreur -> {e}")
        return {}


def collecter_regions(codes_reg: list, delai_s: float = 0.3) -> pd.DataFrame:
    rows = []
    with requests.Session() as session:
        session.headers.update({"Accept": "application/json"})
        for code_reg in sorted(codes_reg):
            data = get_region(code_reg, session)
            if data:
                rows.append({
                    "code_reg"       : data.get("code", code_reg),
                    "nom_region_api" : data.get("nom", ""),
                })
            else:
                rows.append({"code_reg": code_reg, "nom_region_api": ""})
            time.sleep(delai_s)
    return pd.DataFrame(rows)


def comparer_api_sqlite(df_api: pd.DataFrame,
                         df_sql: pd.DataFrame) -> None:
    df_m = pd.merge(
        df_api,
        df_sql.rename(columns={"nom_region": "nom_region_sql"}),
        on="code_reg", how="outer"
    )
    diff = df_m[
        df_m["nom_region_api"].fillna("").str.strip() !=
        df_m["nom_region_sql"].fillna("").str.strip()
    ]
    if diff.empty:
        logger.info("API et SQLite cohérents sur les noms de régions")
    else:
        logger.warning(f"{len(diff)} différences API/SQLite :")
        print(diff[["code_reg", "nom_region_api", "nom_region_sql"]].to_string(index=False))


if __name__ == "__main__":
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Lire les codes REG uniques depuis agg_region.csv
    agg_path = os.path.join(OUTPUT_DIR, "agg_region.csv")
    if os.path.exists(agg_path):
        df_agg    = pd.read_csv(agg_path, dtype={"REG": str})
        codes_reg = (df_agg["REG"].dropna()
                                  .str.strip()
                                  .unique()
                                  .tolist())
        # On retire les codes hors référentiel (99, NAN)
        codes_reg = [c for c in codes_reg if c.isdigit() and c != "99"]
        logger.info(f"{len(codes_reg)} régions uniques dans agg_region")
    else:
        codes_reg = ["11","24","27","28","32","44","52","53",
                     "75","76","84","93","94"]
        logger.warning("agg_region.csv introuvable, codes par défaut utilisés")

    # Collecter via API
    df_api = collecter_regions(codes_reg, delai_s=0.3)

    # Comparer avec SQLite
    if os.path.exists(DB_PATH):
        conn   = sqlite3.connect(DB_PATH)
        df_sql = pd.read_sql(
            "SELECT code_reg, nom_region FROM region_ref",
            conn, dtype={"code_reg": str})
        conn.close()
        comparer_api_sqlite(df_api, df_sql)

    print(f"\nRégions collectées via API ({len(df_api)}) :")
    print(df_api.to_string(index=False))

    # Exporter en CSV
    out = os.path.join(OUTPUT_DIR, "source3_regions_api.csv")
    df_api.to_csv(out, index=False)
    logger.info(f"Sauvegarde : {out}")

    # =============================================================
    # REPONSES AUX QUESTIONS DE LA PHASE 02_03
    # =============================================================

    print("""
=== QUESTION 7 : Que fait resp.raise_for_status() ? ===
- raise_for_status() lève une exception HTTPError si le code HTTP
  de la réponse indique une erreur (4xx ou 5xx).
- Sans cet appel, une réponse 404 (région introuvable) serait
  considérée comme un succès et resp.json() retournerait un message
  d'erreur au lieu des données attendues, sans aucun avertissement.
- Exemple : REG=99 n'existe pas dans l'API -> 404 -> raise_for_status()
  lève une RequestException -> on retourne {} et on logge l'erreur.
""")

    print("""
=== QUESTION 8 : Stratégie pour les différences API vs SQLite ? ===
- Les différences peuvent venir d'apostrophes, tirets ou accents
  (ex: "Provence-Alpes-Côte d'Azur" vs "Provence-Alpes-Cote d'Azur").
- Stratégie recommandée :
  * L'API est la SOURCE DE VÉRITÉ car elle est maintenue par le
    gouvernement et mise à jour automatiquement.
  * SQLite est le BACKUP hors-ligne en cas d'indisponibilité de l'API.
  * En cas de différence, on utilise le nom de l'API et on met à jour
    SQLite avec : UPDATE region_ref SET nom_region = ? WHERE code_reg = ?
  * On peut normaliser les deux sources avant comparaison :
    .str.lower().str.normalize('NFD') pour ignorer accents et casse.
""")

    print("""
=== QUESTION 9 : requests.Session() vs requests.get() direct ? ===
- requests.get() crée une nouvelle connexion TCP à chaque appel.
  Pour 18 régions, cela représente 18 connexions TCP distinctes.

- requests.Session() maintient une connexion persistante (keep-alive)
  et réutilise la même connexion pour toutes les requêtes.
  Avantages :
  * Moins de latence (pas de handshake TCP à chaque requête)
  * Les headers communs (Accept, User-Agent) sont définis une seule fois
  * Meilleure gestion des cookies et de l'authentification
  * Réduction de la charge sur le serveur de l'API
  * Performance améliorée de 20 à 40% sur de nombreuses requêtes
""")