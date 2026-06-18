import subprocess, sys, time, shutil

scripts = [
    ('Preparation referentiels',  '05_00_preparer_donnees.py'),
    ('Ex1 Feature Engineering',   '05_01_feature_engineering.py'),
    ('Ex2 One-Hot Encoding',      '05_02_ohe.py'),
    ('Ex3 Variables derivees',    '05_03_variables_derivees.py'),
    ('Ex4 Jointures heterogenes', '05_04_jointures.py'),
    ('Ex5 SCD Types 1/2/3',       '05_05_scd.py'),
]

for label, script in scripts:
    print(f"\n{'='*55}\n {label}\n{'='*55}")
    t0     = time.time()
    result = subprocess.run([sys.executable, script],
                            capture_output=True, text=True)
    dt     = time.time() - t0
    if result.returncode != 0:
        print(f"[ERREUR] {script}")
        print(result.stderr)
        sys.exit(1)
    print(result.stdout.strip())
    print(f"-> OK en {dt:.1f}s")

shutil.copy('output/ex4_jointures.csv', 'output/salaan_enrich.csv')
print("\n[MASTER] salaan_enrich.csv produit.")
print("[MASTER] Pipeline Lab 5 terminé avec succès.")