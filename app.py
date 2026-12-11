"""Streamlit analytics dashboard for NASA simulated mission telemetry."""

import sqlite3
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "data" / "nasa_telemetry.db"
SCHEMA_PATH = BASE_DIR / "sql" / "schema.sql"

st.set_page_config(
    page_title="NASA Mission Telemetry & Fuel Efficiency",
    layout="wide",
)


@st.cache_data(show_spinner=False)
def load_mission_data() -> pd.DataFrame:
    query = """
        SELECT
            m.mission_id,
            m.launch_date,
            CAST(strftime('%Y', m.launch_date) AS INTEGER) AS launch_year,
            r.rocket_vehicle,
            r.manufacturer,
            r.dry_mass_tons,
            r.max_payload_leo_kg,
            m.mission_type,
            m.orbit_altitude_km,
            m.mission_status,
            t.payload_mass_kg,
            t.fuel_loaded_tons,
            t.fuel_consumed_tons,
            t.burn_duration_sec,
            t.fuel_efficiency_ratio,
            t.fuel_margin_pct
        FROM missions AS m
        INNER JOIN rockets AS r ON m.rocket_id = r.rocket_id
        INNER JOIN telemetry_logs AS t ON m.mission_id = t.mission_id
        ORDER BY m.launch_date DESC
    """
    with sqlite3.connect(DB_PATH) as conn:
        df = pd.read_sql_query(query, conn)
    return df


@st.cache_data(show_spinner=False)
def load_table_counts() -> pd.DataFrame:
    tables = ("rockets", "missions", "telemetry_logs")
    rows = []
    with sqlite3.connect(DB_PATH) as conn:
        for table in tables:
            count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            rows.append({"table_name": table, "row_count": count})
    return pd.DataFrame(rows)


