import pandas as pd
import json
import os

def convert_to_geojson(input_file, output_file):
    if not os.path.exists(input_file):
        print(f"Error: {input_file} not found.")
        return

    print(f"Loading {input_file}...")
    df = pd.read_excel(input_file)

    # Filter out rows without coordinates
    df = df.dropna(subset=['Latitude', 'Longitude'])
    
    features = []
    for _, row in df.iterrows():
        # Clean up row data for properties
        # We'll include all columns as properties, handling NaN values
        properties = {}
        for col in df.columns:
            val = row[col]
            if pd.isna(val):
                properties[col] = None
            else:
                properties[col] = val

        feature = {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [float(row['Longitude']), float(row['Latitude'])]
            },
            "properties": properties
        }
        features.append(feature)

    geojson = {
        "type": "FeatureCollection",
        "features": features
    }

    print(f"Saving {len(features)} features to {output_file}...")
    with open(output_file, 'w') as f:
        json.dump(geojson, f, indent=2)
    
    print("Done.")

if __name__ == "__main__":
    INPUT_FILE = "output_coordinates.xlsx"
    OUTPUT_FILE = "output.geojson"
    convert_to_geojson(INPUT_FILE, OUTPUT_FILE)
