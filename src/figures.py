"""Make figures and sensitivity tables from the validation output."""
from pathlib import Path
import os
import tempfile

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir())/"me637-matplotlib"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.colors import LogNorm
from prepare_fleet import ipm_polygons
import numpy as np
import pandas as pd
from project_paths import FIGURES, INPUTS, TABLES, fleet_path
from validate import MODELS, HOURS, REGIONS, metrics, solar_geometry

COLORS = {"PJM":"#202930","ERA5 wind":"#19768a","HRRR-MET wind":"#ab501a","ERA5 solar":"#19768a"}
STYLES = {"PJM": "-", "ERA5 wind": "--", "ERA5 solar": "--", "HRRR-MET wind": "-."}
WIND_LOSSES = (.05, .15, .25)
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":9,"axes.spines.top":False,"axes.spines.right":False,
                     "axes.labelcolor":"#202930","xtick.color":"#35424b","ytick.color":"#35424b",
                     "legend.frameon":False,"savefig.facecolor":"white","pdf.fonttype":42})


def save_figure(fig, name):
    fig.savefig(FIGURES / f"{name}.png", dpi=320, bbox_inches="tight")
    fig.savefig(FIGURES / f"{name}.pdf", dpi=320, bbox_inches="tight", metadata={"CreationDate": None})
    plt.close(fig)


def figure_map():
    f = pd.read_csv(fleet_path(2025))
    z = ipm_polygons()
    regions = z.dissolve(by="region")
    fills = {"WEST": "#e6ebef", "MIDATL": "#e7e1d3", "SOUTH": "#dfebd8"}
    fig, axes = plt.subplots(1,2,figsize=(7.5,3.0),layout="constrained")
    assignments = [("IPM v6 polygon", "IPM region", "#257182", "o"),
                   ("ICARUS polygon", "Transmission zone", "#197e4d", "D"),
                   ("EIA T&D owner", "Transmission owner", "#b35b27", "^"),
                   ("unassigned", "Unassigned region", "#684780", "s")]
    for resource,ax in zip(["wind","solar"],axes):
        regions.plot(ax=ax, color=[fills[r] for r in regions.index], edgecolor="#64717a", linewidth=.65,
                     rasterized=True)
        z.boundary.plot(ax=ax, color="#64717a", linewidth=.25, rasterized=True)
        group = f[(f.resource==resource)&f.lat.between(34.25,43)&f.lon.between(-91,-71.25)].groupby("eia_id").agg(
            lat=("lat","first"),lon=("lon","first"),ac_mw=("ac_mw","sum"),method=("region_source","first"))
        for method, _, color, marker in assignments:
            rows=group[group.method==method]
            ax.scatter(rows.lon,rows.lat,s=3+0.15*rows.ac_mw,c=color,marker=marker,alpha=.80,linewidths=0)
        ax.set_title("(a) Wind plants" if resource=="wind" else "(b) Solar PV plants",loc="left",fontweight="bold")
        ax.set(xlim=(-91,-73),ylim=(34.5,43))
        ax.set_xticks([-90,-85,-80,-75], ["90° W","85° W","80° W","75° W"])
        ax.set_yticks([36,39,42], ["36° N","39° N","42° N"])
        ax.tick_params(labelsize=8, length=2)
        ax.set_aspect(1/np.cos(np.radians(39)))
        for spine in ax.spines.values():spine.set_visible(False)
    handles = [Line2D([], [], marker=m, ls="", color=c, markersize=5, label=l)
               for _, l, c, m in assignments]
    sizes = [Line2D([], [], marker="o", ls="", color="#58646c", markersize=np.sqrt(3+.15*mw),
                    markeredgewidth=0, label=f"{mw} MW") for mw in (10,100,300)]
    region_keys = [Patch(facecolor=c, edgecolor="#64717a", label=r) for r, c in fills.items()]
    fig.legend(handles=handles+sizes+region_keys, loc="outside lower center", ncol=3,
               fontsize=8, handletextpad=.3, columnspacing=.8)
    save_figure(fig, "plant_locations")


