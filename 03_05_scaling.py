import pandas as pd
import numpy as np
import logging
import os
from sklearn.preprocessing import MinMaxScaler, StandardScaler, RobustScaler

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
os.makedirs('output', exist_ok=True)

# Chargement
df = pd.read_csv('output/salaan_decode.csv', low_memory=False)
df['REVENU_num']     = pd.to_numeric(df['REVENU_num'],     errors='coerce')
df['SALETP_impute']  = pd.to_numeric(df['SALETP_impute'],  errors='coerce')
df = df.dropna(subset=['REVENU_num'])
logging.info(f"Lignes chargées : {len(df)}")

# --- Passe 1 : statistiques ---
stats  = df['REVENU_num'].describe()
q1     = df['REVENU_num'].quantile(0.25)
q3     = df['REVENU_num'].quantile(0.75)
iqr    = q3 - q1

print("\n=== Statistiques de REVENU_num ===")
print(stats.round(2))
print(f"Q1={q1:.0f}  Q3={q3:.0f}  IQR={iqr:.0f}")

# --- Passe 2 : scalers ---
X = df[['REVENU_num']].values

mm_scaler  = MinMaxScaler()
std_scaler = StandardScaler()
rob_scaler = RobustScaler()

df['revenu_minmax']  = mm_scaler.fit_transform(X)
df['revenu_zscore']  = std_scaler.fit_transform(X)
df['revenu_robust']  = rob_scaler.fit_transform(X)

# --- Vérification Min-Max ---
print("\n=== Vérification Min-Max ===")
print(f"Minimum : {df['revenu_minmax'].min():.6f} (attendu : 0.0)")
print(f"Maximum : {df['revenu_minmax'].max():.6f} (attendu : 1.0)")

# --- Aperçu percentiles ---
print("\n=== Distribution des 3 scalings (percentiles) ===")
percentiles = [0.01, 0.10, 0.50, 0.90, 0.99]
print(df[['revenu_minmax', 'revenu_zscore', 'revenu_robust']]
      .quantile(percentiles).round(4))

# Export
df.to_csv('output/salaan_scaled.csv', index=False)
logging.info(f"Export : {len(df)} lignes -> output/salaan_scaled.csv")


# REPONSES AUX QUESTIONS

mean_rev = stats['mean']
std_rev  = stats['std']
min_rev  = stats['min']
max_rev  = stats['max']

print(f"""
=== QUESTION 1 : Valeurs Min-Max aux extrêmes ? ===
- Revenu = minimum du dataset -> valeur normalisée = 0.0
  Car : (min - min) / (max - min) = 0 / (max-min) = 0.0
- Revenu = maximum du dataset -> valeur normalisée = 1.0
  Car : (max - min) / (max - min) = 1.0
- Tout revenu entre min et max sera entre 0.0 et 1.0.
- Dans notre dataset : min={min_rev:.0f}, max={max_rev:.0f}
""")

zscore_35k = (35000 - mean_rev) / std_rev
print(f"""
=== QUESTION 2 : Z-score d'un revenu de 35 000€ ? ===
- Formule : z = (x - moyenne) / écart-type
- Moyenne REVENU_num = {mean_rev:.2f}
- Écart-type         = {std_rev:.2f}
- z = (35000 - {mean_rev:.2f}) / {std_rev:.2f} = {zscore_35k:.4f}

""")

print(f"""
 QUESTION 3 : Pourquoi Robust Scaler pour les salaires ? ===
- Les distributions salariales ont des outliers importants :
  quelques très hauts salaires (PDG, cadres dirigeants) peuvent
  avoir des valeurs 10x à 100x supérieures à la médiane.
- MinMaxScaler et Z-score sont très sensibles aux outliers :
  un seul salaire extrême écrase toutes les autres valeurs normalisées.
""")

print("""
=== QUESTION 4 : Quel scaling pour k-means sur REVENU et VOLCOT ? ===
- K-means utilise les distances euclidiennes. les variables avec
  de grandes valeurs dominent le calcul de distance.
- REVENU_num (1-23) vs VOLCOT_norm (0-1) : sans scaling,
  REVENU domine totalement le clustering.
- Scaling recommandé : MinMaxScaler ou RobustScaler
""")

print("""
=== QUESTION 5 : fit_transform sur train, transform sur production ? ===
- fit_transform() calcule les paramètres du scaler (min, max, moyenne,
  écart-type) ET transforme les données en une seule opération.
- Si on appelle fit_transform() sur les nouvelles données de production,
  on recalcule de nouveaux paramètres -> DATA LEAKAGE :
  * Les paramètres changent à chaque""")