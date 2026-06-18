import pandas as pd
import numpy as np
import os

os.makedirs('output', exist_ok=True)

# Chargement
df = pd.read_csv('data/salaan_clean.csv', dtype=str)
for col in ['REVENU_num', 'SALETP_impute', 'VOLCOT_num']:
    df[col] = pd.to_numeric(df[col], errors='coerce')

# --- Feature 1 : LIBELLE_DIPLOME ---
def niveau_diplome(code):
    MAP = {
        '1': 'CEP ou sans diplome',
        '2': 'BEPC/brevet des colleges',
        '3': 'CAP, BEP',
        '4': 'Bac general ou technologique',
        '5': 'Bac pro / BT',
        '6': 'Bac+2 (BTS, DUT)',
        '7': 'Bac+3 et plus',
    }
    return MAP.get(str(code).strip(), 'INCONNU')

df['LIBELLE_DIPLOME'] = df['DIPLOME'].apply(niveau_diplome)

# --- Feature 2 : Indicateurs binaires ---
df['IS_CADRE']         = np.where(df['PCS'] == '3', 1, 0)
df['IS_SECTEUR_PRIVE'] = np.where(df['SECT'] == '1', 1, 0)
df['IS_TEMPS_PLEIN']   = np.where(df['VOLCOT_num'] >= 0.9, 1, 0)

# --- Feature 3 : TRANCHE_REVENU ---
bins   = [0, 15_000, 25_000, 35_000, 60_000, 500_000]
labels = ['<15k', '15-25k', '25-35k', '35-60k', '>60k']
df['TRANCHE_REVENU'] = pd.cut(
    df['REVENU_num'],
    bins=bins, labels=labels, right=False
)

# Export et aperçu
df.to_csv('output/ex1_feature_engineering.csv', index=False)
print(df[['PCS', 'DIPLOME', 'LIBELLE_DIPLOME', 'IS_CADRE',
          'IS_SECTEUR_PRIVE', 'IS_TEMPS_PLEIN', 'TRANCHE_REVENU']].head(10))
print(f"\nEx1 OK -> {len(df)} lignes")

print(f"\nDistribution LIBELLE_DIPLOME :\n{df['LIBELLE_DIPLOME'].value_counts()}")
print(f"\nDistribution IS_CADRE       : {df['IS_CADRE'].value_counts().to_dict()}")
print(f"Distribution IS_TEMPS_PLEIN : {df['IS_TEMPS_PLEIN'].value_counts().to_dict()}")
print(f"Distribution TRANCHE_REVENU :\n{df['TRANCHE_REVENU'].value_counts().sort_index()}")


# REPONSES AUX QUESTIONS

print("""
 QUESTION 1 : 
      
- Series.map(dict) : vectorisé, très rapide. Cherche chaque valeur
  dans le dictionnaire. Retourne NaN si la valeur est absente.
  Idéal pour des mappings simples code -> libellé.

- Series.apply(func) : appelle une fonction Python sur chaque valeur.
  Plus flexible (peut gérer des cas complexes, des conditions multiples).
  Plus lent car non vectorisé (boucle implicite sur chaque valeur).

- Règle : utiliser map() quand possible, apply() quand la logique
  est trop complexe pour un simple dictionnaire.
""")

print("""
 QUESTION 2 : 
- Une boucle for en Python pur itère ligne par ligne :
  100 000 itérations = très lent (secondes).
- np.where() est une opération vectorisée en C :
  100 000 valeurs traitées en une seule instruction = très rapide (ms).

""")

print("""
QUESTION 3 :
- right=False signifie que les intervalles sont FERMÉS à gauche
  et OUVERTS à droite : [0, 15000[ [15000, 25000[ ...
- Avec right=True (défaut) : ]0, 15000] ]15000, 25000] ...

- Pour un salaire exactement égal à 25 000€ :
  * right=False : tombe dans [25000, 35000[ -> tranche '25-35k'
  * right=True  : tombe dans ]15000, 25000] -> tranche '15-25k'
- right=False est plus intuitif pour les salaires car on veut
  que 25 000€ soit dans la tranche supérieure.
""")

print("""
 QUESTION 4 : 
- RATIO_SALARIAL = SALETP_impute / REVENU_num
  Mesure la part du salaire de base dans le revenu total.
  Un ratio < 1 indique des primes ou heures sup importantes.
  Un ratio > 1 peut indiquer une incohérence dans les données.

- Intérêt : identifier les salariés dont le revenu est composé
  d'une forte part variable (commerciaux, dirigeants) vs ceux
  avec un salaire fixe (fonctionnaires, employés).
""")