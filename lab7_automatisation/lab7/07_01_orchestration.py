import subprocess
import sys
import time
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

PIPELINE_SCRIPTS = [
    "06_01_modes_chargement.py",
    "06_02_staging.py",
    "06_03_surrogate_keys.py",
]

PARALLEL_SCRIPTS = [
    "06_01_modes_chargement.py",
    "06_02_staging.py",
]

def run_script(script_name):
    start = time.time()
    print(f"[{datetime.now():%H:%M:%S}] Demarrage : {script_name}")
    result = subprocess.run(
        [sys.executable, script_name],
        capture_output=True,
        text=True
    )
    duration = time.time() - start
    return {
        "script": script_name,
        "returncode": result.returncode,
        "duration": round(duration, 2),
        "stdout": result.stdout,
        "stderr": result.stderr,
    }

def run_sequential(scripts):
    results = []
    start_total = time.time()
    for script in scripts:
        res = run_script(script)
        results.append(res)
        if res["returncode"] != 0:
            print(f"ERREUR dans {script} -- pipeline arrete")
            print(res["stderr"])
            break
    total_duration = round(time.time() - start_total, 2)
    success = sum(1 for r in results if r["returncode"] == 0)
    errors  = len(results) - success
    print(f"\nResume : {success} succes / {errors} echec(s) -- duree totale : {total_duration}s")
    return results

def run_parallel(scripts, max_workers=2):
    results = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(run_script, s): s for s in scripts}
        for future in as_completed(futures):
            results.append(future.result())
    return results

if __name__ == "__main__":
    print("=== Pipeline SALAAN -- Execution sequentielle ===")
    results = run_sequential(PIPELINE_SCRIPTS)
    for r in results:
        status = "OK" if r["returncode"] == 0 else "ERREUR"
        print(f"[{status}] {r['script']} ({r['duration']}s)")

    print("\n=== Pipeline SALAAN -- Execution parallele ===")
    results_p = run_parallel(PARALLEL_SCRIPTS)
    for r in results_p:
        status = "OK" if r["returncode"] == 0 else "ERREUR"
        print(f"[{status}] {r['script']} ({r['duration']}s)")
