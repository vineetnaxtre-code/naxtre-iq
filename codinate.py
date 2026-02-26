import pandas as pd
import requests
import time
import os

API_KEY = "" # Add your Google Maps API Key here
INPUT_FILE = "test.xlsx"
OUTPUT_FILE = "output_coordinates.xlsx"
ADDRESS_COLUMN = "locations[0].address"

if not os.path.exists(INPUT_FILE):
    print(f"Error: {INPUT_FILE} not found.")
    exit(1)

print(f"Loading {INPUT_FILE}...")
df = pd.read_excel(INPUT_FILE)

if ADDRESS_COLUMN not in df.columns:
    print(f"Error: Column '{ADDRESS_COLUMN}' not found.")
    print(f"Columns in file: {df.columns.tolist()}")
    exit(1)

# Ensure columns exist
for col in ["Latitude", "Longitude"]:
    if col not in df.columns:
        df[col] = None

cache = {}

def get_coordinates(address):
    if address in cache:
        return cache[address]

    url = "https://maps.googleapis.com/maps/api/geocode/json"
    params = {"address": address, "key": API_KEY}

    try:
        response = requests.get(url, params=params, timeout=10)
        data = response.json()

        if data["status"] == "OK":
            loc = data["results"][0]["geometry"]["location"]
            lat, lng = loc["lat"], loc["lng"]
            cache[address] = (lat, lng)
            return lat, lng
        elif data["status"] == "OVER_QUERY_LIMIT":
            print("API limit reached. Stopping.")
            return "STOP", "STOP"
        else:
            print(f"API Error ({data['status']}) for: {address}")
            
    except Exception as e:
        print(f"Connection error: {e}")

    cache[address] = (None, None)
    return None, None

print(f"Starting geocoding for {len(df)} records...")

try:
    for i, row in df.iterrows():
        # Skip if already geocoded
        if pd.notnull(row.get("Latitude")) and pd.notnull(row.get("Longitude")):
            continue

        address = str(row[ADDRESS_COLUMN]).strip()
        if address and address.lower() != "nan":
            lat, lng = get_coordinates(address)
            
            if lat == "STOP":
                break
                
            df.at[i, "Latitude"] = lat
            df.at[i, "Longitude"] = lng
            
            status = f"Found: {lat}, {lng}" if lat else "Not found"
            print(f"[{i+1}/{len(df)}] {address[:40]}... -> {status}")
            
            time.sleep(0.1) 
except KeyboardInterrupt:
    print("\nSaving progress...")

df.to_excel(OUTPUT_FILE, index=False)
print(f"Done. Saved to {OUTPUT_FILE}")