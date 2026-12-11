-- 3NF relational schema for NASA simulated mission telemetry

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS telemetry_logs;
DROP TABLE IF EXISTS missions;
DROP TABLE IF EXISTS rockets;

CREATE TABLE rockets (
    rocket_id INTEGER PRIMARY KEY AUTOINCREMENT,
    rocket_vehicle TEXT NOT NULL UNIQUE,
    manufacturer TEXT NOT NULL,
    dry_mass_tons REAL NOT NULL CHECK (dry_mass_tons > 0),
    max_payload_leo_kg REAL NOT NULL CHECK (max_payload_leo_kg > 0)
);

CREATE TABLE missions (
    mission_id TEXT PRIMARY KEY,
    rocket_id INTEGER NOT NULL,
    launch_date TEXT NOT NULL,
    mission_type TEXT NOT NULL,
    orbit_altitude_km REAL NOT NULL CHECK (orbit_altitude_km > 0),
    mission_status TEXT NOT NULL,
    FOREIGN KEY (rocket_id) REFERENCES rockets(rocket_id)
);

CREATE TABLE telemetry_logs (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    mission_id TEXT NOT NULL UNIQUE,
    payload_mass_kg REAL NOT NULL CHECK (payload_mass_kg > 0),
    fuel_loaded_tons REAL NOT NULL CHECK (fuel_loaded_tons > 0),
    fuel_consumed_tons REAL NOT NULL CHECK (fuel_consumed_tons > 0),
    burn_duration_sec REAL NOT NULL CHECK (burn_duration_sec > 0),
    fuel_efficiency_ratio REAL NOT NULL,
    fuel_margin_pct REAL NOT NULL,
    FOREIGN KEY (mission_id) REFERENCES missions(mission_id)
);

CREATE INDEX idx_missions_rocket_id ON missions(rocket_id);
CREATE INDEX idx_missions_launch_date ON missions(launch_date);
CREATE INDEX idx_telemetry_mission_id ON telemetry_logs(mission_id);
