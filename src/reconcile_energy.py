"""Check monthly energy for the modeled plant IDs against the final EIA-923 plant survey."""
import argparse
from calendar import month_name
from pathlib import Path
from zipfile import ZipFile
import numpy as np
import pandas as pd
import pvlib
import xarray as xr
from project_paths import INPUTS, RAW_DATA, year_tables
from validate import read_pjm_series


def extract(archive, year=2025):
    tables = year_tables(year)
    modeled = pd.read_csv(tables/"fleet_audit.csv")[["eia_id","resource"]].drop_duplicates()
    with ZipFile(archive) as z:
        book = next(n for n in z.namelist() if "Schedules_2_3_4_5" in n)
        d = pd.read_excel(z.open(book),sheet_name="Page 1 Generation and Fuel Data",skiprows=5)
    d.columns = [" ".join(c.split()) for c in d.columns]
    d = d.rename(columns={"Plant Id":"eia_id"})
    d["resource"] = d["Reported Fuel Type Code"].map({"WND":"wind","SUN":"solar"})
    d = d.merge(modeled,on=["eia_id","resource"])
    d = d[d["Reported Prime Mover"].isin(["WT","WS","PV"])].copy()
    months = [f"Netgen {month_name[i]}" for i in range(1,13)]
    mwh = d[months].apply(pd.to_numeric,errors="coerce")
    annual = pd.to_numeric(d["Net Generation (Megawatthours)"],errors="raise")
    assert np.allclose(mwh.sum(axis=1),annual,atol=1.1)
    data = pd.concat([d[["eia_id","resource","Respondent Frequency"]],mwh],axis=1)
    data.to_csv(INPUTS/f"eia923_pjm_{year}.csv",index=False)


def maximum_solar_elevation(hours, year):
    """Bound midpoint apparent elevation over every ERA5 cell in the study domain."""
    with xr.open_dataset(RAW_DATA/f"era5/winds/{year}/era5_winds_{year}01.nc") as grid:
        lat, lon = np.meshgrid(grid.latitude.values, grid.longitude.values, indexing="ij")
    maxima = []
    for hour in hours:
        mids = pd.DatetimeIndex([hour + pd.Timedelta(minutes=30)]).repeat(lat.size)
        position = pvlib.solarposition.get_solarposition(mids, lat.ravel(), lon.ravel())
        maxima.append(position.apparent_elevation.max(skipna=False))
    return pd.Series(maxima, index=hours, dtype=float)


def compare(year=2025):
    tables = year_tables(year)
    survey = pd.read_csv(INPUTS/f"eia923_pjm_{year}.csv")
    fleet = pd.read_csv(tables/"fleet_audit.csv")[["eia_id","resource","ac_mw"]]
    matches = survey[["eia_id","resource"]].drop_duplicates()
    print("Inventory without a matching survey record")
    print(fleet.merge(matches,on=["eia_id","resource"],how="left",indicator=True).query("_merge=='left_only'").groupby("resource").agg(plants=("eia_id","nunique"),mw=("ac_mw","sum")))
    results = pd.read_csv(tables/"hourly_validation.csv.gz",parse_dates=["utc"])
    results = results[results.region.eq("RTO")].copy()
    results["month"] = results.utc.dt.tz_convert("America/New_York").dt.month
    plants = pd.read_csv(tables/"modeled_plant_monthly.csv.gz")
    plants["resource"] = plants.model.str.split().str[-1]
    paired = plants.merge(matches, on=["eia_id","resource"]).groupby(["model","month"]).mwh.sum()
    reported = {tech: read_pjm_series(tech, year).RTO for tech in ("solar", "wind")}
    solar_hours = pd.DatetimeIndex(results.loc[results.model.eq("ERA5 solar"), "utc"])
    elevation = maximum_solar_elevation(reported["solar"].index.difference(solar_hours), year)
    rows = []
    for (model,month), g in results.groupby(["model","month"]):
        tech = model.split()[-1]
        r = survey[survey.resource.eq(tech)]
        observed = reported[tech]
        observed = observed[observed.index.tz_convert("America/New_York").month == month]
        missing = observed.index.difference(g.utc)
        assert len(g) + len(missing) == len(observed)
        dark = elevation.reindex(missing) if tech == "solar" else pd.Series(dtype=float)
        complete = not len(missing) or (tech == "solar" and dark.le(0).all())
        rows.append({"model":model,"month":month,"paired_hours":len(g),"calendar_hours":len(observed),
                     "verified_dark_hours":int(dark.le(0).sum()),"missing_max_solar_elevation_deg":dark.max(),
                     "pjm_mwh_full_month":observed.sum(),
                     "model_mwh_full_month":g.modeled_mw.sum() if complete else np.nan,
                     "model_mwh_eia_matched_full_month":paired.loc[(model,month)] if complete else np.nan,
                     "eia923_mwh_full_month":r[f"Netgen {month_name[month]}"].sum(min_count=1),
                     "model_mwh_eia_matched_plants":paired.loc[(model,month)],
                     "pjm_mwh_paired":g.observed_mw.sum(),"model_mwh_paired":g.modeled_mw.sum()})
    df = pd.DataFrame(rows)
    df.to_csv(tables/"monthly_energy_check.csv",index=False)
    complete_months = df.pivot(index="month", columns="model", values="model_mwh_full_month").dropna().index
    print(f"{year} energy over {len(complete_months)} complete months shared by wind and solar (TWh)")
    columns = ["model_mwh_full_month", "model_mwh_eia_matched_full_month", "eia923_mwh_full_month", "pjm_mwh_full_month"]
    print(df[df.month.isin(complete_months)].groupby("model")[columns].sum()/1e6)
    print("Full-calendar-year solar (TWh)")
    print(df[df.model.eq("ERA5 solar")][["pjm_mwh_full_month","model_mwh_full_month",
          "eia923_mwh_full_month","model_mwh_eia_matched_full_month"]].sum(min_count=12)/1e6)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--eia-zip",type=Path)
    p.add_argument("--year",type=int,default=2025)
    args=p.parse_args()
    if args.eia_zip:
        extract(args.eia_zip, args.year)
    compare(args.year)
