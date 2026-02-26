from flask import Flask, jsonify, render_template, request
from grid import india_h3_grid, get_grid_by_point, get_grid_by_bounds, RESOLUTION, get_category_details, get_deterministic_metrics
import h3
import pandas as pd
import os
import json
import hashlib

app = Flask(__name__)

EXCEL_FILE = "output_coordinates.xlsx"
CACHED_STORES = []
PRE_AGGREGATED_COUNTS = {}

# Global cache for GeoJSON
GEOJSON_CACHE = {
    "states": None,
    "districts": None
}

def process_geojson_metrics(data, name_keys, company_mod, h3_res):
    """Utility to inject metrics into GeoJSON features safely."""
    for feature in data.get('features', []):
        props = feature.get('properties', {})
        # Try different possible keys for name
        name = "Unknown"
        for key in name_keys:
            if key in props:
                name = props[key]
                break
        # Compute deterministic metrics only if name is valid
        metrics = {}
        if name and name != "Unknown":
            try:
                metrics = get_deterministic_metrics(name)
            except Exception:
                metrics = {}
        props.update({
            "h3_index": name,
            "h3_res": h3_res,
            "company": int(hashlib.sha256(str(name).encode()).hexdigest(), 16) % company_mod,
            **metrics
        })
    return data

def preload_geojson():
    """Load and process GeoJSON files at startup."""
    static_dir = os.path.join(app.root_path, 'static')
    
    # Process States
    states_path = os.path.join(static_dir, "india_states.geojson")
    if os.path.exists(states_path):
        print(f"[*] Pre-loading States GeoJSON...")
        with open(states_path, 'r') as f:
            data = json.load(f)
            GEOJSON_CACHE["states"] = process_geojson_metrics(
                data, ["ST_NM", "state_name"], 500, 0
            )
            print("[*] States GeoJSON cached.")

    # Process Districts
    districts_path = os.path.join(static_dir, "india_districts.geojson")
    if os.path.exists(districts_path):
        print(f"[*] Pre-loading Districts GeoJSON (this may take a moment)...")
        with open(districts_path, 'r') as f:
            data = json.load(f)
            GEOJSON_CACHE["districts"] = process_geojson_metrics(
                data, ["district", "DISTRICT"], 100, 0
            )
            print("[*] Districts GeoJSON cached.")

# Startup: Load and Pre-index Data
if os.path.exists(EXCEL_FILE):
    print(f"[*] Loading data from {EXCEL_FILE}...")
    try:
        df = pd.read_excel(EXCEL_FILE)
        
        def clean_coord(val):
            try: return float(val)
            except: return None

        df['lat'] = df['Latitude'].apply(clean_coord)
        df['lng'] = df['Longitude'].apply(clean_coord)
        df = df.dropna(subset=['lat', 'lng'])
        
        # Pre-calculate H3 indexes for resolutions 0-9
        for res in range(0, 10):
            col_name = f'h3_res{res}'
            print(f"[*] Indexing resolution {res}...")
            df[col_name] = df.apply(lambda r: h3.latlng_to_cell(r['lat'], r['lng'], res), axis=1)
            
            # Aggregate counts for each resolution
            PRE_AGGREGATED_COUNTS[res] = df[col_name].value_counts().to_dict()
        
        CACHED_STORES = df.to_dict(orient="records")
        print(f"[*] Loaded {len(CACHED_STORES)} records.")
    except Exception as e:
        print(f"[!] Error loading data: {e}")
        CACHED_STORES = []
        PRE_AGGREGATED_COUNTS = {}

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/grid")
def grid_page():
    return render_template("grid.html")

@app.route("/state")
def state_page():
    return render_template("states.html")

@app.route("/district")
def district_page():
    return render_template("districts.html")

@app.route("/api/stores")
def get_stores():
    return jsonify(CACHED_STORES)

@app.route("/api/details/<category>/<h3_index>")
def category_details(category, h3_index):
    res = request.args.get('res', type=int, default=RESOLUTION)
    details = get_category_details(category, h3_index, res, stores=CACHED_STORES)
    return jsonify({"category": category, "h3_index": h3_index, "data": details})

@app.route("/api/india-grid")
def india_grid():
    if not os.path.exists(EXCEL_FILE):
        return jsonify({"type": "FeatureCollection", "features": []})
        
    df = pd.read_excel(EXCEL_FILE)
    stores = df.to_dict(orient="records")
    grid = india_h3_grid(res=RESOLUTION, stores=stores)
    return jsonify(grid)

@app.route("/api/grid-by-point")
def grid_by_point():
    lat = request.args.get('lat', type=float)
    lng = request.args.get('lng', type=float)
    res = request.args.get('res', default=RESOLUTION, type=int)
    k = request.args.get('k', default=1, type=int)
    
    if lat is None or lng is None:
        return jsonify({"error": "Missing lat or lng"}), 400

    if not os.path.exists(EXCEL_FILE):
        stores = []
    else:
        df = pd.read_excel(EXCEL_FILE)
        stores = df.to_dict(orient="records")

    grid = get_grid_by_point(lat, lng, res=res, stores=stores, k=k)
    return jsonify(grid)

@app.route("/api/grid-by-bounds")
def grid_by_bounds():
    sw_lat = request.args.get('sw_lat', type=float)
    sw_lng = request.args.get('sw_lng', type=float)
    ne_lat = request.args.get('ne_lat', type=float)
    ne_lng = request.args.get('ne_lng', type=float)
    res = request.args.get('res', type=int, default=RESOLUTION)
    
    if None in [sw_lat, sw_lng, ne_lat, ne_lng]:
        return jsonify({"error": "Missing parameters"}), 400

    counts_json = json.dumps(PRE_AGGREGATED_COUNTS.get(res, {}))
    
    grid_geojson = get_grid_by_bounds(
        sw_lat, sw_lng, ne_lat, ne_lng, res, 
        pre_aggregated_counts_json=counts_json
    )
    return jsonify(grid_geojson)


@app.route("/api/states-geojson")
def get_states_geojson():
    if GEOJSON_CACHE["states"]:
        return jsonify(GEOJSON_CACHE["states"])
    return jsonify({"error": "States GeoJSON not cached"}), 404

@app.route("/api/districts-geojson")
def get_districts_geojson():
    if GEOJSON_CACHE["districts"]:
        return jsonify(GEOJSON_CACHE["districts"])
    return jsonify({"error": "Districts GeoJSON not cached"}), 404

preload_geojson()

if __name__ == "__main__":
    app.run(debug=True, port=5009, threaded=True)