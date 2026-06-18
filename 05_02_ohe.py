import pandas as pd

# Chargement
df = pd.read_csv('output/ex1_feature_engineering.csv', dtype=str)

# -- OHE de PCS (référence = Ouvriers '6') --
df['PCS_cat'] = pd.Categorical(df['PCS'], categories=['6','5','4','3'])
ohe_pcs       = pd.get_dummies(df['PCS_cat'], drop_first=True, dtype=int)
ohe_pcs.columns = ['is_Employes', 'is_PI', 'is_Cadres']

# -- OHE de TPPRED (référence = Temps Complet 'C') --
df['TPPRED_cat'] = pd.Categorical(df['TPPRED'], categories=['C','P'])
ohe_tppred       = pd.get_dummies(df['TPPRED_cat'], drop_first=True, dtype=int)
ohe_tppred.columns = ['is_Partiel']

# -- OHE de SECT (référence = Privé '1') --
df['SECT_cat'] = pd.Categorical(df['SECT'], categories=['1','2'])
ohe_sect       = pd.get_dummies(df['SECT_cat'], drop_first=True, dtype=int)
ohe_sect.columns = ['is_FP']

# Concaténation
df = pd.concat([df, ohe_pcs, ohe_tppred, ohe_sect], axis=1)
df = df.drop(columns=['PCS_cat','TPPRED_cat','SECT_cat'], errors='ignore')

# Export et aperçu
df.to_csv('output/ex2_ohe.csv', index=False)
print(df[['PCS','is_Cadres','is_PI','is_Employes',
          'TPPRED','is_Partiel','SECT','is_FP']].head(10).to_string())
print(f"\nEx2 OK -> {len(df)} lignes, {len(df.columns)} colonnes")

print(f"\nDistribution is_Cadres  : {df['is_Cadres'].value_counts().to_dict()}")
print(f"Distribution is_Partiel : {df['is_Partiel'].value_counts().to_dict()}")
print(f"Distribution is_FP      : {df['is_FP'].value_counts().to_dict()}")

# REPONSES AUX QUESTIONS

print("""
 QUESTION 1 : 
- PCS a 4 modalités : '3', '4', '5', '6'
- Avec drop_first=True : on génère k-1 = 4-1 = 3 colonnes binaires
- Les 3 colonnes : is_Employes, is_PI, is_Cadres
- La modalité de référence (Ouvriers '6') est encodée par
  is_Employes=0, is_PI=0, is_Cadres=0 (tous à zéro).
""")

print("""
 QUESTION 2 :
- Les Ouvriers ('6') sont la catégorie avec les revenus les plus bas.
- En régression, les coefficients OHE mesurent l'écart par rapport
  à la référence : is_Cadres=1 -> écart de revenu cadres vs ouvriers.
- Cela donne des interprétations directes et significatives :
  "être cadre vs ouvrier ajoute X€ de revenu en moyenne".
- Si on choisissait les Cadres comme référence, les coefficients
  seraient négatifs (moins que les cadres) -> moins intuitif.
""")

print("""
 QUESTION 3 : 
- Si une nouvelle modalité apparaît (ex: '7' = auto-entrepreneur),
  pd.get_dummies() créerait une nouvelle colonne is_7 que le modèle
  n'a jamais vue -> erreur ou prédiction incorrecte.
- Solutions :
  1. pd.Categorical avec categories fixes : les nouvelles modalités
     sont ignorées (toutes les colonnes OHE = 0).
  2. Vérifier avant transformation : si nouvelle modalité détectée,
     lever une alerte et décider du traitement.
  3. Regrouper les modalités inconnues dans une catégorie "Autre".
""")

print("""
 QUESTION 4 : 
- L'OHE ignore l'ordre naturel des catégories :
  DIPLOME 7 (bac+3) > DIPLOME 1 (sans diplôme) mais OHE les traite
  comme indépendants sans relation d'ordre.
- Alternatives pour variables ordinales :
  1. Encodage ordinal : remplacer par des entiers 1,2,3,4,5,6,7
     -> préserve l'ordre mais suppose des écarts égaux entre niveaux.
  2. Target encoding : remplacer par la moyenne de REVENU par niveau
     -> capture la relation réelle diplôme-revenu.
  3. Conserver comme numérique si les écarts sont réguliers.
- Pour DIPLOME et AGE : l'encodage ordinal est souvent préférable.
""")