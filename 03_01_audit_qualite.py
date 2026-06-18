import pandas as pd
import numpy as np
import logging
import os

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
os.makedirs('output', exist_ok=True)

# Chargement
df = pd.read_csv('data/salaan_sample.csv', dtype=str, low_memory=False)
logging.info(f"Lignes chargées : {len(df):,}")
logging.info(f"Colonnes : {list(df.columns)}")

# ---- 1. COMPLETUDE ----
print("\n=== 1. COMPLETUDE ===")
nb_nulls  = df.isnull().sum()
pct_nulls = (df.isnull().sum() / len(df) * 100).round(2)
rapport_completude = pd.DataFrame({
    'nb_manquants' : nb_nulls,
    'pct_manquants': pct_nulls
})
print(rapport_completude[rapport_completude['nb_manquants'] > 0])
nb_cols_avec_manquants = (nb_nulls > 0).sum()
print(f"\nTotal colonnes avec manquants : {nb_cols_avec_manquants}")

# ---- 2. UNICITE ----
print("\n=== 2. UNICITE ===")
nb_doublons_exacts = df.duplicated().sum()
print(f"Doublons exacts : {nb_doublons_exacts}")
if 'IDENT' in df.columns:
    nb_ident_dup = df.duplicated(subset=['IDENT']).sum()
    print(f"Doublons sur IDENT : {nb_ident_dup}")
else:
    print("Colonne IDENT absente du fichier")

# ---- 3. VALIDITE ----
print("\n=== 3. VALIDITE ===")
df_v = df.copy()
# Colonnes adaptées à notre fichier
col_revenu = 'REVENU' if 'REVENU' in df.columns else None
col_volcot = 'VOLCOT' if 'VOLCOT' in df.columns else None

if col_revenu:
    df_v['REVENU_num'] = pd.to_numeric(df_v[col_revenu], errors='coerce')
    nb_revenu_invalides = (df_v['REVENU_num'] <= 0).sum()
    print(f"REVENU invalides (<= 0)      : {nb_revenu_invalides}")
else:
    nb_revenu_invalides = 0
    print("Colonne REVENU absente")

if col_volcot:
    df_v['VOLCOT_num'] = pd.to_numeric(df_v[col_volcot], errors='coerce')
    nb_volcot_invalides = (~((df_v['VOLCOT_num'] > 0) &
                             (df_v['VOLCOT_num'] <= 1.0))).sum()
    print(f"VOLCOT invalides (hors ]0;1]) : {nb_volcot_invalides}")
else:
    nb_volcot_invalides = 0
    print("Colonne VOLCOT absente")

if 'SEXE' in df.columns:
    nb_sexe_invalides = (~df_v['SEXE'].isin({'1', '2'})).sum()
    print(f"SEXE invalides (hors 1/2)    : {nb_sexe_invalides}")
else:
    nb_sexe_invalides = 0
    print("Colonne SEXE absente")

# ---- 4. COHERENCE ----
print("\n=== 4. COHERENCE ===")
if col_volcot and 'TPPRED' in df.columns:
    incoherence_tppred = df_v[
        (df_v['TPPRED'] == 'C') & (df_v['VOLCOT_num'] < 0.8)
    ]
    print(f"Incohérences TPPRED=C / VOLCOT<0.8 : {len(incoherence_tppred)}")
else:
    incoherence_tppred = pd.DataFrame()
    print("TPPRED ou VOLCOT absent -> cohérence non vérifiable")
    print("Note : TPPRED et VOLCOT ne sont pas dans notre fichier SALAAN 2022")

# --- 5. EXACTITUDE ----
print("\n=== 5. EXACTITUDE ===")
pcs_valides = {'3', '4', '5', '6'}
col_pcs = 'PCS' if 'PCS' in df.columns else None
if col_pcs:
    pcs_hors_champ = df_v[~df_v[col_pcs].isin(pcs_valides)]
    print(f"PCS hors champ INSEE : {len(pcs_hors_champ)}")
    print(f"Valeurs PCS observées : {sorted(df[col_pcs].dropna().unique())[:15]}")
else:
    pcs_hors_champ = pd.DataFrame()
    print("Colonne PCS absente")

# ---- 6. FRAICHEUR ----
print("\n=== 6. FRAICHEUR ===")
if 'ANNEE' in df.columns:
    print(f"Valeurs ANNEE : {df['ANNEE'].unique()}")
else:
    print("Colonne ANNEE absente - fichier SALAAN 2022 sans colonne ANNEE explicite")
    print("-> Fraîcheur confirmée par le nom du fichier : FD_SALAAN_2022")

# ---- EXPORT DU RAPPORT ----
rapport = pd.DataFrame({
    'dimension': [
        'Completude_nb_colonnes_avec_manquants',
        'Unicite_doublons_exacts',
        'Validite_REVENU_invalides',
        'Validite_VOLCOT_invalides',
        'Coherence_TPPRED_VOLCOT',
        'Exactitude_PCS_hors_champ',
    ],
    'valeur': [
        nb_cols_avec_manquants,
        nb_doublons_exacts,
        nb_revenu_invalides,
        nb_volcot_invalides,
        len(incoherence_tppred),
        len(pcs_hors_champ),
    ]
})
rapport.to_csv('output/rapport_audit.csv', index=False)
logging.info("Rapport -> output/rapport_audit.csv")
print("\n=== RAPPORT AUDIT ===")
print(rapport.to_string(index=False))


# REPONSES AUX QUESTIONS

print("""
=== QUESTION 1 : Dimension avec le plus de problèmes ? ===
- La dimension COMPLETUDE présente le plus de problèmes car plusieurs
  colonnes ont des valeurs manquantes (~3.4% pour A6, A17, DUREE, etc.)
- La dimension EXACTITUDE est également problématique car PCS contient
  des codes à 4 caractères (ex: 621F) en plus des codes simples 3-6.
""")

print("""
=== QUESTION 2 : Pourquoi dtype=str à l'import ? ===
- Si pandas infère les types, il convertit "03" en 3 (entier)
  ou "1.0" en float, ce qui brise les comparaisons de chaînes.
- Exemple : PCS="3" chargé en int devient 3, et
  df["PCS"].isin({"3","4","5","6"}) retourne False partout.

""")

print("""
=== QUESTION 3 : TPPRED=C avec VOLCOT<0.8, erreur ? ===
- Pas nécessairement une erreur. Exemple légitime :
  Un salarié embauché le 1er novembre à temps complet (TPPRED=C)
  n'aura travaillé que 2 mois sur 12, soit VOLCOT = 2/12 = 0.17.

""")