def main() -> None:
    st.title("NASA Mission Telemetry & Fuel Efficiency")
    st.caption(
        "Simulated launch performance and propellant efficiency analytics (2015-2026) | Author: Jeremie ADIMI"
    )

    if not DB_PATH.exists():
        st.error("Database not found at data/nasa_telemetry.db. Run etl_pipeline.py first.")
        st.stop()

    df = load_mission_data()

    # Sidebar filters
    st.sidebar.header("Mission Filters")

    vehicles = sorted(df["rocket_vehicle"].unique().tolist())
    selected_vehicles = st.sidebar.multiselect(
        "Launch Vehicle",
        options=vehicles,
        default=vehicles,
    )

    mission_types = sorted(df["mission_type"].unique().tolist())
    selected_types = st.sidebar.multiselect(
        "Mission Type",
        options=mission_types,
        default=mission_types,
    )

    min_year = int(df["launch_year"].min())
    max_year = int(df["launch_year"].max())
    year_range = st.sidebar.slider(
        "Launch Year Range",
        min_value=min_year,
        max_value=max_year,
        value=(min_year, max_year),
    )

    filtered_df = df[
        df["rocket_vehicle"].isin(selected_vehicles)
        & df["mission_type"].isin(selected_types)
        & df["launch_year"].between(year_range[0], year_range[1])
    ]

    tab_analytics, tab_schema = st.tabs(
        ["Mission Analytics & Fuel Efficiency", "Data Architecture & Schema"]
    )

    with tab_analytics:
        if filtered_df.empty:
            st.warning("No missions match the selected filters.")
        else:
            # 4 KPIs
            total_missions = len(filtered_df)
            success_rate = (filtered_df["mission_status"] == "Success").mean() * 100.0
            avg_efficiency = filtered_df["fuel_efficiency_ratio"].mean()
            total_payload_tons = filtered_df["payload_mass_kg"].sum() / 1000.0

            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Filtered Missions", f"{total_missions:,}")
            k2.metric("Success Rate", f"{success_rate:.1f}%")
            k3.metric("Mean Fuel Efficiency", f"{avg_efficiency:.2f} kg/t")
            k4.metric("Total Payload in Orbit", f"{total_payload_tons:,.1f} t")

            st.subheader("Propellant Efficiency & Mission Dynamics")
            c1, c2 = st.columns(2)

            with c1:
                eff_by_vehicle = (
                    filtered_df.groupby("rocket_vehicle", as_index=False)["fuel_efficiency_ratio"]
                    .mean()
                    .sort_values("fuel_efficiency_ratio", ascending=False)
                )
                fig_eff = px.bar(
                    eff_by_vehicle,
                    x="rocket_vehicle",
                    y="fuel_efficiency_ratio",
                    color="rocket_vehicle",
                    title="Mean Fuel Efficiency by Launch Vehicle (kg payload / ton fuel)",
                    labels={
                        "rocket_vehicle": "Launch Vehicle",
                        "fuel_efficiency_ratio": "Efficiency (kg/t)",
                    },
                )
                fig_eff.update_layout(showlegend=False)
                st.plotly_chart(fig_eff, use_container_width=True)

            with c2:
                fig_corr = px.scatter(
                    filtered_df,
                    x="fuel_consumed_tons",
                    y="payload_mass_kg",
                    color="mission_type",
                    hover_data=["mission_id", "rocket_vehicle", "fuel_efficiency_ratio"],
                    title="Payload Mass vs. Fuel Consumed by Mission Type",
                    labels={
                        "fuel_consumed_tons": "Fuel Consumed (tons)",
                        "payload_mass_kg": "Payload Mass (kg)",
                        "mission_type": "Mission Type",
                    },
                    opacity=0.75,
                )
                st.plotly_chart(fig_corr, use_container_width=True)

            annual_fuel = (
                filtered_df.groupby("launch_year", as_index=False)["fuel_consumed_tons"]
                .sum()
                .sort_values("launch_year")
            )
            fig_annual = px.line(
                annual_fuel,
                x="launch_year",
                y="fuel_consumed_tons",
                markers=True,
                title="Annual Total Fuel Consumption (tons)",
                labels={
                    "launch_year": "Launch Year",
                    "fuel_consumed_tons": "Total Fuel Consumed (tons)",
                },
            )
            st.plotly_chart(fig_annual, use_container_width=True)

            st.subheader("Latest Missions")
            display_cols = [
                "mission_id",
                "launch_date",
                "rocket_vehicle",
                "mission_type",
                "mission_status",
                "payload_mass_kg",
                "fuel_consumed_tons",
                "fuel_efficiency_ratio",
                "fuel_margin_pct",
            ]
            latest_df = filtered_df[display_cols].head(100)
            st.dataframe(latest_df, use_container_width=True, hide_index=True)

            csv_bytes = filtered_df[display_cols].to_csv(index=False).encode("utf-8")
            st.download_button(
                label="Export Filtered Missions (CSV)",
                data=csv_bytes,
                file_name="nasa_filtered_missions.csv",
                mime="text/csv",
            )

    with tab_schema:
        st.subheader("3NF Relational Pipeline Architecture")
        ascii_schema = """
data/raw_nasa_missions.csv (800 flat records)
   |
   |  [etl_pipeline.py: anomaly filtering, median imputation, KPI derivation]
   v
data/nasa_telemetry.db (SQLite 3NF)
   |
   +-- rockets (PK: rocket_id)
   |      rocket_vehicle, manufacturer, dry_mass_tons, max_payload_leo_kg
   |
   +-- missions (PK: mission_id, FK: rocket_id -> rockets.rocket_id)
   |      launch_date, mission_type, orbit_altitude_km, mission_status
   |
   +-- telemetry_logs (PK: log_id, FK: mission_id -> missions.mission_id)
          payload_mass_kg, fuel_loaded_tons, fuel_consumed_tons,
          burn_duration_sec, fuel_efficiency_ratio, fuel_margin_pct
        """.strip()
        st.code(ascii_schema, language="text")

        st.subheader("SQLite Table Row Counts")
        counts_df = load_table_counts()
        st.dataframe(counts_df, use_container_width=True, hide_index=True)

        st.subheader("Relational Schema Definition (sql/schema.sql)")
        if SCHEMA_PATH.exists():
            st.code(SCHEMA_PATH.read_text(encoding="utf-8"), language="sql")


if __name__ == "__main__":
    main()
