import pandas as pd
import numpy as np
import logging
import os

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
os.makedirs('output', exist_ok=True)

# Chargement
df = pd.read_csv('data/salaan_sample.csv', dtype=str, low_memory=False)
logging.info(f"Lignes initiales : {len(df)}")

# --- Etape A : MCAR --- DIPLOME ---
col_dipl = 'DIPLOME'
if col_dipl in df.columns:
    nb_manq  = df[col_dipl].isnull().sum()
    taux     = nb_manq / len(df) * 100
    logging.info(f"DIPLOME manquant : {nb_manq} ({taux:.1f}%)")
    if taux < 20:
        mode_diplome        = df[col_dipl].mode()[0]
        df['DIPLOME_impute'] = df[col_dipl].fillna(mode_diplome)
        logging.info(f"MCAR : imputation DIPLOME par mode = '{mode_diplome}'")
    else:
        df                  = df.dropna(subset=[col_dipl])
        df['DIPLOME_impute'] = df[col_dipl]
        logging.info(f"MCAR : suppression des {nb_manq} lignes sans DIPLOME")
else:
    logging.warning(f"Colonne {col_dipl} absente -> DIPLOME_impute = 'INCONNU'")
    df['DIPLOME_impute'] = 'INCONNU'

# --- Etape B : MAR --- SALETP impute par REVENU / VOLCOT ---
df_b = df.copy()
col_rev = 'REVENU'
col_vol = 'VOLCOT'
col_sal = 'SALETP'

df_b['REVENU_num'] = pd.to_numeric(df_b[col_rev], errors='coerce') if col_rev in df_b.columns else np.nan
df_b['VOLCOT_num'] = pd.to_numeric(df_b[col_vol], errors='coerce') if col_vol in df_b.columns else np.nan
df_b['SALETP_num'] = pd.to_numeric(df_b[col_sal], errors='coerce') if col_sal in df_b.columns else np.nan

# VOLCOT dans notre fichier est en jours (1-360), on normalise
if col_vol in df_b.columns:
    df_b['VOLCOT_norm'] = df_b['VOLCOT_num'] / 360
else:
    df_b['VOLCOT_norm'] = np.nan

masque_mar = df_b['SALETP_num'].isna() & (df_b['VOLCOT_norm'] > 0)
nb_mar     = masque_mar.sum()
logging.info(f"MAR : {nb_mar} valeur(s) SALETP à imputer")

df_b['SALETP_impute'] = np.where(
    masque_mar & (df_b['VOLCOT_norm'] > 0),
    (df_b['REVENU_num'] / df_b['VOLCOT_norm']).round(2),
    df_b['SALETP_num']
)

# --- Etape C : MNAR --- REG ---
col_reg = 'REG'
if col_reg in df_b.columns:
    nb_reg_manq       = df_b[col_reg].isnull().sum()
    df_b['REG_impute'] = df_b[col_reg].fillna('99_INCONNU')
    logging.info(f"MNAR : {nb_reg_manq} code(s) REG -> '99_INCONNU'")
else:
    df_b['REG_impute'] = '99_INCONNU'

# --- Verification ---
print("\n--- Vérification après imputation ---")
for col in ['DIPLOME_impute', 'SALETP_impute', 'REG_impute']:
    if col in df_b.columns:
        print(f"{col} manquant : {df_b[col].isnull().sum()}")

# --- Export ---
df_b.to_csv('output/salaan_impute.csv', index=False)
logging.info(f"Export : {len(df_b)} lignes -> output/salaan_impute.csv")


# REPONSES AUX QUESTIONS

print("""
=== QUESTION 1 : Mécanisme MCAR/MAR/MNAR ? ===
 - DIPLOME -> MCAR : absent de notre fichier source SALAAN 2022.
  Non collecté dans ce fichier INSEE -> manque aléatoire non lié
  aux valeurs elles-mêmes. Imputation par le mode si taux < 20%.

- SALETP -> MAR : peut manquer pour les salariés à très faible
  VOLCOT (très courte durée de travail). Le manque dépend de VOLCOT
  (variable observée) -> MAR. Imputation via REVENU/VOLCOT.

- REG -> MNAR : absent chez les travailleurs frontaliers ou mobiles
  (REG=99). Le manque dépend de la valeur elle-même (travail hors
  France) -> MNAR. Imputation par modalité explicite '99_INCONNU'.
""")

print("""
=== QUESTION 2 : Mode plutôt que moyenne pour DIPLOME ? ===
- DIPLOME est une variable CATEGORIELLE (codes 0 à 7).
- La moyenne n'a pas de sens sur des catégories : la moyenne de
  "0" (aucun diplôme) et "7" (bac+3) = 3.5, qui n'est pas un
  niveau de diplôme existant.
- Le mode donne la valeur la plus fréquente -> catégorie réelle
  qui existe dans le référentiel INSEE.
- 
""")

print("""
=== QUESTION 3 : SALETP = REVENU / VOLCOT toujours vraie ? ===
- Non, cette relation est approximative. Cas où elle est inexacte :
  * Primes exceptionnelles : un bonus de fin d'année augmente REVENU
    sans changer SALETP (salaire de base).
  
""")

print("""
=== QUESTION 4 : '99_INCONNU' plutôt que suppression ? ===
- Supprimer les lignes avec REG manquant ferait perdre des individus
  réels (travailleurs frontaliers, expatriés) qui ont des revenus
  valides et représentatifs.
- '99_INCONNU' crée une modalité explicite qui :
  * Préserve toutes les lignes dans le dataset
  * Permet d'analyser séparément ce groupe spécifique
  
""")