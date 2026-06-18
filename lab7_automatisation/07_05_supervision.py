import sqlite3
import pandas as pd
import json
from datetime import datetime
from contextlib import contextmanager
from pathlib import Path

DB_PATH = "data/dw_salaan.db"

def create_supervision_table(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS etl_run_history (
            run_id       INTEGER PRIMARY KEY AUTOINCREMENT,
            pipeline     TEXT NOT NULL,
            step         TEXT NOT NULL,
            started_at   TEXT NOT NULL,
            finished_at  TEXT,
            status       TEXT CHECK(status IN ('running','success','error')),
            rows_in      INTEGER DEFAULT 0,
            rows_out     INTEGER DEFAULT 0,
            error_msg    TEXT,
            metrics_json TEXT
        )
    """)
    conn.commit()

@contextmanager
def track_step(conn, pipeline, step):
    started_at = datetime.now().isoformat()
    ctx = {"rows_in": 0, "rows_out": 0, "metrics": {}}
    cursor = conn.execute(
        "INSERT INTO etl_run_history (pipeline, step, started_at, status) VALUES (?,?,?,'running')",
        (pipeline, step, started_at)
    )
    run_id = cursor.lastrowid
    conn.commit()
    try:
        yield ctx
        conn.execute("""
            UPDATE etl_run_history
            SET finished_at=?, status='success', rows_in=?, rows_out=?, metrics_json=?
            WHERE run_id=?
        """, (datetime.now().isoformat(), ctx["rows_in"], ctx["rows_out"],
              json.dumps(ctx["metrics"]), run_id))
        conn.commit()
    except Exception as e:
        conn.execute("""
            UPDATE etl_run_history
            SET finished_at=?, status='error', error_msg=?
            WHERE run_id=?
        """, (datetime.now().isoformat(), str(e), run_id))
        conn.commit()
        raise

def step_chargement(conn):
    with track_step(conn, "SALAAN", "chargement") as ctx:
        df = pd.read_csv("data/salaan_enrich.csv", low_memory=False)
        # Normaliser les noms de colonnes en minuscules pour eviter conflits SQLite
        df.columns = df.columns.str.lower()
        df = df.loc[:, ~df.columns.duplicated()]
        ctx["rows_in"] = len(df)
        conn.execute("DROP TABLE IF EXISTS fact_salaire_staging_tmp")
        conn.commit()
        df.to_sql("fact_salaire_staging_tmp", conn, if_exists="replace", index=False)
        ctx["rows_out"] = len(df)
        ctx["metrics"]["nb_colonnes"] = len(df.columns)

def step_staging(conn):
    with track_step(conn, "SALAAN", "staging") as ctx:
        df = pd.read_sql("SELECT * FROM fact_salaire_staging", conn)
        ctx["rows_in"] = len(df)
        df["REVENU_num"] = pd.to_numeric(df["REVENU_num"], errors="coerce")
        stats = df["REVENU_num"].agg(["mean", "min", "max"]).to_dict()
        ctx["metrics"]["REVENU_num_stats"] = {k: round(v, 2) for k, v in stats.items()}
        ctx["rows_out"] = len(df)

def generate_report(conn):
    df = pd.read_sql("""
        SELECT pipeline, step, started_at, status,
               rows_in, rows_out, error_msg,
               ROUND((JULIANDAY(finished_at)-JULIANDAY(started_at))*86400,2) AS duration_sec
        FROM etl_run_history
        ORDER BY run_id DESC LIMIT 20
    """, conn)

    lines = [
        "=" * 60,
        "RAPPORT DE SUPERVISION -- Pipeline SALAAN",
        f"Genere le {datetime.now():%Y-%m-%d %H:%M:%S}",
        "=" * 60,
    ]
    for _, row in df.iterrows():
        icon = "OK" if row["status"] == "success" else "!!"
        lines.append(
            f"[{icon}] {row['step']:<20} {row['duration_sec']:>6.1f}s  "
            f"in={row['rows_in']:>6}  out={row['rows_out']:>6}  {row['status']}"
        )
        if row["status"] == "error" and row["error_msg"]:
            lines.append(f"     ERREUR : {row['error_msg']}")

    lines.append("-" * 60)
    errors = df[df["status"] == "error"]
    if not errors.empty:
        lines.append(f"ANOMALIE : {len(errors)} etape(s) en erreur")
    slow = df[df["duration_sec"] > 60]
    if not slow.empty:
        lines.append(f"ANOMALIE : {len(slow)} etape(s) > 60 secondes")
    lines.append("=" * 60)
    return "\n".join(lines)

if __name__ == "__main__":
    conn = sqlite3.connect(DB_PATH)
    create_supervision_table(conn)
    try:
        step_chargement(conn)
        step_staging(conn)
    except Exception as e:
        print(f"Erreur : {e}")
    report = generate_report(conn)
    print(report)
    Path("data/reports").mkdir(parents=True, exist_ok=True)
    report_path = f"data/reports/supervision_{datetime.now():%Y%m%d_%H%M%S}.txt"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"\nRapport sauvegarde : {report_path}")
    conn.close()
