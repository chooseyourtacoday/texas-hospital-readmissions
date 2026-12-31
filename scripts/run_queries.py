#!/usr/bin/env python3
"""Run the commented SQL files and export CSV results for Tableau."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "processed" / "texas_hospitals.sqlite"
SQL_DIR = ROOT / "sql"
EXPORT_DIR = ROOT / "data" / "exports"

QUERIES = [
    "00_data_coverage.sql",
    "01_statewide_err_by_condition.sql",
    "02_hospitals_err_gt_1.sql",
    "03_dfw_err.sql",
    "03b_dfw_err_summary.sql",
    "04_worst_offenders.sql",
    "04b_quality_team_first_look.sql",
    "05_penalty_summary.sql",
    "05b_penalty_by_hospital.sql",
    "06_err_vs_hcahps.sql",
    "06b_err_hcahps_hospital.sql",
    "07_err_by_type_ownership.sql",
    "07b_err_by_hospital_type.sql",
    "08_tableau_hospital_scorecard.sql",
]


def main() -> int:
    if not DB_PATH.exists():
        raise SystemExit(f"Database not found: {DB_PATH}. Run scripts/clean_and_load.py first.")

    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        for filename in QUERIES:
            sql_path = SQL_DIR / filename
            sql = sql_path.read_text(encoding="utf-8")
            frame = pd.read_sql_query(sql, conn)
            export_path = EXPORT_DIR / (sql_path.stem + ".csv")
            frame.to_csv(export_path, index=False)
            print(f"{filename}: {len(frame)} rows -> {export_path.relative_to(ROOT)}")

        # SQLite has no built-in CORR(). This companion export records the
        # Pearson correlation cited in the README.
        scatter = pd.read_sql_query(
            """
            SELECT mean_err, hcahps_star_rating, n_measures_err_gt_1
            FROM hospital_scorecard
            WHERE in_hrrp_file = 1
              AND n_measures_with_err > 0
              AND hcahps_star_rating IS NOT NULL
              AND mean_err IS NOT NULL
            """,
            conn,
        )
        corr = pd.DataFrame(
            [
                {
                    "n_hospitals": int(len(scatter)),
                    "pearson_mean_err_vs_hcahps_star": round(
                        float(scatter["mean_err"].corr(scatter["hcahps_star_rating"])), 3
                    ),
                    "pearson_n_measures_err_gt_1_vs_hcahps_star": round(
                        float(scatter["n_measures_err_gt_1"].corr(scatter["hcahps_star_rating"])), 3
                    ),
                    "note": "Association only. HRRP and HCAHPS cover different periods.",
                }
            ]
        )
        corr_path = EXPORT_DIR / "06c_err_hcahps_correlation.csv"
        corr.to_csv(corr_path, index=False)
        print(f"06c_err_hcahps_correlation: {len(corr)} rows -> {corr_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
