import pandas as pd
import logging
import os

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
os.makedirs('output', exist_ok=True)

# Chargement
prive = pd.read_csv('data/prive_stats.csv',  dtype=str)
fp    = pd.read_csv('data/fp_stats.csv',      dtype=str)
ref   = pd.read_csv('data/ref_regions.csv',   dtype=str)

# Conversion numérique
prive['nb_salaries']      = pd.to_numeric(prive['nb_salaries'],      errors='coerce')
prive['revenu_moyen_eur'] = pd.to_numeric(prive['revenu_moyen_eur'], errors='coerce')
fp['nb_agents']           = pd.to_numeric(fp['nb_agents'],           errors='coerce')
fp['salaire_moyen_eur']   = pd.to_numeric(fp['salaire_moyen_eur'],   errors='coerce')

# --- Etape A : Conformer le SI Privé ---
df_prive_conf = pd.merge(
    prive, ref,
    left_on='code_region', right_on='code_insee',
    how='left', indicator=True
)

non_resolus_prive = df_prive_conf[df_prive_conf['_merge'] == 'left_only']
if len(non_resolus_prive) > 0:
    logging.warning(f"SI Privé : {len(non_resolus_prive)} région(s) non résolue(s) : "
                    f"{non_resolus_prive['code_region'].tolist()}")

df_prive_conf = df_prive_conf[df_prive_conf['_merge'] == 'both'][[
    'code_insee', 'libelle', 'code_pcs',
    'nb_salaries', 'revenu_moyen_eur'
]].copy()
df_prive_conf['secteur']          = 'Prive'
df_prive_conf['salaire_moyen_eur'] = None
logging.info(f"SI Privé conformé : {len(df_prive_conf)} lignes")

# --- Etape B : Conformer le SI Fonction Publique ---
df_fp_conf = pd.merge(
    fp, ref,
    left_on='abrev_region', right_on='abreviation',
    how='left', indicator=True
)

non_resolus_fp = df_fp_conf[df_fp_conf['_merge'] == 'left_only']
if len(non_resolus_fp) > 0:
    logging.warning(f"SI FP : {len(non_resolus_fp)} région(s) non résolue(s)")

df_fp_conf = df_fp_conf[df_fp_conf['_merge'] == 'both'][[
    'code_insee', 'libelle', 'code_pcs',
    'nb_agents', 'salaire_moyen_eur'
]].copy()
df_fp_conf['secteur']          = 'FP'
df_fp_conf['nb_salaries']      = df_fp_conf['nb_agents']
df_fp_conf['revenu_moyen_eur'] = None
df_fp_conf = df_fp_conf.rename(columns={'nb_agents': 'nb_agents_orig'})
logging.info(f"SI FP conformé : {len(df_fp_conf)} lignes")

# --- Etape C : Fusionner les deux flux ---
dim_region = pd.concat([df_prive_conf, df_fp_conf], ignore_index=True)

print("\n=== Dimension Région conformée (10 premières lignes) ===")
print(dim_region.head(10).to_string(index=False))
print(f"\nLignes totales      : {len(dim_region)}")
print(f"code_insee NULL     : {dim_region['code_insee'].isna().sum()}")
print(f"Secteurs distincts  : {dim_region['secteur'].unique()}")

# Export
dim_region.to_csv('output/dim_region_conforme.csv', sep=';', index=False)
logging.info("Export -> output/dim_region_conforme.csv")


# REPONSES AUX QUESTIONS

print("""
QUESTION 1 : 
- how='inner' ne garderait que les lignes avec correspondance dans
  les deux sources -> on perdrait silencieusement les orphelins.
- how='left' conserve TOUTES les lignes de la source principale
  et produit des NaN pour les non-résolus -> on peut les détecter,
  les loguer et décider de leur traitement (rejet, flag, etc.).
- 
""")

print("""
 QUESTION 2 : 
- Une valeur NaN dans code_insee signifie que le code_region
  du SI Privé n'existe pas dans le référentiel ref_regions.csv.
- Exemples dans notre dataset :
  * code_region='99' -> étranger, absent du référentiel français
  * code_region='NAN' -> valeur manquante non renseignée
  * codes DOM (01, 02, 03, 04) -> absents de notre référentiel de 12 régions

""")

print("""
QUESTION 3 : 
- pd.merge() : jointure sur une clé commune -> combine des colonnes
  de deux sources qui partagent des identifiants communs.
  Résultat : même nombre de lignes (inner) ou plus (outer).

- pd.concat() : empilement vertical ou horizontal -> assemble des
  sources qui ont la même structure de colonnes.
  Résultat : nombre de lignes = somme des deux sources.

- Ici on utilise concat() car Privé et FP ont la même structure
  après conformisation -> on les empile, pas on les joint.
""")

print("""
 QUESTION 4 : 
- Une concaténation brute mélangerait '11' et 'IDF' dans la même
  colonne. Donc impossible de faire des analyses croisées.
- dim_region_conforme.csv apporte :
  * Un identifiant unique commun (code_insee) pour toutes les lignes
  * Un libellé homogène (libelle INSEE officiel)
  * Une colonne secteur pour distinguer les sources
  * Des colonnes harmonisées (nb_salaries pour les deux secteurs)
-.
""")