import time
import subprocess
import sys
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileCreatedEvent

WATCH_DIR = "data/incoming"
PATTERN = "salaan_delta_*.csv"

class SalaanFileHandler(FileSystemEventHandler):
    def on_created(self, event):
        if event.is_directory:
            return
        path = Path(event.src_path)
        if path.match(PATTERN):
            print(f"[TRIGGER] Fichier detecte : {path.name}")
            self.trigger_pipeline(path)

    def trigger_pipeline(self, filepath):
        print(f"[PIPELINE] Lancement pour {filepath.name}")
        result = subprocess.run(
            [sys.executable, "07_01_orchestration.py", str(filepath)],
            capture_output=True,
            text=True
        )
        if result.returncode == 0:
            print("[PIPELINE] Termine avec succes")
        else:
            print(f"[PIPELINE] ERREUR :\n{result.stderr}")

def start_watcher():
    Path(WATCH_DIR).mkdir(parents=True, exist_ok=True)
    handler = SalaanFileHandler()
    observer = Observer()
    observer.schedule(handler, WATCH_DIR, recursive=False)
    observer.start()
    print(f"[WATCHER] Surveillance de {WATCH_DIR} -- Ctrl+C pour arreter")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
        observer.join()

if __name__ == "__main__":
    start_watcher()
