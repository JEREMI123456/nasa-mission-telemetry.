"""ETL pipeline: extracts raw mission CSV, cleans telemetry, and loads 3NF SQLite DB."""

import sqlite3
from pathlib import Path
import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
RAW_CSV_PATH = BASE_DIR / "data" / "raw_nasa_missions.csv"
SCHEMA_PATH = BASE_DIR / "sql" / "schema.sql"
DB_PATH = BASE_DIR / "data" / "nasa_telemetry.db"

IMPUTE_COLS = [
    "orbit_altitude_km",
    "payload_mass_kg",
    "fuel_consumed_tons",
    "burn_duration_sec",
]


def extract(csv_path: Path) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    print(f"[EXTRACT] Loaded {len(df)} raw rows from {csv_path.name}")
    return df


def transform(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    # 1. Remove physically impossible sensor anomalies
    anomaly_mask = (
        (df["payload_mass_kg"] <= 0)
        | (df["fuel_loaded_tons"] <= 0)
        | (df["fuel_consumed_tons"] <= 0)
        | (df["burn_duration_sec"] <= 0)
        | (df["orbit_altitude_km"] <= 0)
        | (df["fuel_consumed_tons"] > df["fuel_loaded_tons"])
    )
    n_anomalies = int(anomaly_mask.sum())
    df = df.loc[~anomaly_mask].reset_index(drop=True)
    print(f"[TRANSFORM] Removed {n_anomalies} sensor anomaly records")

    # 2. Impute missing numeric telemetry using (rocket_vehicle, mission_type) median
    total_missing = int(df[IMPUTE_COLS].isna().sum().sum())
    for col in IMPUTE_COLS:
        group_medians = df.groupby(["rocket_vehicle", "mission_type"])[col].transform("median")
        df[col] = df[col].fillna(group_medians).fillna(df[col].median())

    # Enforce physical upper bound after imputation
    df["fuel_consumed_tons"] = df[["fuel_consumed_tons", "fuel_loaded_tons"]].min(axis=1)
    print(f"[TRANSFORM] Imputed {total_missing} missing values via vehicle/mission median")

    # 3. Compute derived efficiency metrics
    df["fuel_efficiency_ratio"] = (df["payload_mass_kg"] / df["fuel_consumed_tons"]).round(2)
    df["fuel_margin_pct"] = (
        ((df["fuel_loaded_tons"] - df["fuel_consumed_tons"]) / df["fuel_loaded_tons"]) * 100.0
    ).round(2)
    print(f"[TRANSFORM] Computed fuel_efficiency_ratio and fuel_margin_pct for {len(df)} missions")

    return df


def load(df: pd.DataFrame, schema_path: Path, db_path: Path) -> None:
    schema_sql = schema_path.read_text(encoding="utf-8")

    with sqlite3.connect(db_path) as conn:
        conn.executescript(schema_sql)

        # Populate dimension table: rockets
        rockets_df = (
            df[["rocket_vehicle", "manufacturer", "dry_mass_tons", "max_payload_leo_kg"]]
            .drop_duplicates(subset=["rocket_vehicle"])
            .sort_values("rocket_vehicle")
            .reset_index(drop=True)
        )
        rockets_df.to_sql("rockets", conn, if_exists="append", index=False)

        # Map rocket_vehicle -> rocket_id
        rocket_map = dict(
            conn.execute("SELECT rocket_vehicle, rocket_id FROM rockets").fetchall()
        )
        df = df.copy()
        df["rocket_id"] = df["rocket_vehicle"].map(rocket_map)

        # Populate missions table
        missions_df = df[
            [
                "mission_id",
                "rocket_id",
                "launch_date",
                "mission_type",
                "orbit_altitude_km",
                "mission_status",
            ]
        ]
        missions_df.to_sql("missions", conn, if_exists="append", index=False)

        # Populate telemetry_logs table
        telemetry_df = df[
            [
                "mission_id",
                "payload_mass_kg",
                "fuel_loaded_tons",
                "fuel_consumed_tons",
                "burn_duration_sec",
                "fuel_efficiency_ratio",
                "fuel_margin_pct",
            ]
        ]
        telemetry_df.to_sql("telemetry_logs", conn, if_exists="append", index=False)
        conn.commit()

        counts = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("rockets", "missions", "telemetry_logs")
        }

    print(
        f"[LOAD] Loaded {db_path.name} -> "
        f"rockets={counts['rockets']}, "
        f"missions={counts['missions']}, "
        f"telemetry_logs={counts['telemetry_logs']}"
    )


def main() -> None:
    raw_df = extract(RAW_CSV_PATH)
    clean_df = transform(raw_df)
    load(clean_df, SCHEMA_PATH, DB_PATH)


if __name__ == "__main__":
    main()
