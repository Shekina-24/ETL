import pandas as pd
import sqlite3

# Chargement
df = pd.read_csv('output/ex3a_ratios.csv', dtype=str)
df['REVENU_num'] = pd.to_numeric(df['REVENU_num'], errors='coerce')

# -- Lookup 1 : seuils salariaux CSV --
seuils = pd.read_csv('data/ref_seuils.csv', dtype={'code_insee': str})
df     = pd.merge(df, seuils, left_on='REG', right_on='code_insee', how='left')

seuils['seuil_bas']    = pd.to_numeric(seuils['seuil_bas'],    errors='coerce')
seuils['seuil_hauts']  = pd.to_numeric(seuils['seuil_hauts'],  errors='coerce')
df['seuil_bas']        = pd.to_numeric(df['seuil_bas'],        errors='coerce')
df['seuil_hauts']      = pd.to_numeric(df['seuil_hauts'],      errors='coerce')

df['IS_BAS_REVENU']    = (df['REVENU_num'] < df['seuil_bas']).astype(int)
df['IS_HAUTS_REVENUS'] = (df['REVENU_num'] > df['seuil_hauts']).astype(int)

# Orphelins seuils
orphelins_seuils = df[df['seuil_bas'].isna()]
if len(orphelins_seuils) > 0:
    print(f"/!\\ {len(orphelins_seuils)} lignes sans seuil regional (REG orphelin)")

print(f"Après lookup seuils : {df[['IS_BAS_REVENU','IS_HAUTS_REVENUS']].sum().to_dict()}")

# -- Lookup 2 : dimension région SQLite --
conn    = sqlite3.connect('data/dim_region.db')
dim_reg = pd.read_sql(
    "SELECT code_insee, libelle, pib_par_hab, taux_chomage "
    "FROM dim_region WHERE is_current = 1",
    conn, dtype={'code_insee': str}
)
conn.close()

df = pd.merge(df, dim_reg,
              left_on='REG', right_on='code_insee',
              how='left', suffixes=('', '_reg'))

# RATIO_PIB
df['pib_par_hab'] = pd.to_numeric(df['pib_par_hab'], errors='coerce')
df['RATIO_PIB']   = (df['REVENU_num'] / df['pib_par_hab']).round(3)

# Export et aperçu
df.to_csv('output/ex4_jointures.csv', index=False)
print(df[['REG','libelle','REVENU_num','IS_BAS_REVENU',
          'IS_HAUTS_REVENUS','pib_par_hab','taux_chomage','RATIO_PIB']].head(10))
print(f"\nEx4 OK -> {len(df)} lignes")

print(f"\nTaux de couverture seuils   : {df['seuil_bas'].notna().mean()*100:.1f}%")
print(f"Taux de couverture dim_reg  : {df['libelle'].notna().mean()*100:.1f}%")

# REPONSES AUX QUESTIONS

print("""
 QUESTION 1 : 
- Après merge left, les colonnes seuil_bas et seuil_hauts
  seront NaN pour ce code REG.
- IS_BAS_REVENU et IS_HAUTS_REVENUS vaudront 0 car la comparaison
  avec NaN retourne False -> astype(int) = 0.
- Ces lignes ne sont pas identifiées comme bas ou hauts revenus
  même si elles le sont réellement -> biais dans l'analyse.
- Solution : loguer les orphelins et les traiter explicitement
  (imputation par la médiane nationale ou flag IS_REGION_INCONNUE).
""")

print("""
QUESTION 2 : 
- how='inner' ne garderait que les salariés dont la région existe
  dans le référentiel -> on perdrait tous les DOM-TOM (REG 01-06)
  et les codes 99 et NAN.
- how='left' conserve TOUS les 96 501 salariés et ajoute NaN
  pour ceux sans correspondance -> on peut les analyser séparément.
- En ETL, on ne perd jamais de données à cause d'un référentiel
  incomplet -> how='left' est la règle par défaut.
""")

print("""
 QUESTION 3 : 
- taux_chomage sera NaN après le merge left.
- RATIO_PIB sera aussi NaN (division par NaN = NaN).
- Ces NaN se propageront dans toutes les analyses ultérieures
  (moyennes, modèles ML) si on ne les traite pas.
- Traitement recommandé :
  * Imputer par la moyenne nationale : df['taux_chomage'].fillna(df['taux_chomage'].mean())
  * Ou créer un flag : df['REG_CONNUE'] = df['taux_chomage'].notna().astype(int)
""")

print("""
 QUESTION 4 : 
- CSV :
  * Simple à créer et lire
  * Pas de contrôle d'intégrité (doublons possibles)
  * Pas de requêtes SQL (filtres, jointures complexes)
  * Difficile à mettre à jour partiellement

- SQLite :
  * PRIMARY KEY garantit l'unicité des codes région
  * Filtres SQL (WHERE is_current=1) directs et efficaces
  * Transactions ACID : pas de corruption en cas d'interruption
  * Supporte l'historisation (SCD Type 2) nativement
  * Pas besoin de charger tout le fichier en mémoire
  -> SQLite est préférable dès qu'on a besoin d'intégrité ou d'historique.
""")