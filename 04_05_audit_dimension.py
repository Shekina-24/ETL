import pandas as pd
import logging
import os
from datetime import datetime

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
os.makedirs('output', exist_ok=True)

# Chargement
df = pd.read_csv('output/prive_stats_valide.csv', dtype=str)
logging.info(f"Lignes chargées : {len(df)}")

# Constantes d'audit
PIPELINE_VERSION = 'v1.0'
DATE_RUN         = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
NB_SCREENS_OK    = 3
SOURCE           = 'SALAAN_2022'

# Ajout des 5 colonnes d'audit
df['audit_pipeline']   = PIPELINE_VERSION
df['audit_date_run']   = DATE_RUN
df['audit_confiance']  = 'Fiable'
df['audit_screens_ok'] = NB_SCREENS_OK
df['audit_source']     = SOURCE

# Marquer les ouvriers (PCS=6) comme 'A_verifier'
df.loc[df['code_pcs'] == '6', 'audit_confiance'] = 'A_verifier'

# Affichage
print("\n=== Statistiques privé avec Audit Dimension ===")
cols_audit = [c for c in [
    'code_region', 'code_pcs', 'revenu_moyen_eur',
    'audit_pipeline', 'audit_date_run',
    'audit_confiance', 'audit_screens_ok', 'audit_source'
] if c in df.columns]
print(df[cols_audit].to_string(index=False))

# Bilan
nb_fiables  = (df['audit_confiance'] == 'Fiable').sum()
nb_a_verif  = (df['audit_confiance'] == 'A_verifier').sum()
logging.info(f"Fiables : {nb_fiables} | A vérifier : {nb_a_verif}")

# Export
df.to_csv('output/prive_stats_audit.csv', index=False)
logging.info(f"Export : {len(df)} lignes -> output/prive_stats_audit.csv")


# REPONSES AUX QUESTIONS

print("""
QUESTION 1 : 
- Error Event Fact Table : consigne les ECHECS du pipeline.
  Chaque ligne = une anomalie détectée (rejet, orphelin, erreur).
  Répond à : "Qu'est-ce qui a été rejeté et pourquoi ?"
  Destinataire : équipe data quality, ingénieurs ETL.

- Audit Dimension : documente la QUALITE des données chargées.
  Chaque ligne de faits reçoit ses métadonnées de confiance.
  Répond à : "Dans quelles conditions cette donnée a-t-elle été produite ?"
  Destinataire : analystes et data scientists qui consomment les données.

""")

print("""
 QUESTION 2 : 
- Colonne à utiliser : audit_confiance
- Filtre pandas :
  df_fiable = df[df['audit_confiance'] == 'Fiable']
  ou
  df_fiable = df[df['audit_confiance'] != 'A_verifier']
""")

print("""
 QUESTION 3 :
- Si les règles de calcul changent entre v1.0 et v2.0,
  un analyste peut identifier quelle version a produit
  chaque ligne de données.
- Permet de rejouer uniquement les données produites par
  une version défectueuse sans retraiter tout le dataset.
"
""")

print("""
 QUESTION 4 : 
1. "Quelle proportion des données chargées est fiable ?"
   -> df['audit_confiance'].value_counts()
   L'EEFT ne parle que des rejets, pas des données acceptées.

2. "Les données de quelle version du pipeline sont les plus fiables ?"
   -> df.groupby('audit_pipeline')['audit_confiance']
      .value_counts(normalize=True)
   L'EEFT consigne les erreurs mais ne relie pas les succès
   à une version spécifique du pipeline.
""")