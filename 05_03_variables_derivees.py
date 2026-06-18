import pandas as pd
import numpy as np

# Chargement
df = pd.read_csv('output/ex2_ohe.csv', dtype=str)
for col in ['REVENU_num', 'SALETP_impute', 'VOLCOT_num']:
    df[col] = pd.to_numeric(df[col], errors='coerce')
df['IS_CADRE'] = pd.to_numeric(df['IS_CADRE'], errors='coerce')

SMIC_2022 = 18_655

# -- 3a : Ratios et interaction --
df['RATIO_SMIC']            = (df['REVENU_num'] / SMIC_2022).round(2)
df['BONUS_APPARENT']        = (df['REVENU_num'] - df['SALETP_impute'] * df['VOLCOT_num']).round(2)
df['INTERACTION_CADRE_REV'] = (df['REVENU_num'] * df['IS_CADRE']).round(2)

df.to_csv('output/ex3a_ratios.csv', index=False)
print("Ex3a ratios OK")
print(df[['PCS','REVENU_num','RATIO_SMIC',
          'BONUS_APPARENT','INTERACTION_CADRE_REV']].head(10))

# -- 3b : Ecart intra-groupe --
df_sorted = df.sort_values(['REG', 'PCS', 'REVENU_num']).copy()
df_sorted['DELTA_INTRAGROUPE'] = (
    df_sorted.groupby(['REG','PCS'])['REVENU_num'].diff()
)
df_sorted['DELTA_INTRAGROUPE'] = df_sorted['DELTA_INTRAGROUPE'].fillna('NA')

df_sorted.to_csv('output/ex3b_variations.csv', index=False)
print("\nEx3b variations OK")
print(df_sorted[['REG','PCS','REVENU_num','DELTA_INTRAGROUPE']].head(15))


# REPONSES AUX QUESTIONS

print("""
 QUESTION 1 :
- groupby().diff() calcule la différence entre une ligne et la
  ligne précédente DANS LE MÊME GROUPE (REG x PCS).
- La première ligne de chaque groupe n'a pas de ligne précédente
  dans ce groupe -> différence indéfinie -> NaN.
- C'est mathématiquement correct : on ne peut pas calculer
  une variation sans valeur de référence précédente.
- On remplace par 'NA' pour indiquer explicitement l'absence
  de valeur plutôt que de laisser NaN ambigu.
""")

print("""
 QUESTION 2 : 
- Sans tri, les lignes sont dans l'ordre d'apparition dans le CSV
  (ordre aléatoire ou ordre de chargement).
- La différence serait calculée entre des valeurs aléatoires
  dans le groupe -> résultat sans signification analytique.
- Exemple : si REVENU_num = [20, 15, 18] sans tri,
  diff() = [NA, -5, 3] au lieu de [NA, 3, 5] avec tri croissant.
- Le tri est OBLIGATOIRE avant tout calcul de variation temporelle
  ou intra-groupe pour garantir la cohérence des résultats.
""")

print("""
QUESTION 3 : 
- BONUS_APPARENT = REVENU_num - SALETP_impute * VOLCOT_num
- Valeur négative : REVENU < SALETP * VOLCOT
  Signification économique :
  * Le salarié a eu des absences non payées (maladie, chômage partiel)
    qui ont réduit son revenu annuel sous le salaire de base annualisé.
  * Ou une erreur de déclaration : SALETP surestimé ou REVENU
    sous-estimé dans les données sources.
- Ce n'est pas une erreur automatique : un arrêt maladie de 3 mois
  peut légitimement rendre REVENU < SALETP * VOLCOT.
""")

print("""
 QUESTION 4 : 
- INTERACTION_FP_REV = REVENU_num * is_FP
  Mesure la contribution du secteur public au revenu.
  Permet de comparer l'effet de la FP sur les revenus
  à PCS équivalente dans un modèle de régression.

- AGE_CADRE = AGE_num * IS_CADRE
  Effet de l'ancienneté (approximée par l'âge) spécifique
  aux cadres : les cadres seniors gagnent-ils proportionnellement
  plus que les cadres juniors vs les autres PCS ?
""")