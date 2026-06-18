import pandas as pd
import numpy as np
import logging
import os

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
os.makedirs('output', exist_ok=True)

# Chargement
df = pd.read_csv('output/salaan_impute.csv', dtype=str, low_memory=False)
logging.info(f"Lignes chargées : {len(df)}")

# --- Etape A : normalisation des codes ---
cols_code = ['PCS', 'SEXE', 'TPPRED', 'SECT']
for col in cols_code:
    if col in df.columns:
        avant    = df[col].copy()
        df[col]  = df[col].str.strip()
        nb_change = (avant != df[col]).sum()
        if nb_change > 0:
            logging.info(f"Normalisation {col} : {nb_change} valeur(s) modifiée(s)")

# --- Etape B : déduplication ---
avant = len(df)
if 'IDENT' in df.columns:
    df_dedup = df.drop_duplicates(subset=['IDENT'], keep='first')
    logging.info(f"Déduplication sur IDENT : {avant - len(df_dedup)} doublon(s)")
else:
    df_dedup = df.drop_duplicates()
    logging.info(f"Déduplication exacte : {avant - len(df_dedup)} doublon(s)")

# --- Etape C : contraintes métier ---
df_dedup = df_dedup.copy()
df_dedup['REVENU_num'] = pd.to_numeric(df_dedup['REVENU'], errors='coerce')
df_dedup['VOLCOT_num'] = pd.to_numeric(df_dedup['VOLCOT'], errors='coerce')

# VOLCOT en jours dans notre fichier (1-360) -> on normalise
df_dedup['VOLCOT_norm'] = df_dedup['VOLCOT_num'] / 360

pcs_ok   = {'3', '4', '5', '6'}
sexe_ok  = {'1', '2'}

masque_revenu = df_dedup['REVENU_num'] > 0
masque_volcot = (df_dedup['VOLCOT_norm'] > 0) & (df_dedup['VOLCOT_norm'] <= 1.0)
masque_sexe   = df_dedup['SEXE'].isin(sexe_ok)

# PCS dans notre fichier contient des codes comme "31.0" -> on vérifie le premier chiffre
if 'PCS' in df_dedup.columns:
    masque_pcs = df_dedup['PCS'].astype(str).str[0].isin({'3', '4', '5', '6'})
else:
    masque_pcs = pd.Series([True] * len(df_dedup), index=df_dedup.index)

masque_total = masque_revenu & masque_volcot & masque_sexe & masque_pcs

rejets     = df_dedup[~masque_total]
df_valide  = df_dedup[masque_total]

logging.warning(f"Contraintes métier : {len(rejets)} rejet(s)")
if len(rejets) > 0:
    rejets.to_csv('output/salaan_rejets.csv', index=False)
    logging.info("Rejets -> output/salaan_rejets.csv")

# Export
df_valide.to_csv('output/salaan_clean.csv', index=False)
logging.info(f"Export : {len(df_valide)} lignes valides -> output/salaan_clean.csv")

print(f"\n=== BILAN NETTOYAGE ===")
print(f"Lignes initiales      : {avant:,}")
print(f"Après déduplication   : {len(df_dedup):,}")
print(f"Rejets contraintes    : {len(rejets):,}")
print(f"Lignes valides finales: {len(df_valide):,}")


# REPONSES AUX QUESTIONS

print("""
=== QUESTION 1 : drop_duplicates() sans vs avec subset=['IDENT'] ? ===
- Sans argument : compare TOUTES les colonnes simultanément.
  Une ligne est doublon uniquement si elle est identique
  sur chaque valeur de chaque colonne.
- Avec subset=['IDENT'] : compare uniquement la colonne IDENT.
  Détecte le même individu même si d'autres colonnes diffèrent.
  Ex : même salarié avec deux salaires enregistrés différemment
  -> sans subset = pas doublon / avec subset = doublon détecté.
""")

print("""
=== QUESTION 2 : Pourquoi normaliser avant de dédoublonner ? ===
- Sans normalisation, "3 " et "3" sont considérés comme différents
  par pandas -> deux lignes identiques ne seraient pas détectées
  comme doublons à cause d'un espace invisible.
- str.strip() supprime les espaces avant/après -> "3 " devient "3"
- Ainsi, la comparaison est fiable et les vrais doublons sont détectés.
- Règle : toujours nettoyer les clés avant de les comparer.
""")

print("""
=== QUESTION 3 : Contrainte métier supplémentaire ? ===
- SALETP_impute >= REVENU_num * VOLCOT_norm :
  Le salaire EQTP doit être supérieur ou égal au revenu annualisé.
  Si SALETP < REVENU/VOLCOT, cela suggère une incohérence entre
  le salaire déclaré et le revenu annuel (ex: primes non comptées
  dans SALETP mais incluses dans REVENU).
- AGE cohérent avec PCS : un salarié de moins de 25 ans (AGE=1)
  ne devrait pas être cadre supérieur (PCS=31) dans la plupart des cas.
""")

print("""
=== QUESTION 4 : Quand loguer dans une table d'audit ? ===
- Toujours loguer dans une table d'audit quand :
  * Le rejet concerne des données réelles (pas des erreurs de format)
  * Le volume de rejets est significatif (> 1% des données)
  * Les données rejetées peuvent être corrigées et réintégrées
  * Une traçabilité est requise (conformité RGPD, audit interne)
- Ne pas loguer silencieusement quand on ne sait pas pourquoi
  une ligne est rejetée -> perte d'information irréversible.
""")