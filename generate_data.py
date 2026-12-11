"""Synthetic NASA mission telemetry generator (2015-2026)."""

from datetime import datetime, timedelta
from pathlib import Path
import numpy as np
import pandas as pd

SEED = 42
N_MISSIONS = 800

ROCKET_SPECS = {
    "Falcon 9": {
        "manufacturer": "SpaceX",
        "dry_mass_tons": 25.6,
        "max_payload_leo_kg": 22800.0,
        "base_fuel_tons": 411.0,
        "burn_rate_tps": 1.05,
        "success_prob": 0.96,
        "weight": 0.34,
    },
    "SLS Block 1": {
        "manufacturer": "NASA / Boeing",
        "dry_mass_tons": 105.0,
        "max_payload_leo_kg": 95000.0,
        "base_fuel_tons": 2380.0,
        "burn_rate_tps": 4.85,
        "success_prob": 0.93,
        "weight": 0.14,
    },
    "Atlas V": {
        "manufacturer": "ULA",
        "dry_mass_tons": 21.0,
        "max_payload_leo_kg": 18850.0,
        "base_fuel_tons": 284.0,
        "burn_rate_tps": 0.85,
        "success_prob": 0.95,
        "weight": 0.22,
    },
    "Vulcan Centaur": {
        "manufacturer": "ULA",
        "dry_mass_tons": 28.0,
        "max_payload_leo_kg": 27200.0,
        "base_fuel_tons": 450.0,
        "burn_rate_tps": 1.15,
        "success_prob": 0.94,
        "weight": 0.16,
    },
    "Starship Prototype": {
        "manufacturer": "SpaceX",
        "dry_mass_tons": 120.0,
        "max_payload_leo_kg": 100000.0,
        "base_fuel_tons": 4600.0,
        "burn_rate_tps": 9.20,
        "success_prob": 0.85,
        "weight": 0.14,
    },
}

MISSION_PROFILES = {
    "LEO Cargo": {
        "alt_range": (320.0, 1100.0),
        "payload_frac": (0.45, 0.92),
        "fuel_load_factor": (0.82, 0.95),
        "weight": 0.38,
    },
    "ISS Resupply": {
        "alt_range": (395.0, 425.0),
        "payload_frac": (0.35, 0.72),
        "fuel_load_factor": (0.78, 0.90),
        "weight": 0.28,
    },
    "Lunar Orbital": {
        "alt_range": (356000.0, 405000.0),
        "payload_frac": (0.18, 0.42),
        "fuel_load_factor": (0.92, 1.00),
        "weight": 0.20,
    },
    "Deep Space Probe": {
        "alt_range": (550000.0, 2400000.0),
        "payload_frac": (0.08, 0.25),
        "fuel_load_factor": (0.95, 1.00),
        "weight": 0.14,
    },
}


def generate_missions(n_missions: int = N_MISSIONS, seed: int = SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    rockets = list(ROCKET_SPECS.keys())
    rocket_weights = [ROCKET_SPECS[r]["weight"] for r in rockets]
    missions = list(MISSION_PROFILES.keys())
    mission_weights = [MISSION_PROFILES[m]["weight"] for m in missions]

    start_date = datetime(2015, 1, 1)
    total_days = (datetime(2026, 12, 31) - start_date).days

    records = []
    for idx in range(1, n_missions + 1):
        vehicle = rng.choice(rockets, p=rocket_weights)
        r_spec = ROCKET_SPECS[vehicle]

        # Vulcan Centaur and Starship Prototype begin flying from 2020 onward
        if vehicle in ("Vulcan Centaur", "Starship Prototype"):
            min_day = (datetime(2020, 1, 1) - start_date).days
            launch_dt = start_date + timedelta(days=int(rng.integers(min_day, total_days + 1)))
        else:
            launch_dt = start_date + timedelta(days=int(rng.integers(0, total_days + 1)))

        m_type = rng.choice(missions, p=mission_weights)
        m_prof = MISSION_PROFILES[m_type]

        orbit_alt = rng.uniform(*m_prof["alt_range"])
        payload_frac = rng.uniform(*m_prof["payload_frac"])
        payload_mass = r_spec["max_payload_leo_kg"] * payload_frac

        load_factor = rng.uniform(*m_prof["fuel_load_factor"])
        fuel_loaded = r_spec["base_fuel_tons"] * load_factor * rng.uniform(0.97, 1.03)

        # Fuel consumed scales with payload mass fraction and mission energy
        energy_mult = 0.88 if m_type in ("LEO Cargo", "ISS Resupply") else 0.94
        consumption_ratio = np.clip(
            energy_mult + 0.08 * payload_frac + rng.normal(0.0, 0.015),
            0.80,
            0.992,
        )
        fuel_consumed = fuel_loaded * consumption_ratio

        # Burn duration correlates with consumed fuel and vehicle burn rate
        burn_duration = (fuel_consumed / r_spec["burn_rate_tps"]) * rng.uniform(0.95, 1.05)

        p_success = r_spec["success_prob"]
        roll = rng.random()
        if roll < p_success:
            status = "Success"
        elif roll < p_success + (1.0 - p_success) * 0.45:
            status = "Partial Failure"
        else:
            status = "Failure"

        records.append(
            {
                "mission_id": f"NASA-{launch_dt.year}-{idx:04d}",
                "launch_date": launch_dt.strftime("%Y-%m-%d"),
                "rocket_vehicle": vehicle,
                "manufacturer": r_spec["manufacturer"],
                "dry_mass_tons": r_spec["dry_mass_tons"],
                "max_payload_leo_kg": r_spec["max_payload_leo_kg"],
                "mission_type": m_type,
                "orbit_altitude_km": round(orbit_alt, 2),
                "mission_status": status,
                "payload_mass_kg": round(payload_mass, 2),
                "fuel_loaded_tons": round(fuel_loaded, 2),
                "fuel_consumed_tons": round(fuel_consumed, 2),
                "burn_duration_sec": round(burn_duration, 1),
            }
        )

    df = pd.DataFrame(records).sort_values("launch_date").reset_index(drop=True)

    # Inject ~2% missing values across telemetry and orbit columns
    nullable_cols = [
        "orbit_altitude_km",
        "payload_mass_kg",
        "fuel_consumed_tons",
        "burn_duration_sec",
    ]
    n_missing_per_col = max(1, int(round(0.005 * len(df))))  # ~2% total cells across 4 cols
    for col in nullable_cols:
        miss_idx = rng.choice(df.index, size=n_missing_per_col, replace=False)
        df.loc[miss_idx, col] = np.nan

    # Inject 4 distinct sensor anomalies (negative or physically impossible readings)
    anomaly_indices = rng.choice(df.dropna().index, size=4, replace=False)
    df.loc[anomaly_indices[0], "fuel_consumed_tons"] = -142.5
    df.loc[anomaly_indices[1], "payload_mass_kg"] = -3200.0
    df.loc[anomaly_indices[2], "burn_duration_sec"] = -45.0
    df.loc[anomaly_indices[3], "fuel_consumed_tons"] = (
        df.loc[anomaly_indices[3], "fuel_loaded_tons"] * 3.8
    )

    return df


def main() -> None:
    output_path = Path(__file__).resolve().parent / "data" / "raw_nasa_missions.csv"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df = generate_missions()
    df.to_csv(output_path, index=False)
    print(f"Generated {len(df)} raw mission records at {output_path}")


if __name__ == "__main__":
    main()
