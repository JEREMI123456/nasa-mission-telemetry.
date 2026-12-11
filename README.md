# NASA Mission Telemetry & Fuel Efficiency

An end-to-end data pipeline and interactive analytics dashboard evaluating simulated NASA launch performance and propellant efficiency from 2015 to 2026.

Author: Jeremie ADIMI (1st Year Bachelor in Data Science & Digitalisation)

## Relational Architecture (3NF)

Raw mission records are normalized into three Third Normal Form (3NF) tables inside `data/nasa_telemetry.db` using `sql/schema.sql`:

- `rockets` (`rocket_id` PK): Launch vehicle reference dimension (`rocket_vehicle`, `manufacturer`, `dry_mass_tons`, `max_payload_leo_kg`).
- `missions` (`mission_id` PK, `rocket_id` FK): Mission metadata (`launch_date`, `mission_type`, `orbit_altitude_km`, `mission_status`).
- `telemetry_logs` (`log_id` PK, `mission_id` FK): Propellant and burn telemetry (`payload_mass_kg`, `fuel_loaded_tons`, `fuel_consumed_tons`, `burn_duration_sec`, `fuel_efficiency_ratio`, `fuel_margin_pct`).

## ETL Pipeline

1. `generate_data.py` produces `data/raw_nasa_missions.csv` with 800 simulated missions across 5 launch vehicles and 4 mission profiles, including ~2% missing values and 4 sensor anomalies.
2. `etl_pipeline.py` (built exclusively with `pandas` and `sqlite3`) removes physically impossible sensor readings, imputes missing telemetry using `(rocket_vehicle, mission_type)` medians, computes `fuel_efficiency_ratio` (kg payload per ton of fuel consumed) and `fuel_margin_pct`, and loads the normalized SQLite database.

## Memory Optimization

Designed to run comfortably under 4 GB of RAM:
- Normalized storage eliminates repeated vehicle metadata across mission logs.
- Indexed foreign keys and launch dates speed up SQL `JOIN` queries without full-table pandas merges in memory.
- Streamlit `@st.cache_data` caches SQL query results across user interactions.

## Quickstart

```bash
pip install -r requirements.txt
python generate_data.py
python etl_pipeline.py
streamlit run app.py
```
