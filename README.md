# Validating hourly wind and solar photovoltaic power in PJM, 2019–2025

How closely do weather-based estimates match the wind and solar photovoltaic (PV) power that PJM reports each hour? This EN.530.637 Energy Meteorology project compares hourly wind power calculated from ERA5 and HRRR-MET with the same PJM observations. It compares ERA5-based PV energy with two reporting sources, PJM and the US Energy Information Administration (EIA). Each year uses its own operating fleet. The study covers the PJM system (RTO) and its western, Mid-Atlantic and southern regions.

[Dataset downloads](#dataset-downloads) · [Weather-to-power code](src/validate.py) · [Run the analysis](#run-the-analysis) · [Seven-year results](results/tables/annual_validation.csv) · [Annual comparison figure](results/figures/annual_validation.png) · [Example week](results/figures/hourly_example.png)

## Project layout

| Folder | Contents |
| --- | --- |
| [src/](src/) | Python scripts for fleet preparation, weather extraction, hourly validation, energy reconciliation and plotting. |
| [data/raw/](data/raw/) | Original ERA5 NetCDFs, PJM Data Miner exports, USGS inventories and shapefiles, EIA archives and the SAM turbine library. |
| [data/inputs/](data/inputs/) | The prepared fleet, PJM-specific EIA and HRRR-MET subsets, zone geometry and turbine curves used by the scripts. |
| [results/tables/](results/tables/) | Hourly series, monthly energy totals, metrics and audit tables. |
| [results/figures/](results/figures/) | Annual wind and solar comparisons and detailed regional, seasonal, hourly and uncertainty figures for 2025. |

## Dataset downloads

The full hourly run reads three raw data sources. If a raw file is missing from your checkout, download the matching version and place it at the path below. The prepared inputs for the other sources are listed separately.

| Dataset | What to download and where to put it |
| --- | --- |
| PJM Data Miner 2 | Export hourly wind and solar generation for each Eastern calendar year, 2019–2025. Keep both timestamps, MW and every available area. Place the CSVs at `data/raw/pjm/{wind,solar}_gen_YYYY.csv`. The original 2025 files `wind_gen.csv` and `solar_gen.csv` are also supported. RTO, WEST, MIDATL and SOUTH must cover every hour. OTHER is unavailable in some early periods and is excluded from validation. The two early solar exports contained only December. The combined 2019 and 2020 files also include January–November retrieved from PJM’s hourly solar API. Original December exports are retained under `december_exports/`. [Wind generation](https://dataminer2.pjm.com/feed/wind_gen) · [Solar generation](https://dataminer2.pjm.com/feed/solar_gen) |
| Copernicus ERA5 | Choose **ERA5 hourly data on single levels**, product type *reanalysis*, all UTC hours, January–December of each study year, 0.25° grid, NetCDF. Set the area to north **43**, west **−91**, south **34.25**, east **−71.25**. Download one calendar month per variable group using the names below (36 files per year, 252 total). [Climate Data Store download form](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels?tab=download) |
| USGS wind and solar inventories | Save the USWTDB **v9.0 (June 26, 2026)** shapefile ZIP as `data/raw/usgs/uswtdb_V9_0_20260626.zip`. Both wind scripts read turbine attributes directly from this archive. For solar, extract the USPVDB **v4.0 (April 14, 2026)** facility CSV into `data/raw/usgs/uspvdbCSV/`. [Wind turbine database downloads](https://energy.usgs.gov/uswtdb/data/) · [Solar PV v4.0 release](https://www.usgs.gov/data/united-states-large-scale-solar-photovoltaic-database-ver-40-april-2026) |

For ERA5, replace `YYYYMM` with the six-digit month (for example, `202501`). Keep the NetCDF coordinates `valid_time`, `latitude` and `longitude`.

| ERA5 fields | Expected file under `data/raw/era5/` |
| --- | --- |
| 100 m eastward and northward wind components (`u100`, `v100`) | `winds/YYYY/era5_winds_YYYYMM.nc` |
| 2 m air temperature (`t2m`) | `temps/YYYY/era5_temps_YYYYMM.nc` |
| Surface solar radiation downwards (`ssrd`) and total sky direct solar radiation at surface (`fdir`) | `solar/YYYY/era5_solar_YYYYMM.nc` |

The remaining inputs in [data/inputs/](data/inputs/) are the annual HRRR-MET wind series at the modeled plants, PJM subsets of EIA-860 and EIA-923, zone polygons, and SAM turbine curves. The [source and refresh notes](#source-files-and-optional-refresh) link to the original datasets and give the commands for rebuilding the EIA and HRRR-MET subsets.

### Coverage

PJM reports all 61,368 hours per technology and study area, including 8,760 in 2025. Each wind power estimate uses wind speeds at both ends of the hour. For 2019–2024 the calculations append the first six UTC snapshots of the next year. The HRRR-MET and ERA5 files used here end at 23:00 UTC on 31 December 2025, or 18:00 Eastern. The last complete interval runs from 17:00 to 18:00 Eastern. Completing the remaining six hours would require snapshots at 00:00–05:00 UTC on 1 January 2026.

The hourly comparisons use the same 61,362 hours for both technologies, including 8,754 in 2025. December 2025 contributes 738 of its 744 hours. Because EIA reports monthly totals, the 2025 wind energy comparison with EIA covers January–November. Annual PV energy includes all 61,368 hours. All modeled sites were dark during the last six hours of 2025, so the model assigns zero PV power and retains PJM’s signed observations.

## Run the analysis

Download the [EPA IPM v6 regional boundaries (ZIP, 69 MiB)](https://www.epa.gov/sites/default/files/2019-08/ipm_v6_regions.zip) once before rebuilding the fleet or generating the plant map. Run this command from the repository root. Both scripts read the ZIP directly.

```sh
curl --fail --location --output data/inputs/ipm_v6_regions.zip https://www.epa.gov/sites/default/files/2019-08/ipm_v6_regions.zip
```

From the project root, create a Python 3.12 environment. These commands use Conda to create the environment and pip to install the package versions used for the analysis.

```sh
conda create -n pjm-validation python=3.12 pip
conda activate pjm-validation
python -m pip install -r requirements.txt
```

With the monthly ERA5 files, PJM CSVs, USWTDB and prepared annual inputs in place, these commands reproduce the seven-year analysis and the detailed 2025 figures offline.

```sh
python src/multiyear.py
python src/figures.py
python src/multiyear.py --summaries-only
```

The first command calculates hourly power, monthly energy comparisons with EIA, wind and PV sensitivities and paired uncertainty intervals for each annual fleet. The second regenerates the detailed figures and 2025 diagnostics from the stored hourly values. The last refreshes the annual table and figure from the saved tables and prepared `data/inputs/eia923_pjm_YYYY.csv` subsets. You can run that last command alone without the raw weather files.

The 2019–2024 per-year outputs are under `results/tables/YYYY/`. The 2025 outputs are directly under `results/tables/`. For an individual year, `python src/validate.py --year 2021` followed by `python src/reconcile_energy.py --year 2021` runs the hourly and monthly comparisons.

## Reading the outputs

At 15% plant losses, hourly wind power RMSE was lower with HRRR-MET in all seven years by **59–275 MW (7.6–29.8% of ERA5 RMSE)**. Both estimates use the same PJM observations. Paired 95% block bootstrap intervals excluded zero in five years and included zero in 2019 and 2021. At 5% losses, ERA5 had lower RMSE in all seven years.

At 10% DC losses, modeled PV energy exceeded PJM’s seven-year total by **54.0%** and EIA net generation at matched plants by **16.7%**. At 14% DC losses these overestimates fell to **47.3%** and **11.6%**, respectively. Both settings gave a smaller overestimate against matched EIA generation in every year. [Annual table](results/tables/annual_validation.csv) · [Annual figure](results/figures/annual_validation.png)

To inspect the 2025 system-wide result, open [metrics.csv](results/tables/metrics.csv) and filter to `region=RTO` and `split=all`. Under the baseline 15% wind-loss assumption, hourly wind power RMSE is **923 MW for ERA5** and **730 MW for HRRR-MET**, a 20.8% reduction (95% interval of 13.9–27.0%). ERA5-based PV energy has a **+39.8% energy bias**. The final six Eastern hours of December 31 lack weather coverage, leaving 8,754 matched hours. Select `split=season` or `split=hour_ept` to see when errors are largest. The [seasonal and diurnal figure](results/figures/seasonal_diurnal.png) shows the corresponding generation profiles.

| File in `results/tables/` | Contents |
| --- | --- |
| `hourly_validation.csv.gz` | UTC hour beginning, observed MW, modeled MW, model and region. Each simulation has one paired row per hour and area, including 8,754 hours in 2025. The two wind simulations share observations. |
| `wind_uncertainty.csv` | Paired wind power RMSE, mean bias, mean active capacity, and ERA5 minus HRRR-MET RMSE in MW and percent of capacity. Change one assumption at a time. Loss is 5, 15 or 25%, shear exponent is 0, 1/7 or 2/7, and the fleet-wide HRRR-MET speed shift is −0.57, 0 or +0.57 m/s before extrapolation. |
| `hourly_distribution.csv` | Earth mover’s distance (first Wasserstein distance) in MW and percent of hours with model above PJM. Uses all paired wind hours and the solar daylight subset. |
| `regional_energy_shares.csv` | Full-year reported wind and solar energy by region as a fraction of zonal generation. The zone-to-region mapping and GWh denominators are in [zonal_generation_2025.csv](data/inputs/zonal_generation_2025.csv), transcribed from the 2025 generation column of [Monitoring Analytics, Table 3-62](https://www.monitoringanalytics.com/reports/PJM_State_of_the_Market/2025/2025-som-pjm-sec3.pdf#page=74). SOUTH uses Dominion, the separately listed southern zone. |
| `metrics.csv` | Matched hours, means, bias, MAE, RMSE, energy bias as a percentage of observed energy and Pearson correlation. Filter `split=all` for full-period metrics. Other splits identify month, meteorological season, local hour and a daylight subset. |
| `observed_area_audit.csv` | Observed hour counts, MWh, extremes and negative-hour counts by area. Each study area has 8,760 hours in an ordinary year and 8,784 in a leap year. |
| `fleet_audit.csv` and `hourly_fleet_diagnostics.csv.gz` | Generator-level modeled hours and share with directly matched turbine curves, PV energy at 14% DC losses (`pv_loss_14_mwh`), hourly active capacity and modeled output for fleet sensitivities. |
| `modeled_plant_monthly.csv.gz` and `monthly_energy_check.csv` | Simulated plant-month MWh and comparisons with PJM and EIA-923. Columns ending in `paired` use the available paired hours. Full-month columns cover all twelve months for PV and for wind in 2019–2024. For wind in 2025, monthly comparisons with EIA cover January–November. December records the number of additional verified dark hours and the largest solar elevation for those hours. Missing calendar wind estimates are blank. |
| `sensitivity.csv`, `low_output.csv`, `paired_wind_rmse.csv` | Wind loss and PV fleet scenarios, lowest observed output deciles and paired 168-hour-block bootstrap for the difference in system wind power RMSE in MW and as a percentage of ERA5 RMSE. |

Hourly bias is simulated power minus observed power. Each MW value represents a one-hour interval, so its numerical contribution to energy is in MWh. An undefined correlation or a relative bias with a nonpositive reference total is left blank. Daylight uses midpoint solar elevation above 10° at 39.5° N, 79° W. For the low-output check, each technology uses its own observed tenth percentile, restricting PV to daylight first. For each year the bootstrap draws 2,000 samples of paired squared errors with a fixed seed and circular blocks. Each sample uses its own ERA5 RMSE to calculate the percentage reduction, `100 × (ERA5 RMSE − HRRR-MET RMSE) / ERA5 RMSE`. Positive values favor HRRR-MET. The regional sensitivity plot divides the difference in MW by each region’s mean active wind capacity to compare regions of different sizes.

## Source files and optional refresh

To rebuild a prepared EIA subset from the spreadsheets, run `python -m pip install openpyxl`. For HRRR-MET extraction, run `python -m pip install scipy "fsspec[http]" h5py requests`.

- **PJM and ERA5.** Keep the annual exports in `data/raw/pjm/` and monthly NetCDFs in `data/raw/era5/`. The three study regions sum to the RTO total within rounding. Adding RFC or OTHER would double count generation. Historical ERA5 files are kept locally because of their size. [PJM Data Miner](https://dataminer2.pjm.com/feed/wind_gen/definition) · [ERA5 single levels](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels)
- **Fleet.** Obtain each year’s final EIA-860 archive. For example, run `python src/prepare_fleet.py --year 2020 --eia-zip data/raw/eia/eia8602020.zip`. This rebuilds the PJM subset and the year-specific generator table from EIA, USWTDB, USPVDB and the region boundaries. Turbines and PV facilities with installation dates later than the study year are excluded from equipment matches. Year-end out-of-service and standby units are excluded. All seven tables follow the same naming convention, from `fleet_2019.csv` through `fleet_2025.csv`. [EIA-860 annual archives](https://www.eia.gov/electricity/data/eia860/)
- **Geography.** Place the original [EPA IPM v6 Regions shapefile archive](https://www.epa.gov/power-sector-modeling/documentation-epas-power-sector-modeling-platform-v6-may-2019-reference-case) at `data/inputs/ipm_v6_regions.zip`. Both scripts read it directly. MIDATL combines `PJM_EMAC`, `PJM_SMAC`, `PJM_WMAC` and `PJM_PENE`. WEST combines `PJM_West`, `PJM_AP`, `PJM_ATSI` and `PJM_COMD`. SOUTH uses `PJM_Dom`. The plant table retains the IPM subregion where uniquely identifiable, the broad region, and the method used. For plants without a unique broad IPM match, a unique transmission-zone polygon or a documented EIA transmission owner supplies a fallback. The earlier zone-only assignment is in `zone_region`. In 2025, thirty-four modeled solar plants (250.3 MW) still lack a region and contribute only to the system total. PJM observations retain their published regions. [Transmission-zone polygons](https://github.com/zhentong-shao/PJM-21-bus-system)
- **HRRR-MET.** After preparing the annual fleets, run `python src/fetch_hrrr.py --year 2019 2020 2021 2022 2023 2024 2025`. The extractor reads coordinate metadata and the required 100 m wind-speed HDF5 byte ranges from the native f02 archive. Each `hrrr_YYYY.npz` contains UTC valid times, EIA plant IDs, selected grid IDs, coordinates, distances and scaled wind speeds. Divide raw speeds by the stored scale to obtain m/s. Through 2024 each subset includes the first six UTC snapshots of the next year for that year’s plant locations. [Official OEDI archive](https://data.openei.org/submissions/8636)
- **Wind and PV conversion.** `data/inputs/wind_curves.csv` contains speed and normalized power for 19 selected SAM curves paired to USWTDB model strings. Curves are linearly interpolated. The fixed wind-loss fraction stands in for combined turbine and plant losses. The wind baseline uses plant centroids, a static turbine mix and a common vertical-shear exponent. The PV model gives priority to the EIA generator's tracking flags and geometry. USPVDB plant attributes fill gaps, followed by fixed tilt 25°, azimuth 180° and DC/AC ratio 1.25 as applicable. Single-axis trackers use backtracking, a ±60° rotation limit and a ground coverage ratio of 0.35. For each generator, the model applies either 10% DC losses (baseline) or 14% (sensitivity) before the fixed 96% inverter efficiency and AC nameplate limit. The sensitivity uses the [PVWatts v5 default system loss, Table 6](https://docs.nlr.gov/docs/fy14osti/62641.pdf#page=13). [SAM library](https://github.com/NatLabRockies/SAM/blob/develop/deploy/libraries/Wind%20Turbines.csv) · [pvlib](https://pvlib-python.readthedocs.io/en/stable/)
- **Energy check.** Obtain the final EIA-923 archive for the target year. After hourly validation run, for example, `python src/reconcile_energy.py --year 2020 --eia-zip data/raw/eia/f923_2020.zip`. This selects monthly net generation for the modeled plant IDs, fuels SUN/WND and prime movers PV/WT/WS. Prepared subsets are stored as `eia923_pjm_YYYY.csv`. [EIA-923 annual archives](https://www.eia.gov/electricity/data/eia923/)

SHA-256 fingerprints for the 2025 reference archives and shared inputs are listed below, with paths relative to the project root.

```
2b27929d26cc1da9ad6a530da1cac6718cd8496098ee560c4d47cfffd96d08ba  data/raw/eia/eia8602025.zip
1bff7092a86f6678c069c986829da5a23104048fc1aafb65b0776e3c904284de  data/raw/eia/f923_2025.zip
dcfbf9149a82dce3eaa1de07002ede19c73e4eea31456109eceacaf27fc0b2c1  data/raw/sam/Wind Turbines.csv
6f5935061eeeb5a66eb3dafa22bff2358b285eea2cccd7bd94efc771b51a4e26  data/inputs/pjm_zone.geojson
bf44cfbe3c71a0a756f3dd3f6182e02d4e77cc7271373b4fa13fb51ab5c41833  data/inputs/ipm_v6_regions.zip
```