def figure_seasonal(m):
    fig, axes=plt.subplots(2,2,figsize=(7.5,5.3),layout="constrained")
    for i,(tech,mods) in enumerate([("Wind power",MODELS[:2]),("PV power",MODELS[2:])]):
        for j,split in enumerate(["month","hour_ept"]):
            ax=axes[i,j]
            d=m[(m.region=="RTO")&(m.split==split)&m.model.isin(mods)].copy()
            d["x"]=d.value.astype(int)
            for key in ["PJM",*mods]:
                batch=d[d.model==(mods[0] if key=="PJM" else key)].sort_values("x")
                y=batch.observed_mean_mw if key=="PJM" else batch.modeled_mean_mw
                ax.plot(batch.x,y/1000,label=key.replace(" wind","").replace(" solar",""),lw=1.8,
                        ls=STYLES[key],color=COLORS[key])
            panel = "abcd"[2*i+j]
            ax.set_title(f"({panel}) {tech} by "+("month" if j==0 else "hour"),loc="left",fontweight="bold",fontsize=10)
            ax.set_ylabel("Mean power (GW)");ax.set_ylim(bottom=-.15);ax.grid(axis="y",alpha=.2)
            if j==0:ax.set_xticks([1,3,5,7,9,11],["Jan","Mar","May","Jul","Sep","Nov"])
            else:ax.set_xticks([0,4,8,12,16,20,23]);ax.set_xlabel("Hour beginning (Eastern prevailing time)")
    handles, labels = axes[0,0].get_legend_handles_labels()
    fig.legend(handles, labels, ncol=3, loc="outside lower center")
    save_figure(fig, "seasonal_diurnal")



def example_week(data):
    import matplotlib.dates as md
    from zoneinfo import ZoneInfo
    tz=ZoneInfo("America/New_York")
    start=pd.Timestamp("2025-03-10",tz=tz)
    end=pd.Timestamp("2025-03-17",tz=tz)
    week=data[data.region.eq("RTO") & data.utc.between(start,end,inclusive="left")].copy()
    fig,axes=plt.subplots(2,1,figsize=(7.4,3.6),sharex=True,layout="constrained")
    for ax,mods in zip(axes,[MODELS[:2],MODELS[2:]]):
        for key in ["PJM",*mods]:
            frame=week[week.model.eq(mods[0] if key=="PJM" else key)].sort_values("utc")
            power=frame.observed_mw if key=="PJM" else frame.modeled_mw
            ax.plot(frame.utc,power/1000,label=key.split()[0],color=COLORS[key],linewidth=1.25,
                    linestyle=STYLES[key])
        ax.set_title("(a) Wind power" if len(mods)==2 else "(b) PV power",loc="left",fontweight="bold",fontsize=10)
        ax.set_ylabel("Power (GW)")
        ax.set_ylim(bottom=-.1);ax.grid(axis="y",alpha=.2)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncol=3)
    axes[1].xaxis.set_major_locator(md.DayLocator(tz=tz))
    axes[1].xaxis.set_major_formatter(md.DateFormatter("%b %d",tz=tz))
    axes[1].set_xlim(start,end)
    axes[1].set_xlabel("Date in 2025 (Eastern prevailing time)")
    save_figure(fig, "hourly_example")


