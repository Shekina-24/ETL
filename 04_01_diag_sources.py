import pandas as pd
import logging

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')

# Chargement des quatre fichiers
prive   = pd.read_csv('data/prive_stats.csv',  dtype=str)
fp      = pd.read_csv('data/fp_stats.csv',      dtype=str)
ref     = pd.read_csv('data/ref_regions.csv',   dtype=str)
ref_pcs = pd.read_csv('data/ref_pcs.csv',       dtype=str)

logging.info(f"prive_stats   : {len(prive)} lignes | colonnes : {list(prive.columns)}")
logging.info(f"fp_stats      : {len(fp)} lignes | colonnes : {list(fp.columns)}")
logging.info(f"ref_regions   : {len(ref)} lignes | colonnes : {list(ref.columns)}")
logging.info(f"ref_pcs       : {len(ref_pcs)} lignes | colonnes : {list(ref_pcs.columns)}")

# --- Profiling individuel ---
print("\n=== SI PRIVE : codes region ===")
print(prive['code_region'].value_counts())
print(f"Régions distinctes SI Privé : {prive['code_region'].nunique()}")

print("\n=== SI FP : abréviations region ===")
print(fp['abrev_region'].value_counts())
print(f"Régions distinctes SI FP : {fp['abrev_region'].nunique()}")

# --- Tentative de jointure directe ---
print("\n=== TENTATIVE DE JOINTURE DIRECTE ===")
jointure_directe = pd.merge(
    prive, fp,
    left_on='code_region', right_on='abrev_region',
    how='inner'
)
print(f"Lignes produites par la jointure directe : {len(jointure_directe)}")
if len(jointure_directe) == 0:
    print("-> Aucune correspondance : formats de codes région incompatibles.")
    print("   SI Privé utilise des codes numériques (11, 84...)")
    print("   SI FP utilise des abréviations (IDF, ARA...)")

# --- Différences de format ---
print("\n=== DIFFERENCES DE FORMAT ===")
codes_prive = prive['code_region'].dropna().unique()[:4].tolist()
codes_fp    = fp['abrev_region'].dropna().unique()[:4].tolist()
exemples    = pd.DataFrame({'SI_Prive': codes_prive, 'SI_FP': codes_fp})
print(exemples.to_string(index=False))
print("\nDifférences observées :")
print("1. Format numérique (11, 84) vs alphabétique (IDF, ARA)")
print("2. Longueur différente : 2 chiffres vs 3 lettres")

# --- Jointure via référentiel ---
print("\n=== JOINTURE VIA REFERENTIEL (vérification) ===")
merge_ref = pd.merge(
    prive, ref,
    left_on='code_region', right_on='code_insee',
    how='left'
)
nb_resolus = merge_ref['libelle'].notna().sum()
print(f"Lignes résolues via référentiel : {nb_resolus}/{len(prive)}")
print(f"Lignes non résolues (orphelins) : {len(prive) - nb_resolus}")


# REPONSES AUX QUESTIONS

print("""
=== QUESTION 1 : Jointure code_region='11' = abrev_region='IDF' ? ===
- Non, la jointure produit 0 ligne.
- '11' != 'IDF' : pandas compare les chaînes exactement.
- Les deux valeurs désignent la même région mais avec des formats
  totalement différents.
""")

print("""
QUESTION 2 : Deux différences de format ? ===
1. Type de code : numérique (11, 24, 84) vs alphabétique (IDF, CVL, ARA)
2. Longueur : 2 caractères (chiffres) vs 3 caractères (lettres majuscules)
""")

print("""
 QUESTION 3 : 
- Il s'agit de CONFORMITE, pas de nettoyage.
- Le nettoyage corrige les erreurs dans une source isolée
- La conformité aligne plusieurs sources entre elles sur
 
""")

print("""
 QUESTION 4 : 
- ref_regions.csv est le REFERENTIEL PIVOT (aussi appelé "conformed dimension").
- Il joue le rôle de traducteur entre les deux systèmes :
  * code_insee = clé technique unique et universelle
  * abreviation = clé du SI Fonction Publique
  * libelle = libellé officiel commun aux deux systèmes

""")