import pandas as pd
import numpy as np
import logging
import os
from datetime import datetime

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
os.makedirs('output', exist_ok=True)

# Chargement
prive = pd.read_csv('data/prive_stats.csv', dtype=str)
ref   = pd.read_csv('data/ref_regions.csv', dtype=str)

prive['revenu_num']  = pd.to_numeric(prive['revenu_moyen_eur'], errors='coerce')
prive['nb_sal_num']  = pd.to_numeric(prive['nb_salaries'],      errors='coerce')

HORODATAGE = datetime.now().isoformat(timespec='seconds')

def creer_erreur(screen, enregistrement, severite, detail):
    return {
        'screen'         : screen,
        'horodatage'     : HORODATAGE,
        'enregistrement' : str(enregistrement),
        'severite'       : severite,
        'detail'         : detail
    }

erreurs = []


# SCREEN 1 : Propriétés de colonnes

masque_s1 = (
    prive['revenu_num'].notna()  & (prive['revenu_num'] > 0)   &
    prive['nb_sal_num'].notna()  & (prive['nb_sal_num'] > 0)   &
    prive['code_region'].notna() &
    prive['code_pcs'].isin({'3', '4', '5', '6'})
)
rejets_s1 = prive[~masque_s1].copy()
df_s1     = prive[masque_s1].copy()
logging.info(f"Screen 1 (colonnes) : {len(rejets_s1)} rejet(s), {len(df_s1)} valides")

for _, row in rejets_s1.iterrows():
    if pd.isna(row['revenu_num']) or row['revenu_num'] <= 0:
        detail = f"revenu_moyen_eur invalide : {row['revenu_moyen_eur']}"
    elif pd.isna(row['nb_sal_num']) or row['nb_sal_num'] <= 0:
        detail = f"nb_salaries invalide : {row['nb_salaries']}"
    elif pd.isna(row['code_region']):
        detail = "code_region manquant"
    else:
        detail = f"code_pcs hors champ : {row['code_pcs']}"
    erreurs.append(creer_erreur('Screen1_colonnes', row['code_region'], 'Moyenne', detail))


# SCREEN 2 : Intégrité référentielle

df_s2_merge = pd.merge(
    df_s1, ref,
    left_on='code_region', right_on='code_insee',
    how='left', indicator=True
)
rejets_s2 = df_s2_merge[df_s2_merge['_merge'] == 'left_only']
df_s2     = df_s2_merge[df_s2_merge['_merge'] == 'both']
logging.info(f"Screen 2 (référentiel) : {len(rejets_s2)} orphelin(s)")

for _, row in rejets_s2.iterrows():
    erreurs.append(creer_erreur(
        'Screen2_referentiel',
        row['code_region'],
        'Haute',
        f"code_region '{row['code_region']}' absent du référentiel"
    ))


# SCREEN 3 : Règle métier

masque_s3 = ~(
    (df_s2['revenu_num'] > 150_000) | (df_s2['nb_sal_num'] < 5)
)
rejets_s3 = df_s2[~masque_s3].copy()
df_s3     = df_s2[masque_s3].copy()
logging.info(f"Screen 3 (métier) : {len(rejets_s3)} rejet(s)")

for _, row in rejets_s3.iterrows():
    raison = ('Revenu abusif' if row['revenu_num'] > 150_000
              else 'Cellule trop petite (anonymat)')
    erreurs.append(creer_erreur(
        'Screen3_metier',
        row['code_region'],
        'Basse',
        f"{raison} : revenu={row['revenu_num']}, nb={row['nb_sal_num']}"
    ))


# Error Event Fact Table

if erreurs:
    error_event_fact = pd.DataFrame(erreurs)
    error_event_fact.to_csv('output/error_event_fact.csv', sep=';', index=False)
    print("\n=== Error Event Fact Table ===")
    print(error_event_fact.to_string(index=False))
else:
    logging.info("Aucune erreur détectée.")

# Export données valides
cols_valides = ['code_region', 'libelle', 'code_pcs', 'nb_salaries', 'revenu_moyen_eur']
cols_present = [c for c in cols_valides if c in df_s3.columns]
df_s3[cols_present].to_csv('output/prive_stats_valide.csv', index=False)
logging.info(f"Données valides : {len(df_s3)} lignes -> output/prive_stats_valide.csv")


# REPONSES AUX QUESTIONS

print("""
 QUESTION 1 : 
- Le Screen 1 filtre les lignes avec des valeurs invalides
  (revenu négatif, code manquant, PCS hors champ).
- Si on applique le Screen 2 sur des lignes avec revenu=-500,
  on gaspille des ressources à chercher dans le référentiel
  une ligne qu'on va rejeter de toute façon.

""")

print("""
QUESTION 2 : 
- Rejet filtre pandas : la valeur existe mais ne respecte pas
  une règle définie dans le code (ex: revenu <= 0).
  donc Problème de QUALITE de la donnée source.

- Orphelin merge : la valeur existe et est valide dans sa source
  mais n'a pas de correspondance dans le référentiel
  donc Problème de CONFORMITE inter-sources.

- La distinction est importante : un orphelin peut devenir valide
  si on enrichit le référentiel, un rejet filtre nécessite
  une correction à la source.
""")

print("""
QUESTION 3 : 
(a) revenu_moyen_eur = -500
    -> Screen 1 : Propriété de colonne (valeur négative)
    -> Sévérité : Moyenne (valeur impossible physiquement)

(b) code_region = '99'
    -> Screen 2 : Orphelin référentiel (code absent du ref)
    -> Sévérité : Haute (intégrité référentielle brisée)
    -> Note : peut aussi passer Screen 1 si revenu > 0

(c) nb_salaries = 2 mais cellule statistique publiée
    -> Screen 3 : Règle métier (anonymat insuffisant)
    -> Sévérité : Basse (donnée valide mais risque légal)
""")

print("""
QUESTION 4 : 
- Ce n'est pas une erreur de format ou de valeur :
  nb_salaries=2 est une valeur parfaitement valide techniquement.
- C'est une règle METIER car elle découle d'une obligation légale :
  le secret statistique (loi informatique et libertés, RGPD)
  interdit de publier des statistiques sur moins de 5 individus
  car on pourrait identifier des personnes spécifiques.
""")