import pandas as pd
import numpy as np
import os

os.makedirs('data', exist_ok=True)

# Chargement depuis salaan_final.csv (notre fichier Lab 1)
print("Chargement de salaan_final.csv...")
df = pd.read_csv('data/output/salaan_final.csv', dtype=str, low_memory=False)
print(f"Lignes chargées : {len(df):,}")

# Filtrage : PCS valides et REVENU > 0
df['REVENU_num'] = pd.to_numeric(df['REVENU'], errors='coerce')
df = df[
    df['PCS'].astype(str).str[0].isin(['3', '4', '5', '6']) &
    df['REG'].notna() &
    (df['REVENU_num'] > 0)
].copy()
print(f"Après filtrage : {len(df):,} lignes")

# PCS simplifié (premier chiffre)
df['PCS_simple'] = df['PCS'].astype(str).str[0]

# === Abréviations région ===
MAP_REG_ABBREV = {
    '11': 'IDF', '24': 'CVL', '27': 'BFC', '28': 'NOR',
    '32': 'HDF', '44': 'GES', '52': 'PDL', '53': 'BRE',
    '75': 'NAQ', '76': 'OCC', '84': 'ARA', '93': 'PAC'
}

# === SI Secteur Privé === (O = privé dans notre fichier)
prive = df[df['SECT'] == 'O'].copy()
agg_prive = (
    prive
    .groupby(['REG', 'PCS_simple'])
    .agg(
        nb_salaries  = ('REVENU_num', 'count'),
        revenu_moyen_eur = ('REVENU_num', 'mean')
    )
    .reset_index()
    .rename(columns={'REG': 'code_region', 'PCS_simple': 'code_pcs'})
)
agg_prive['revenu_moyen_eur'] = agg_prive['revenu_moyen_eur'].round(0).astype(int)

# Anomalie intentionnelle
anomalie = pd.DataFrame([{
    'code_region': '99', 'code_pcs': '3',
    'nb_salaries': 42, 'revenu_moyen_eur': -500
}])
agg_prive_anomalie = pd.concat([agg_prive, anomalie], ignore_index=True)
agg_prive_anomalie.to_csv('data/prive_stats.csv', index=False)

# === SI Fonction Publique === (A = administration publique)
fp = df[df['SECT'] == 'A'].copy()
fp['REG_ABBREV'] = fp['REG'].map(MAP_REG_ABBREV)
fp = fp[fp['REG_ABBREV'].notna()]
agg_fp = (
    fp
    .groupby(['REG_ABBREV', 'PCS_simple'])
    .agg(
        nb_agents        = ('REVENU_num', 'count'),
        salaire_moyen_eur = ('REVENU_num', 'mean')
    )
    .reset_index()
    .rename(columns={'REG_ABBREV': 'abrev_region', 'PCS_simple': 'code_pcs'})
)
agg_fp['salaire_moyen_eur'] = agg_fp['salaire_moyen_eur'].round(0).astype(int)
agg_fp.to_csv('data/fp_stats.csv', index=False)

# === Référentiel régions ===
ref_regions = pd.DataFrame([
    {'code_insee': '11', 'abreviation': 'IDF', 'libelle': 'Ile-de-France'},
    {'code_insee': '24', 'abreviation': 'CVL', 'libelle': 'Centre-Val de Loire'},
    {'code_insee': '27', 'abreviation': 'BFC', 'libelle': 'Bourgogne-Franche-Comte'},
    {'code_insee': '28', 'abreviation': 'NOR', 'libelle': 'Normandie'},
    {'code_insee': '32', 'abreviation': 'HDF', 'libelle': 'Hauts-de-France'},
    {'code_insee': '44', 'abreviation': 'GES', 'libelle': 'Grand Est'},
    {'code_insee': '52', 'abreviation': 'PDL', 'libelle': 'Pays de la Loire'},
    {'code_insee': '53', 'abreviation': 'BRE', 'libelle': 'Bretagne'},
    {'code_insee': '75', 'abreviation': 'NAQ', 'libelle': 'Nouvelle-Aquitaine'},
    {'code_insee': '76', 'abreviation': 'OCC', 'libelle': 'Occitanie'},
    {'code_insee': '84', 'abreviation': 'ARA', 'libelle': 'Auvergne-Rhone-Alpes'},
    {'code_insee': '93', 'abreviation': 'PAC', 'libelle': 'Provence-Alpes-Cote-d-Azur'},
])
ref_regions.to_csv('data/ref_regions.csv', index=False)

# === Référentiel PCS ===
ref_pcs = pd.DataFrame([
    {'code_pcs': '3', 'libelle_pcs': 'Cadres'},
    {'code_pcs': '4', 'libelle_pcs': 'Professions intermediaires'},
    {'code_pcs': '5', 'libelle_pcs': 'Employes'},
    {'code_pcs': '6', 'libelle_pcs': 'Ouvriers'},
])
ref_pcs.to_csv('data/ref_pcs.csv', index=False)

print("\nTous les fichiers sources générés :")
print(f"data/prive_stats.csv  ({len(agg_prive_anomalie)} lignes)")
print(f"data/fp_stats.csv     ({len(agg_fp)} lignes)")
print(f"data/ref_regions.csv  (12 lignes)")
print(f"data/ref_pcs.csv      (4 lignes)")