def figure_wind_uncertainty():
    cases = pd.read_csv(TABLES / "wind_uncertainty.csv").set_index(["scenario", "region"])
    baseline = cases.loc["baseline"].loc[REGIONS]
    panels = [
        ("Plant loss", "loss_05", "loss_25", "5 %", "25 %"),
        ("Shear exponent", "shear_zero", "shear_double", "0", "2/7"),
        ("HRRR-MET speed shift", "hrrr_minus", "hrrr_plus", "−0.57 m/s", "+0.57 m/s"),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(7.5, 3.1), sharey=True, sharex=True, layout="constrained")
    y = np.arange(len(REGIONS))
    for ax, (title, first, second, label1, label2) in zip(axes, panels):
        left = cases.loc[first].loc[REGIONS].difference_pct_capacity
        right = cases.loc[second].loc[REGIONS].difference_pct_capacity
        ax.axvline(0, color="#67727a", lw=.8, ls="--", zorder=0)
        ax.hlines(y, np.minimum(left, right), np.maximum(left, right), color="#9da7ad", lw=1.4)
        ax.scatter(left, y, marker="<", color="#19768a", label=label1, s=38)
        ax.scatter(right, y, marker=">", color="#ab501a", label=label2, s=38)
        ax.scatter(baseline.difference_pct_capacity, y, marker="o", color="#202930", label="Baseline", s=23)
        ax.set_title(title, fontsize=10)
        ax.legend(loc="upper center", bbox_to_anchor=(.5, -.11), fontsize=8, ncol=1)
        ax.grid(axis="y", alpha=.15)
    axes[0].set_yticks(y, [f"{r}  {cap:,.0f} MW" for r, cap in baseline.mean_active_mw.items()])
    axes[0].invert_yaxis()
    fig.supxlabel("Wind power RMSE difference, ERA5 minus HRRR-MET (% of mean active wind capacity)", fontsize=9)
    save_figure(fig, "wind_loss_comparison")


def figure_hourly_scatter(data):
    daylight = HOURS[solar_geometry(39.5, -79)[0] < 80]
    fig, axes = plt.subplots(1, 3, figsize=(7.5, 3.25), layout="constrained")
    panels = []
    distribution = []
    for model in MODELS:
        sample = data[(data.region == "RTO") & (data.model == model)]
        if model == "ERA5 solar":
            sample = sample[sample.utc.isin(daylight)]
        # Equally weighted samples of equal length: W1 is the mean quantile separation in MW.
        observed = sample.observed_mw.to_numpy()
        modeled = sample.modeled_mw.to_numpy()
        distribution.append(dict(model=model, hours=len(sample),
                                 wasserstein_mw=np.abs(np.sort(modeled) - np.sort(observed)).mean(),
                                 above_identity_pct=100*np.mean(modeled > observed)))
        panels.append(sample[["observed_mw", "modeled_mw"]] / 1000)
    pd.DataFrame(distribution).to_csv(TABLES/"hourly_distribution.csv", index=False, float_format="%.6f")
    # Give every panel the same bin area and color scale so counts can be compared.
    limit = np.ceil(max(frame.max().max() for frame in panels))
    extent = (-.2, limit, -.2, limit)
    grids = []
    for ax, frame, title in zip(axes, panels, ["(a) ERA5 wind power", "(b) HRRR-MET wind power", "(c) ERA5 PV power, daylight"]):
        grid = ax.hexbin(frame.observed_mw, frame.modeled_mw, gridsize=44, extent=extent,
                         mincnt=1, cmap="viridis", linewidths=0, rasterized=True)
        grids.append(grid)
        ax.plot(extent[:2], extent[:2], color="#813b32", ls="--", lw=1)
        ax.set(xlim=extent[:2], ylim=extent[2:], aspect="equal")
        ax.set_title(title, loc="left", fontsize=9)
        ax.set_xlabel("PJM reported power (GW)")
    norm = LogNorm(1, max(grid.get_array().max() for grid in grids))
    for grid in grids:
        grid.set_norm(norm)
    axes[0].set_ylabel("Modeled power (GW)")
    fig.colorbar(grids[0], ax=axes, orientation="horizontal", shrink=.55, label="Hours per hexagon")
    save_figure(fig, "hourly_scatter")


def regional_energy_shares():
    # Monitoring Analytics, 2025 State of the Market, sec. 3, Table 3-62, 2025 Generation column.
    zones = pd.read_csv(INPUTS / "zonal_generation_2025.csv")
    annual = pd.read_csv(TABLES / "observed_area_audit.csv")
    totals = zones.groupby("region").generation_gwh.sum()
    resource = annual.pivot(index="area", columns="resource", values="annual_mwh").loc[totals.index] / 1000
    result = totals.to_frame().join(resource.add_suffix("_gwh"))
    for fuel in ("wind", "solar"):
        result[fuel + "_pct"] = 100 * resource[fuel] / totals
    result.to_csv(TABLES / "regional_energy_shares.csv", float_format="%.5f")


