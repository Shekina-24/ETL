import subprocess, sys, time

scripts = [
    ("Init DB",               "06_00_init_db.py"),
    ("Ex1 Modes chargement",  "06_01_modes_chargement.py"),
    ("Ex2 Staging bulk",      "06_02_staging.py"),
    ("Ex3 Surrogate Keys",    "06_03_surrogate_keys.py"),
    ("Ex4 Partition du jour", "06_04_partition_du_jour.py"),
    ("Ex5 Audit + Watermark", "06_05_audit_watermark.py"),
]

for label, script in scripts:
    print(f"\n{'='*50}\n {label}\n{'='*50}")
    t0 = time.time()
    r  = subprocess.run([sys.executable, script],
                        capture_output=True, text=True)
    dt = time.time() - t0
    if r.returncode != 0:
        print(f"[ERREUR] {script}\n{r.stderr}")
        sys.exit(1)
    print(r.stdout.strip())
    print(f"-> OK en {dt:.1f}s")

print("\n[MASTER] Pipeline Lab 6 SALAAN termine avec succes.")