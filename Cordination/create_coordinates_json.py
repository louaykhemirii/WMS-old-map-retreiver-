import os
import csv
import json
import re
from typing import Dict, List, Tuple
from charset_normalizer import detect
import unicodedata
from math import copysign

def dms_to_decimal(dms_str: str) -> Tuple[float, float]:
    """Convert degrees-minutes-seconds to decimal degrees"""
    if not dms_str or dms_str.strip() == '':
        return 0.0, 0.0

    parts = re.split(r'[°\'"]+', dms_str.replace('"', '').replace("'", ''))
    parts = [p.strip() for p in parts if p.strip()]

    if len(parts) < 4:
        return 0.0, 0.0

    try:
        lat_deg = float(parts[0])
        lat_min = float(parts[1])
        lat_sec = float(parts[2])
        lon_deg = float(parts[3])
        lon_min = float(parts[4]) if len(parts) > 4 else 0.0
        lon_sec = float(parts[5]) if len(parts) > 5 else 0.0

        lat = copysign(abs(lat_deg) + lat_min / 60 + lat_sec / 3600, lat_deg)
        lon = copysign(abs(lon_deg) + lon_min / 60 + lon_sec / 3600, lon_deg)

        return lat, lon
    except (ValueError, IndexError):
        return 0.0, 0.0

def detect_file_encoding(filename: str) -> str:
    """Detect the encoding of a file using charset-normalizer."""
    try:
        with open(filename, 'rb') as file:
            raw_data = file.read()
            result = detect(raw_data)
            encoding = result.get('encoding', 'windows-1250')
            print(f"Detected encoding: {encoding}")
            return encoding
    except Exception as e:
        print(f"Error detecting encoding: {e}. Falling back to 'windows-1250'.")
        return 'windows-1250'

def load_coordinates_from_csv(csv_file: str) -> Dict[str, Tuple[float, float]]:
    """Load coordinates from CSV file and return a dictionary mapping IDs to coordinates."""
    coordinates = {}
    encoding = detect_file_encoding(csv_file)

    try:
        with open(csv_file, mode='r', encoding=encoding, newline='') as file:
            csv_reader = csv.DictReader(file, delimiter=';')
            
            for row in csv_reader:
                try:
                    id = row['id'].strip()
                    if not id:
                        continue

                    coords_str = row['geometry_latlon'].strip('"') if row['geometry_latlon'] else ''
                    coords_decimal_str = row.get('g_decimal', '').strip('"')

                    if coords_decimal_str and ',' in coords_decimal_str:
                        try:
                            lat, lon = map(float, coords_decimal_str.split(','))
                        except ValueError:
                            lat, lon = dms_to_decimal(coords_str)
                    elif coords_str:
                        lat, lon = dms_to_decimal(coords_str)
                    else:
                        continue

                    if lat != 0.0 and lon != 0.0:
                        coordinates[id] = (lat, lon)

                except (KeyError, ValueError) as e:
                    print(f"Error parsing row: {row}. Details: {str(e)}")
                    continue

    except Exception as e:
        print(f"Error reading CSV file: {e}")
        raise

    return coordinates

def process_images_and_create_json(images_dir: str, coordinates: Dict[str, Tuple[float, float]], output_json: str):
    """Process images and create JSON file with coordinates."""
    image_data = []

    try:
        for filename in os.listdir(images_dir):
            if filename.endswith('.png'):
                # Extract ID from filename (numbers before underscore)
                match = re.match(r'^(\d+)_', filename)
                if match:
                    id = match.group(1)
                    if id in coordinates:
                        lat, lon = coordinates[id]
                        image_data.append({
                            'filename': filename,
                            'id': id,
                            'coordinates': {
                                'latitude': lat,
                                'longitude': lon
                            }
                        })
                    else:
                        print(f"Warning: No coordinates found for image {filename}")

        # Write to JSON file
        with open(output_json, 'w', encoding='utf-8') as f:
            json.dump(image_data, f, indent=2, ensure_ascii=False)
        
        print(f"Successfully created JSON file: {output_json}")
        print(f"Processed {len(image_data)} images")

    except Exception as e:
        print(f"Error processing images: {e}")
        raise

def main():
    # File paths
    csv_file = r"F:\3rd semester master\Thesis\WMSRequest\lasy-26-2 1(Arkusz1).csv"
    images_dir = r"F:\3rd semester master\Thesis\WMSRequest\wyniki"
    output_json = "image_coordinates.json"

    try:
        # Load coordinates from CSV
        print("Loading coordinates from CSV...")
        coordinates = load_coordinates_from_csv(csv_file)
        print(f"Loaded coordinates for {len(coordinates)} locations")

        # Process images and create JSON
        print("Processing images and creating JSON...")
        process_images_and_create_json(images_dir, coordinates, output_json)

    except Exception as e:
        print(f"Error: {str(e)}")
        return 1

    return 0

if __name__ == "__main__":
    main() 