def diagnostics(d, tables=TABLES, hours=HOURS):
    d=d[d.region=="RTO"].copy()
    solar=d[d.model==MODELS[2]].set_index("utc")
    extra=pd.read_csv(tables/"hourly_fleet_diagnostics.csv.gz",parse_dates=["utc"]).set_index("utc")
    sensitivity=[]
    for label,field in [("exclude net-metered generators","solar_net_metered_mw"),("USGS-located generators only","solar_eia_location_mw")]:
        alt=solar.copy()
        alt.modeled_mw-=extra[field]
        sensitivity.append({"model":"ERA5 solar","scenario":label,**metrics(alt)})
    paired=[]
    for model in MODELS[:2]:
        g=d[d.model==model].sort_values("utc").copy()
        paired.append((g.modeled_mw-g.observed_mw).to_numpy()**2)
        baseline=g.modeled_mw.copy()
        for loss in WIND_LOSSES:
            g.modeled_mw=baseline*(1-loss)/.85
            sensitivity.append({"model":model,"scenario":f"{loss:.0%} wind loss",**metrics(g)})
    pd.DataFrame(sensitivity).to_csv(tables/"sensitivity.csv",index=False)
    # Paired circular moving-block bootstrap preserves synoptic-scale serial dependence.
    n=len(paired[0]); block=168; rng=np.random.default_rng(637)
    def segments(errors):
        v=np.concatenate([errors,errors[:block]])
        cum=np.r_[0,np.cumsum(v)]
        return cum[block:]-cum[:-block]
    sums=np.stack([segments(x)[:n] for x in paired])
    nblock,tail=divmod(n,block)
    starts=rng.integers(0,n,size=(2000,nblock))
    sq=sums[:,starts].sum(axis=2)
    if tail:
        starts=rng.integers(0,n,size=2000)
        for i,e in enumerate(paired):
            p=np.r_[0,np.cumsum(np.r_[e,e[:tail]])]
            sq[i]+=p[starts+tail]-p[starts]
    era_rmse, hrrr_rmse = np.sqrt(sq / n)
    delta = era_rmse - hrrr_rmse
    # Each resample has its own ERA5 reference error for the relative reduction.
    reduction = 100 * delta / era_rmse
    baseline = np.sqrt(np.mean(paired[0]))
    delta_point = baseline - np.sqrt(np.mean(paired[1]))
    summary = {
        "era5_minus_hrrr_rmse_mw": delta_point,
        "p025_mw": np.quantile(delta, .025),
        "p975_mw": np.quantile(delta, .975),
        "replicates": len(delta),
        "block_hours": block,
        "reduction_pct_era5": 100 * delta_point / baseline,
        "p025_pct_era5": np.quantile(reduction, .025),
        "p975_pct_era5": np.quantile(reduction, .975),
    }
    pd.DataFrame([summary]).to_csv(tables / "paired_wind_rmse.csv", index=False)
    rows=[]
    for model,g in d.groupby("model"):
        g=g.sort_values("utc")
        if model.endswith("solar"):
            zen,_,_=solar_geometry(39.5,-79,hours)
            g=g[g.utc.isin(hours[zen<80])]
        q=g.observed_mw.quantile(.1)
        low=g[g.observed_mw<=q]
        rows.append(dict(model=model,observed_p10_mw=q,**metrics(low)))
    pd.DataFrame(rows).to_csv(tables/"low_output.csv",index=False)


if __name__=="__main__":
    FIGURES.mkdir(parents=True, exist_ok=True)
    df=pd.read_csv(TABLES/"hourly_validation.csv.gz",parse_dates=["utc"])
    diagnostics(df)
    example_week(df)
    figure_wind_uncertainty()
    figure_hourly_scatter(df)
    regional_energy_shares()
    figure_map()
    figure_seasonal(pd.read_csv(TABLES/"metrics.csv"))
