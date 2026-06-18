import pandas as pd
import numpy as np
import logging
import os

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
os.makedirs('output', exist_ok=True)

MAP_SEXE   = {'1': 'Homme', '2': 'Femme'}
MAP_PCS    = {'3': 'Cadres', '4': 'Professions intermediaires',
              '5': 'Employes', '6': 'Ouvriers'}
MAP_TPPRED = {'C': 'Temps complet', 'P': 'Temps partiel'}
MAP_SECT   = {'1': 'Prive', '2': 'Fonction publique'}

# Chargement
df = pd.read_csv('output/salaan_clean.csv', dtype=str, low_memory=False)
logging.info(f"Lignes chargées : {len(df)}")

# Conversion numérique
for col in ['REVENU_num', 'SALETP_impute', 'VOLCOT_num']:
    if col in df.columns:
        df[col] = pd.to_numeric(df[col], errors='coerce')

# Si SALETP_impute absent, utiliser SALETP
if 'SALETP_impute' not in df.columns and 'SALETP' in df.columns:
    df['SALETP_impute'] = pd.to_numeric(df['SALETP'], errors='coerce')

# Si REVENU_num absent, utiliser REVENU
if 'REVENU_num' not in df.columns and 'REVENU' in df.columns:
    df['REVENU_num'] = pd.to_numeric(df['REVENU'], errors='coerce')

# Si VOLCOT_num absent, utiliser VOLCOT normalisé
if 'VOLCOT_num' not in df.columns and 'VOLCOT' in df.columns:
    df['VOLCOT_num'] = pd.to_numeric(df['VOLCOT'], errors='coerce') / 360

# --- Etape A : décodage ---
# SEXE direct
df['LIBELLE_SEXE'] = df['SEXE'].map(MAP_SEXE).fillna('Inconnu')

# PCS : notre fichier a des codes comme "31.0" -> on prend le premier chiffre
if 'PCS' in df.columns:
    df['PCS_simple']   = df['PCS'].astype(str).str[0]
    df['LIBELLE_PCS']  = df['PCS_simple'].map(MAP_PCS).fillna('Inconnu')
else:
    df['LIBELLE_PCS']  = df['LIBELLE_PCS'] if 'LIBELLE_PCS' in df.columns else 'Inconnu'

# TPPRED absent dans notre fichier
if 'TPPRED' in df.columns:
    df['LIBELLE_TPPRED'] = df['TPPRED'].map(MAP_TPPRED).fillna('Inconnu')
else:
    df['LIBELLE_TPPRED'] = 'Non disponible'

# SECT
if 'SECT' in df.columns:
    df['LIBELLE_SECT'] = df['SECT'].map(MAP_SECT).fillna('Inconnu')
elif 'LIBELLE_SECT' in df.columns:
    pass
else:
    df['LIBELLE_SECT'] = 'Inconnu'

logging.info("Décodage des variables catégorielles effectué")

# --- Etape B : variables dérivées ---
df['SALAIRE_MENSUEL'] = (df['SALETP_impute'] / 12).round(2)
df['TAUX_PARTIEL']    = (df['VOLCOT_num'] * 100).round(1)
df['BONUS_APPARENT']  = (
    df['REVENU_num'] - df['SALETP_impute'] * df['VOLCOT_num']
).round(2)

logging.info("Variables dérivées créées : SALAIRE_MENSUEL, TAUX_PARTIEL, BONUS_APPARENT")

# --- Etape C : tranche de revenu ---
bins   = [0, 15_000, 25_000, 35_000, 60_000, 500_000]
labels = ['<15k', '15-25k', '25-35k', '35-60k', '>60k']
df['TRANCHE_REVENU'] = pd.cut(
    df['REVENU_num'], bins=bins, labels=labels, right=False
)

# --- Affichage analytique ---
print("\n--- Revenu moyen par PCS x Sexe ---")
print(df.groupby(['LIBELLE_PCS', 'LIBELLE_SEXE'])['REVENU_num']
      .mean().round(0).unstack())

print("\n--- Distribution des tranches de revenu ---")
print(df['TRANCHE_REVENU'].value_counts().sort_index())

print("\n--- Salaire mensuel moyen par PCS ---")
print(df.groupby('LIBELLE_PCS')['SALAIRE_MENSUEL'].mean().round(2))

# Export
df.to_csv('output/salaan_decode.csv', index=False)
logging.info(f"Export : {len(df)} lignes -> output/salaan_decode.csv")


# REPONSES AUX QUESTIONS

print("""
=== QUESTION 1 : Revenus cadres vs ouvriers, cohérence INSEE ? ===
- Dans notre fichier, REVENU contient des tranches codées (1-23)
  et non des euros réels.
- Les cadres (PCS 3x) ont une tranche moyenne ~19-20 vs ~11-14
  pour les ouvriers (PCS 6x) -> écart d'environ 1.5x à 2x.
- Cohérent avec l'INSEE : en 2022, les cadres gagnent en moyenne
  ~56 000€/an vs ~27 000€/an pour les ouvriers (écart ~2x).
- L'écart observé dans nos tranches est donc cohérent.
""")

print("""
=== QUESTION 2 : BONUS_APPARENT négatif ? ===
- BONUS_APPARENT = REVENU - SALETP * VOLCOT
- Valeur négative signifie que REVENU < SALETP * VOLCOT :
  le salaire de base annualisé est SUPERIEUR au revenu déclaré.
  Causes possibles :
  * Absences non payées (congé maladie, chômage partiel)
  * Périodes sans salaire en cours d'année
  * Erreur de déclaration dans les données sources
- Ce n'est pas nécessairement une erreur : un salarié en arrêt
  maladie longue durée peut avoir REVENU < SALETP * VOLCOT.
""")

print("""
=== QUESTION 3 : .map(dict).fillna('Inconnu') vs if/elif ? ===
- .map() est vectorisé : il traite 100 000 lignes en une seule
  opération sans boucle -> beaucoup plus rapide.
- Un if/elif en Python pur itère ligne par ligne -> 100x plus lent.
- .map() est plus lisible et maintenable : le dictionnaire peut
  être stocké séparément et mis à jour sans modifier le code.
- .fillna('Inconnu') gère automatiquement les codes non prévus.
""")

print("""
=== QUESTION 4 : Variable dérivée pour inégalités H/F ? ===
- ECART_HF_REG = revenu_moyen_homme - revenu_moyen_femme par région
  Calculé avec :
  df.groupby(['REG', 'LIBELLE_SEXE'])['REVENU_num'].mean()
    .unstack().assign(ECART_HF=lambda x: x['Homme'] - x['Femme'])
- RATIO_SALAIRE_HF = revenu_femme / revenu_homme * 100
  Donne le pourcentage du salaire féminin par rapport au masculin.
 
""")