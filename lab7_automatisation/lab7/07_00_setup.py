import shutil
import os

LAB6 = ".."

for d in ["data/incoming", "data/processed", "data/logs", "data/reports"]:
    os.makedirs(d, exist_ok=True)

shutil.copy(f"{LAB6}/data/dw_salaan.db",      "data/dw_salaan.db")
shutil.copy(f"{LAB6}/data/salaan_enrich.csv", "data/salaan_enrich.csv")
shutil.copy(f"{LAB6}/data/salaan_delta.csv",  "data/salaan_delta.csv")

for script in ["06_01_modes_chargement.py", "06_02_staging.py", "06_03_surrogate_keys.py"]:
    shutil.copy(f"{LAB6}/{script}", script)

print("Setup Lab 7 OK.")
for root, dirs, files in os.walk("."):
    if ".git" in root or "venv" in root:
        continue
    level = root.count(os.sep)
    print(" " * level + os.path.basename(root) + "/")
    for f in files:
        print(" " * (level + 1) + f)
