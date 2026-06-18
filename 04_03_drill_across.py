import pandas as pd
import logging
import os

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
os.makedirs('output', exist_ok=True)

# Chargement
dim = pd.read_csv('output/dim_region_conforme.csv', sep=';', dtype=str)

# Conversion numérique
dim['revenu_moyen_eur']   = pd.to_numeric(dim['revenu_moyen_eur'],   errors='coerce')
dim['salaire_moyen_eur']  = pd.to_numeric(dim['salaire_moyen_eur'],  errors='coerce')
dim['nb_salaries']        = pd.to_numeric(dim['nb_salaries'],        errors='coerce')

logging.info(f"Lignes par secteur :\n{dim['secteur'].value_counts().to_string()}")

# --- Etape A : Agrégation Secteur Privé ---
prive     = dim[dim['secteur'] == 'Prive'].copy()
agg_prive = (
    prive
    .groupby(['code_insee', 'code_pcs'])
    .agg(
        revenu_prive   = ('revenu_moyen_eur', 'mean'),
        effectif_prive = ('nb_salaries',      'sum')
    )
    .reset_index()
)
logging.info(f"Agrégation Privé : {len(agg_prive)} cellules REG x PCS")

# --- Etape B : Agrégation Fonction Publique ---
fp     = dim[dim['secteur'] == 'FP'].copy()
agg_fp = (
    fp
    .groupby(['code_insee', 'code_pcs'])
    .agg(
        salaire_fp   = ('salaire_moyen_eur', 'mean'),
        effectif_fp  = ('nb_salaries',       'sum')
    )
    .reset_index()
)
logging.info(f"Agrégation FP : {len(agg_fp)} cellules REG x PCS")

# --- Etape C : Drill Across ---
drill = pd.merge(
    agg_prive, agg_fp,
    on=['code_insee', 'code_pcs'],
    how='outer'
)

drill['ecart_prive_fp'] = (drill['revenu_prive'] - drill['salaire_fp']).round(2)

sans_prive = drill[drill['revenu_prive'].isna()]
sans_fp    = drill[drill['salaire_fp'].isna()]
logging.warning(f"Cellules sans donnée Privé : {len(sans_prive)}")
logging.warning(f"Cellules sans donnée FP    : {len(sans_fp)}")

print("\n=== Drill Across Privé vs FP (10 premières lignes) ===")
print(drill.head(10).to_string(index=False))
print(f"\nCellules totales : {len(drill)}")

print("\n=== Ecart le plus élevé par PCS ===")
print(drill.groupby('code_pcs')['ecart_prive_fp'].mean().round(2))

# Export
drill.to_csv('output/drill_across_prive_fp.csv', index=False)
logging.info("Export -> output/drill_across_prive_fp.csv")


# REPONSES AUX QUESTIONS

print("""
 QUESTION 1 : 
- Si on joint directement prive_stats.csv et fp_stats.csv sans
  conformisation, les clés sont incompatibles (11 vs IDF).
- En agrégeant séparément sur la dimension conformée (code_insee),
  chaque table de faits utilise le même identifiant universel.

""")

print("""
 QUESTION 2 : 
- Le merge sur code_pcs échouerait : '3' != 'Cadres'
- Résultat : 0 lignes jointes ou des NaN partout.
- On obtiendrait des cellules sans correspondance pour chaque PCS
  même si les données existent dans les deux sources.

""")

print("""
QUESTION 3 : 
- Les cadres (PCS=3) ont généralement l'écart le plus élevé
  entre privé et FP car :
  * Dans le privé, les cadres peuvent recevoir des bonus et
    stock-options qui gonflent le revenu moyen.
  * Dans la FP, les cadres (catégorie A) ont des grilles
    indiciaires plafonnées sans variable.

""")

print("""
 QUESTION 4 : Pourquoi conformer avant d'aligner ? ===
- Sans conformisation, les clés sont dans des langages différents
  (11 vs IDF): l'alignement est impossible.
- La conformisation crée un "langage commun" (code_insee) que
  les deux sources comprennent.

""")