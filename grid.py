import h3
import pandas as pd
import geopandas as gpd
from shapely.geometry import Polygon
import json
import os
import hashlib
from functools import lru_cache

RESOLUTION = 7
CACHE_FILE = "india_grid_cache.json"

INDIA_BBOX = {
    "lat_min": 6.75,
    "lat_max": 35.5,
    "lon_min": 68.1,
    "lon_max": 97.4
}

def city_bbox_to_h3_grid(lat_min, lon_min, lat_max, lon_max, res=RESOLUTION):
    bbox_geojson = {
        "type": "Polygon",
        "coordinates": [[
            [lon_min, lat_min], [lon_max, lat_min],
            [lon_max, lat_max], [lon_min, lat_max],
            [lon_min, lat_min]
        ]]
    }
    return list(h3.polygon_to_cells(h3.geo_to_h3shape(bbox_geojson), res))

def h3_cells_to_geodataframe(cells):
    rows = []
    for cell in cells:
        boundary = h3.cell_to_boundary(cell)
        coords = [(lng, lat) for lat, lng in boundary]
        rows.append({
            "h3_index": cell,
            "h3_res": h3.get_resolution(cell),
            "lat_center": h3.cell_to_latlng(cell)[0],
            "lng_center": h3.cell_to_latlng(cell)[1],
            "geometry": Polygon(coords)
        })
    return gpd.GeoDataFrame(rows, crs="EPSG:4326")

def clean_stores(stores):
    if not stores:
        return pd.DataFrame()
    df_stores = pd.DataFrame(stores)
    
    def clean_coord(val):
        try: return float(val)
        except: return None

    df_stores['lat'] = df_stores['Latitude'].combine_first(df_stores.get('lat', pd.Series(dtype=float))).apply(clean_coord)
    df_stores['lng'] = df_stores['Longitude'].combine_first(df_stores.get('lng', pd.Series(dtype=float))).apply(clean_coord)
    return df_stores.dropna(subset=['lat', 'lng'])

def get_category_details(category, h3_index, res, stores=None):
    if category == "company":
        if not stores: return []
        df_stores = clean_stores(stores)
        if df_stores.empty: return []
        
        df_stores['h3_index'] = df_stores.apply(lambda r: h3.latlng_to_cell(r['lat'], r['lng'], res), axis=1)
        filtered = df_stores[df_stores['h3_index'] == h3_index].copy()
        
        names = filtered['basicInfo.companyName'].fillna(filtered.get('name', 'Enterprise')).unique().tolist()
        return names[:20]

    # Simulated details for other categories
    sim_data = {
        "airport": ["Terminals: T1, T2, T3", "Cargo facilities: Available", "Runways: 3 main"],
        "population": ["Density: 12,000/sqkm", "Growth: 2.1% YoY", "Demographics: Youth 65%"],
        "economy": ["GDP Growth: 8.2%", "Core Sectors: IT, FMCG", "Avg Income: $4,200"],
        "wildlife": ["Park: Sanjay Gandhi National Park", "Species: Leopards, Deer", "Index: High"]
    }
    return sim_data.get(category, ["Information not available"])

def india_h3_grid(res=RESOLUTION, stores=None):
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, 'r') as f:
            return json.load(f)

    if not stores:
        return {"type": "FeatureCollection", "features": []}

    df_stores = clean_stores(stores)
    if df_stores.empty:
        return {"type": "FeatureCollection", "features": []}

    df_stores['h3_index'] = df_stores.apply(lambda r: h3.latlng_to_cell(r['lat'], r['lng'], res), axis=1)
    
    hex_stats = df_stores.groupby('h3_index').apply(lambda x: pd.Series({
        'count': len(x),
        'stored_records': x.to_dict(orient='records')
    })).reset_index()

    margin = 0.5
    lat_min, lat_max = df_stores['lat'].min() - margin, df_stores['lat'].max() + margin
    lon_min, lon_max = df_stores['lng'].min() - margin, df_stores['lng'].max() + margin

    cells = city_bbox_to_h3_grid(lat_min, lon_min, lat_max, lon_max, res)
    gdf_grid = h3_cells_to_geodataframe(cells)

    gdf_final = gdf_grid.merge(hex_stats, on='h3_index', how='inner')
    gdf_final['count'] = gdf_final['count'].fillna(0).astype(int)
    gdf_final['stores'] = gdf_final['stored_records'].apply(lambda x: x if isinstance(x, list) else [])

    grid_geojson = json.loads(gdf_final.to_json())
    
    with open(CACHE_FILE, 'w') as f:
        json.dump(grid_geojson, f)

    return grid_geojson

