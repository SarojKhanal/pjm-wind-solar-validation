"""Subset the uncompressed public HRRR-MET HDF5 object using read-only S3 range requests."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import local
import time

import fsspec
import h5py
import numpy as np
import pandas as pd
import requests
from scipy.spatial import cKDTree

from project_paths import INPUTS, fleet_path

URL = "https://nrel-pds-wtk.s3.us-west-2.amazonaws.com/hrrr_met_toolkit/v1.0.0/hrrr_nat_f02_conus_{year}.h5"
SESSION = local()


def xyz(latlon):
    lat, lon = np.radians(latlon).T
    return np.column_stack((np.cos(lat)*np.cos(lon), np.cos(lat)*np.sin(lon), np.sin(lat)))


def read_range(url, start, size):
    if not hasattr(SESSION, "http"):
        SESSION.http = requests.Session()
    for attempt in range(4):
        try:
            end = start+size-1
            r = SESSION.http.get(url, headers={"Range": f"bytes={start}-{end}"}, timeout=(10,60))
            r.raise_for_status()
            if r.status_code != 206 or not r.headers.get("Content-Range","").startswith(f"bytes {start}-{end}/") or len(r.content)!=size:
                raise ValueError("S3 returned an unexpected byte range")
            return r.content
        except (requests.RequestException, ValueError):
            if attempt==3:
                raise
            time.sleep(2**attempt)


def select_chunk(url, job, shape, dtype):
    row, offset, size, columns, targets = job
    raw = np.frombuffer(read_range(url, offset, size), dtype=dtype).reshape(-1, shape[1])
    return row, targets, raw[:, columns].copy()


def grid_coordinates(field, url):
    """Read the toolkit's coordinate chunks concurrently; the last may be padded."""
    rows, columns = field.chunks
    assert columns == 2 and not field.id.get_create_plist().get_nfilters()
    coordinates = np.empty(field.shape, dtype=field.dtype)
    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = {}
        for start in range(0, len(coordinates), rows):
            count = min(rows, len(coordinates)-start)
            info = field.id.get_chunk_info_by_coord((start, 0))
            size = count * columns * coordinates.dtype.itemsize
            assert size <= info.size
            futures[executor.submit(read_range, url, info.byte_offset, size)] = (start, count)
        for future in as_completed(futures):
            start, count = futures[future]
            coordinates[start:start+count] = np.frombuffer(future.result(), coordinates.dtype).reshape(count, columns)
    return coordinates


def extract(plants, year, limit=None):
    url = URL.format(year=year)
    with fsspec.open(url, block_size=262144, cache_type="blockcache") as file, h5py.File(file) as h:
        points = grid_coordinates(h["coordinates"], url)
        distances, sites = cKDTree(xyz(points)).query(xyz(plants[["lat","lon"]].to_numpy()))
        time_utc = h["time_index"][:limit].astype(str)
        field = h["windspeed_100m"]
        chunks, dtype = field.chunks, field.dtype
        assert not field.id.get_create_plist().get_nfilters() and dtype == np.dtype("<u2")
        fill, scale = field.attrs["fill_value"], field.attrs["scale_factor"]
        data = np.full((len(time_utc),len(sites)),fill,dtype=dtype)
        jobs = []
        for column in np.unique(sites // chunks[1] * chunks[1]):
            idx = np.where((sites >= column) & (sites < column+chunks[1]))[0]
            for row in range(0, len(time_utc),chunks[0]):
                chunk = field.id.get_chunk_info_by_coord((row,int(column)))
                assert chunk.size == np.prod(chunks)*dtype.itemsize
                count = min(chunks[0], len(time_utc)-row)
                size = count * chunks[1] * dtype.itemsize
                jobs.append((row,chunk.byte_offset,size,sites[idx]-column,idx))
    print(f"{year}: reading {len(jobs)} chunks ({sum(j[2] for j in jobs)/1e9:.2f} GB) for {len(plants)} plants",flush=True)
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(select_chunk,url,j,chunks,dtype) for j in jobs]
        for i, future in enumerate(as_completed(futures),1):
            row, targets, values = future.result()
            count = min(len(data)-row, len(values))
            data[row:row+count,targets] = values[:count]
            if i%100==0:
                print(f"{i}/{len(jobs)} chunks",flush=True)
    assert not np.any(data==fill)
    return dict(time_utc=time_utc, speed_100m=data, scale=scale, grid_id=sites,
                site_latlon=points[sites], distance_km=6371*2*np.arcsin(distances/2))


def main(year):
    fleet = pd.read_csv(fleet_path(year))
    plants = fleet.loc[fleet.resource.eq("wind"), ["eia_id","lat","lon"]].drop_duplicates().sort_values("eia_id")
    assert plants.eia_id.is_unique
    result = extract(plants, year)
    # Six UTC snapshots on the following January 1 close the Eastern calendar year.
    if year < 2025:
        tail = extract(plants, year+1, limit=6)
        for key in ("grid_id", "scale", "site_latlon"):
            assert np.array_equal(result[key], tail[key])
        for key in ("time_utc", "speed_100m"):
            result[key] = np.concatenate([result[key], tail[key]])
    with TemporaryDirectory(dir=INPUTS) as tmp:
        out = Path(tmp)/f"hrrr_{year}.npz"
        np.savez_compressed(out, plant_id=plants.eia_id.to_numpy(), **result)
        out.replace(INPUTS/out.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, nargs="+", default=[2025])
    for year in parser.parse_args().year:
        main(year)
