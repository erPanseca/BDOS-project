import io
import zipfile
import numpy as np
import pandas as pd
import requests
from pathlib import Path

API_URL = "https://transport.data.gouv.fr/api/datasets"
datasets = requests.get(API_URL, timeout=30).json()

stops_frames = []
downloaded_feeds = 0

for ds in datasets:
  if ds.get("type") != "public-transit":
    continue
  for res in ds.get("resources", []):
    if res.get("format") == "GTFS" and res.get("url"):
      try:
        resp = requests.get(res["url"], timeout=20)
        resp.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
          if "stops.txt" in zf.namelist():
            with zf.open("stops.txt") as f:
              df_s = pd.read_csv(f, low_memory=False)
              if {"stop_lat", "stop_lon"}.issubset(df_s.columns):
                stops_frames.append(df_s[["stop_lat", "stop_lon"]])
                downloaded_feeds += 1
      except Exception:
        continue

df_stops_raw = pd.concat(stops_frames, ignore_index=True).dropna()

# Filtra coordinate valide e perimetro Francia metropolitana
df_stops_raw = df_stops_raw[
    df_stops_raw["stop_lat"].between(41.0, 51.5)
    & df_stops_raw["stop_lon"].between(-5.5, 10.0)
].copy()

# Deduplicazione geometrica per prossimità (~10m -> 4 decimali in lat/lon)
coords_rounded = np.round(df_stops_raw[["stop_lat", "stop_lon"]].to_numpy(), 4)
_, unique_idx = np.unique(coords_rounded, axis=0, return_index=True)

df_stops = df_stops_raw.iloc[unique_idx].reset_index(drop=True)

print(f"Feed GTFS estratti: {downloaded_feeds}")
print(
    f"Fermate grezze: {len(df_stops_raw):,} | Fermate uniche:"
    f" {len(df_stops):,}"
)

Path("data/gtfs").mkdir(parents=True, exist_ok=True)
df_stops.to_parquet("data/gtfs/stops_unique.parquet", index=False)
print("Salvato in data/gtfs/stops_unique.parquet")