def get_grid_by_point(lat, lng, res=RESOLUTION, stores=None, k=1):
    center_cell = h3.latlng_to_cell(lat, lng, res)
    cells = list(h3.grid_disk(center_cell, 1))[:5]
    gdf_grid = h3_cells_to_geodataframe(cells)

    if not stores:
        gdf_grid['count'] = 0
        gdf_grid['stores'] = [[] for _ in range(len(gdf_grid))]
        return json.loads(gdf_grid.to_json())

    df_stores = clean_stores(stores)
    if df_stores.empty:
        gdf_grid['count'] = 0
        gdf_grid['stores'] = [[] for _ in range(len(gdf_grid))]
        return json.loads(gdf_grid.to_json())

    df_stores['h3_index'] = [h3.latlng_to_cell(s_lat, s_lng, res) for s_lat, s_lng in zip(df_stores['lat'], df_stores['lng'])]
    df_stores = df_stores[df_stores['h3_index'].isin(cells)].copy()

    if df_stores.empty:
        gdf_grid['count'] = 0
        gdf_grid['stores'] = [[] for _ in range(len(gdf_grid))]
        return json.loads(gdf_grid.to_json())

    hex_stats = df_stores.groupby('h3_index').apply(lambda x: pd.Series({
        'count': len(x),
        'stored_records': x.to_dict(orient='records')
    })).reset_index()

    gdf_final = gdf_grid.merge(hex_stats, on='h3_index', how='left')
    gdf_final['count'] = gdf_final['count'].fillna(0).astype(int)
    gdf_final['stores'] = gdf_final['stored_records'].apply(lambda x: x if isinstance(x, list) else [])

    return json.loads(gdf_final.to_json())

def get_deterministic_metrics(h3_index):
    # Ensure h3_index is a string for hashing; handle None gracefully
    idx_str = str(h3_index) if h3_index is not None else ""
    seed = int(hashlib.sha256(idx_str.encode()).hexdigest(), 16)
    population = (seed % 100) * 1000 + 1000
    economy = ((seed // 100) % 100) / 100.0 * 0.9 + 0.1
    airport = 1 if (seed % 100) > 97 else 0
    wildlife = (seed // 1000) % 101
    
    return {
        "airport": airport,
        "population": f"{population:,}",
        "economy": round(economy, 2),
        "wildlife": wildlife
    }

@lru_cache(maxsize=128)
def get_grid_by_bounds(sw_lat, sw_lng, ne_lat, ne_lng, res=RESOLUTION, pre_aggregated_counts_json=None):
    sw_lat = max(sw_lat, INDIA_BBOX["lat_min"])
    ne_lat = min(ne_lat, INDIA_BBOX["lat_max"])
    sw_lng = max(sw_lng, INDIA_BBOX["lon_min"])
    ne_lng = min(ne_lng, INDIA_BBOX["lon_max"])

    if sw_lat >= ne_lat or sw_lng >= ne_lng:
        return {"type": "FeatureCollection", "features": []}

    bbox_geojson = {
        "type": "Polygon",
        "coordinates": [[
            [sw_lng, sw_lat], [ne_lng, sw_lat],
            [ne_lng, ne_lat], [sw_lng, ne_lat],
            [sw_lng, sw_lat]
        ]]
    }
    cells = list(h3.polygon_to_cells(h3.geo_to_h3shape(bbox_geojson), res))
    
    if len(cells) > 40000:
        cells = cells[:40000]

    counts_map = json.loads(pre_aggregated_counts_json) if pre_aggregated_counts_json else {}

    features = []
    for cell in cells:
        boundary = h3.cell_to_boundary(cell)
        coords = [[lng, lat] for lat, lng in boundary]
        coords.append(coords[0])
        
        company_count = counts_map.get(cell, 0)
        metrics = get_deterministic_metrics(cell)
        
        features.append({
            "type": "Feature",
            "properties": {
                "h3_index": cell,
                "h3_res": res,
                "company": company_count,
                **metrics
            },
            "geometry": {
                "type": "Polygon",
                "coordinates": [coords]
            }
        })

    return {"type": "FeatureCollection", "features": features}