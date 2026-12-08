"""Run the annual fleet reconstructions and compare both hypotheses across 2019–2025."""
import argparse

import pandas as pd

from figures import diagnostics, plt, save_figure
from project_paths import FIGURES, TABLES, year_tables
from reconcile_energy import compare
from validate import paired_hours, run, summarize

STUDY_YEARS = range(2019, 2026)


def annual_result(year):
    tables = year_tables(year)
    metrics = pd.read_csv(tables / "metrics.csv")
    metrics = metrics.query("split == 'all' and region == 'RTO'").set_index("model")
    cases = pd.read_csv(tables / "wind_uncertainty.csv")
    cases = cases.query("region == 'RTO'").set_index("scenario")
    bootstrap = pd.read_csv(tables / "paired_wind_rmse.csv").iloc[0]
    energy = pd.read_csv(tables / "monthly_energy_check.csv").query("model == 'ERA5 solar'")
    solar_columns = ["calendar_hours", "model_mwh_full_month", "pjm_mwh_full_month",
                     "model_mwh_eia_matched_full_month", "eia923_mwh_full_month"]
    if set(energy.month) != set(range(1, 13)) or len(energy) != 12 or energy[solar_columns].isna().any().any():
        raise ValueError(f"Incomplete solar energy comparison for {year}")
    solar = energy[solar_columns].sum()
    fleet = pd.read_csv(tables / "fleet_audit.csv")
    plants = fleet.groupby("resource").eia_id.nunique()
    capacity = pd.read_csv(tables / "hourly_fleet_diagnostics.csv.gz", usecols=["solar_active_mw"])
    row = {
        "year": year,
        "paired_hours": int(metrics.at["ERA5 wind", "hours"]),
        "solar_calendar_hours": int(solar.calendar_hours),
        "wind_plants": plants["wind"],
        "pv_plants": plants["solar"],
        "mean_wind_mw": cases.at["baseline", "mean_active_mw"],
        "mean_pv_mw": capacity.solar_active_mw.mean(),
        "era5_wind_rmse_mw": metrics.at["ERA5 wind", "rmse_mw"],
        "hrrr_wind_rmse_mw": metrics.at["HRRR-MET wind", "rmse_mw"],
        "era5_wind_bias_pct": metrics.at["ERA5 wind", "bias_pct"],
        "hrrr_wind_bias_pct": metrics.at["HRRR-MET wind", "bias_pct"],
        "wind_difference_mw": bootstrap.era5_minus_hrrr_rmse_mw,
        "wind_p025_mw": bootstrap.p025_mw,
        "wind_p975_mw": bootstrap.p975_mw,
        "pv_model_twh": solar.model_mwh_full_month / 1e6,
        "pv_pjm_twh": solar.pjm_mwh_full_month / 1e6,
        "pv_model_matched_twh": solar.model_mwh_eia_matched_full_month / 1e6,
        "pv_eia_twh": solar.eia923_mwh_full_month / 1e6,
        "pv_bias_pjm_pct": 100 * (solar.model_mwh_full_month / solar.pjm_mwh_full_month - 1),
        "pv_bias_eia_pct": 100 * (solar.model_mwh_eia_matched_full_month / solar.eia923_mwh_full_month - 1),
    }
    for case, value in cases.drop("baseline").rmse_difference_mw.items():
        row[f"{case}_difference_mw"] = value
    return row


def compare_years(years):
    annual = pd.DataFrame([annual_result(year) for year in years]).sort_values("year")
    annual.to_csv(TABLES / "annual_validation.csv", index=False, float_format="%.6f")
    fig, (wind, solar) = plt.subplots(2, 1, figsize=(7.3, 4.9), sharex=True, layout="constrained")
    wind.axhline(0, color="#73787b", lw=.8)
    wind.vlines(annual.year, annual.wind_p025_mw, annual.wind_p975_mw, color="#267080", lw=2)
    wind.scatter(annual.year, annual.wind_difference_mw, color="#164d5a", zorder=3)
    wind.set_title("(a) Annual wind error at 15% plant loss", loc="left", fontweight="bold")
    wind.set_ylabel("ERA5 − HRRR-MET\nRMSE (MW)")
    solar.plot(annual.year, annual.pv_bias_pjm_pct, "o-", color="#19768a", label="All modeled PV vs PJM")
    solar.plot(annual.year, annual.pv_bias_eia_pct, "s--", color="#ab501a", label="Matched PV vs EIA")
    solar.axhline(0, color="#73787b", lw=.8)
    solar.set_title("(b) Annual solar energy bias", loc="left", fontweight="bold")
    solar.set_ylabel("Modeled minus reported\n(% of reported energy)")
    solar.set_xlabel("Eastern calendar year")
    solar.set_xticks(annual.year)
    solar.legend(loc="best", ncol=2, fontsize=8)
    for ax in (wind, solar):
        ax.grid(axis="y", alpha=.2)
    FIGURES.mkdir(parents=True, exist_ok=True)
    save_figure(fig, "annual_validation")
    return annual


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summaries-only", action="store_true", help="Use the saved annual tables")
    args = parser.parse_args()
    if not args.summaries_only:
        for year in STUDY_YEARS:
            table = run(year)
            summarize(table, year)
            compare(year)
            diagnostics(table, year_tables(year), paired_hours(year))
    print(compare_years(STUDY_YEARS).to_string(index=False))
