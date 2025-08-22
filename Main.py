import os
import csv
import requests
import sys
import re
import math
from math import copysign
import time
import json
from typing import List, Tuple, Dict
from charset_normalizer import detect
import unicodedata


class RowData:
    def __init__(self, id: str, name: str, rodzaj: str, woj: str, powiat: str, gmina: str, lat: float, lon: float):
        self.id = id
        self.name = name
        self.rodzaj = rodzaj
        self.woj = woj
        self.pow = powiat
        self.gmin = gmina
        self.lat = lat
        self.lon = lon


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


def sanitize_filename(filename: str) -> str:
    """
    Sanitize a filename by replacing invalid characters and normalizing Polish characters.

    Args:
        filename (str): The filename to sanitize.

    Returns:
        str: The sanitized filename.
    """
    # Normalize Unicode characters (e.g., convert Ż to Z)
    filename = unicodedata.normalize('NFKD', filename).encode('ASCII', 'ignore').decode('ASCII')

    # Replace spaces with underscores
    filename = filename.replace(" ", "_")

    # Remove invalid characters for Windows filenames
    invalid_chars = '<>:"/\\|?*'
    for char in invalid_chars:
        filename = filename.replace(char, '')

    # Replace Polish characters with ASCII equivalents if they still remain
    polish_chars = {
        'Ą': 'A', 'Ć': 'C', 'Ę': 'E', 'Ł': 'L', 'Ń': 'N', 'Ó': 'O', 'Ś': 'S', 'Ź': 'Z', 'Ż': 'Z',
        'ą': 'a', 'ć': 'c', 'ę': 'e', 'ł': 'l', 'ń': 'n', 'ó': 'o', 'ś': 's', 'ź': 'z', 'ż': 'z'
    }
    for polish_char, ascii_char in polish_chars.items():
        filename = filename.replace(polish_char, ascii_char)

    return filename


def load_existing_coordinates(output_file: str = "image_coordinates.json") -> List[Dict]:
    """
    Load existing coordinates from JSON file if it exists.
    
    Args:
        output_file (str): Path to the JSON file to load
        
    Returns:
        List[Dict]: List of existing coordinate data
    """
    try:
        if os.path.exists(output_file):
            with open(output_file, 'r', encoding='utf-8') as f:
                existing_data = json.load(f)
                print(f"Loaded {len(existing_data)} existing coordinates from {output_file}")
                return existing_data
        else:
            print(f"No existing coordinates file found. Creating new file: {output_file}")
            return []
    except Exception as e:
        print(f"Error loading existing coordinates: {str(e)}. Starting with empty list.")
        return []


def save_coordinates_to_json(coordinates_data: List[Dict], output_file: str = "image_coordinates.json"):
    """
    Save coordinates data to a JSON file.
    
    Args:
        coordinates_data (List[Dict]): List of dictionaries containing image and coordinate data
        output_file (str): Path to the JSON file to save
    """
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(coordinates_data, f, indent=2, ensure_ascii=False)
        print(f"Coordinates saved to: {output_file} ({len(coordinates_data)} total entries)")
    except Exception as e:
        print(f"Error saving coordinates to JSON: {str(e)}")


def append_coordinate_to_json(coordinate_data: Dict, output_file: str = "image_coordinates.json"):
    """
    Append a single coordinate entry to the JSON file incrementally.
    
    Args:
        coordinate_data (Dict): Single coordinate data dictionary to append
        output_file (str): Path to the JSON file to update
    """
    try:
        # Load existing data
        existing_data = load_existing_coordinates(output_file)
        
        # Check if this image ID already exists to avoid duplicates
        existing_ids = [item.get('id') for item in existing_data]
        if coordinate_data.get('id') in existing_ids:
            print(f"Image ID {coordinate_data.get('id')} already exists in JSON. Skipping duplicate.")
            return
        
        # Append new data
        existing_data.append(coordinate_data)
        
        # Save updated data
        save_coordinates_to_json(existing_data, output_file)
        print(f"Added coordinate data for {coordinate_data.get('name', 'Unknown')} (ID: {coordinate_data.get('id')})")
        
    except Exception as e:
        print(f"Error appending coordinate to JSON: {str(e)}")


def download_map(location: RowData, output_dir: str) -> Tuple[bool, Dict]:
    base_url = "https://pastmaps.cenagis.edu.pl/geoserver/ihpan/wms/"

    # Convert WGS84 to Web Mercator (EPSG:3857)
    lon_3857 = location.lon * 20037508.34 / 180
    lat_3857 = math.log(math.tan((90 + location.lat) * math.pi / 360)) / (math.pi / 180)
    lat_3857 = lat_3857 * 20037508.34 / 180

    # Define bounding box (size in meters)
    offset = 2000
    bbox = (
        lon_3857 - offset,
        lat_3857 - offset,
        lon_3857 + offset,
        lat_3857 + offset
    )

    params = {
        "REQUEST": "GetMap",
        "SERVICE": "WMS",
        "VERSION": "1.3.0",
        "FORMAT": "image/png",
        "STYLES": "",
        "TRANSPARENT": "true",
        "LAYERS": "topp:m25k_3857",
        "TILED": "true",
        "WIDTH": "720",
        "HEIGHT": "720",
        "CRS": "EPSG:3857",
        "BBOX": ",".join(map(str, bbox))
    }

    # Sanitize the filename to handle Polish characters and invalid characters
    filename = sanitize_filename(f"{location.id}_{location.name}.png")
    filepath = os.path.join(output_dir, filename)

    # Prepare coordinate data for JSON
    coordinate_data = {
        "id": location.id,
        "name": location.name,
        "filename": filename,
        "filepath": filepath,
        "coordinates": {
            "latitude": location.lat,
            "longitude": location.lon,
            "latitude_decimal": round(location.lat, 6),
            "longitude_decimal": round(location.lon, 6)
        },
        "location_info": {
            "rodzaj": location.rodzaj,
            "województwo": location.woj,
            "powiat": location.pow,
            "gmina": location.gmin
        },
        "map_info": {
            "bbox": bbox,
            "bbox_epsg3857": bbox,
            "image_size": "720x720",
            "scale": "1:25,000",
            "wms_layer": "topp:m25k_3857"
        },
        "download_timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
    }

    try:
        response = requests.get(base_url, params=params, stream=True)
        response.raise_for_status()

        with open(filepath, 'wb') as f:
            for chunk in response.iter_content(8192):
                f.write(chunk)

        print(f"Zapisano: {filepath}")
        return True, coordinate_data

    except Exception as e:
        print(f"Błąd pobierania {filename}: {str(e)}")
        return False, coordinate_data


def detect_file_encoding(filename: str) -> str:
    """Detect the encoding of a file using charset-normalizer."""
    try:
        with open(filename, 'rb') as file:
            raw_data = file.read()
            result = detect(raw_data)
            encoding = result.get('encoding', 'windows-1250')  # Fallback to windows-1250 for Polish text
            print(f"Detected encoding: {encoding}")
            return encoding
    except Exception as e:
        print(f"Error detecting encoding: {e}. Falling back to 'windows-1250'.")
        return 'windows-1250'


def load_data(filename: str) -> List[RowData]:
    """
    Load location data from a CSV file and return a list of RowData objects.

    Args:
        filename (str): Path to the CSV file.

    Returns:
        List[RowData]: List of location data as RowData objects.

    Raises:
        FileNotFoundError: If the CSV file does not exist.
        csv.Error: If there's an error reading the CSV file.
    """
    data = []

    # Detect the file's encoding
    encoding = detect_file_encoding(filename)

    try:
        with open(filename, mode='r', encoding=encoding, newline='') as file:
            # Debug: Print the first line to inspect the header
            first_line = file.readline().strip()
            print(f"First line (header): {first_line}")
            file.seek(0)  # Reset file pointer to start

            # Use comma as delimiter since the CSV uses commas
            csv_reader = csv.DictReader(file, delimiter=',')

            # Debug: Print the fieldnames to verify parsing
            print(f"Parsed fieldnames: {csv_reader.fieldnames}")

            # Fix encoding issues in column names
            csv_reader.fieldnames = [name.replace('?', 'ł').replace('�', 'ó') for name in csv_reader.fieldnames]

            for row in csv_reader:
                try:
                    # Debug: Print the raw name to inspect encoding
                    raw_name = row['name']
                    print(f"Raw name: {raw_name} | Bytes: {raw_name.encode('utf-8', errors='replace')}")

                    # Fix encoding issues in the name field by normalizing Polish characters
                    name = row['name']
                    # Replace common Polish characters that might still be misinterpreted
                    name = name.replace('?', 'ł').replace('�', 'ó')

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
                        lat, lon = 0.0, 0.0

                    data.append(RowData(
                        id=row['id'],
                        name=name,
                        rodzaj=row['rodzaj obiektu'],
                        woj=row['województwo'],
                        powiat=row['powiat'],
                        gmina=row['gmina'],
                        lat=lat,
                        lon=lon
                    ))
                except (KeyError, ValueError) as e:
                    print(f"Błąd parsowania wiersza: {row}. Szczegóły: {str(e)}")
                    continue

        return data

    except FileNotFoundError:
        print(f"Error: File '{filename}' not found.")
        raise
    except csv.Error as e:
        print(f"Error: Failed to read CSV file: {e}")
        raise
    except Exception as e:
        print(f"Unexpected error while reading CSV file: {e}")
        raise


def main():
    input_file = "lasy-26-2 1(Arkusz1).csv"
    output_dir = "./"
    processed_count = 0

    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    try:
        data = load_data(input_file)
        
        # Load existing coordinates to check what's already been processed
        existing_coordinates = load_existing_coordinates("image_coordinates.json")
        existing_ids = [item.get('id') for item in existing_coordinates]
        print(f"Found {len(existing_ids)} already processed images")

        for location in data:
            if location.lat != 0 and location.lon != 0:
                # Skip if already processed
                if location.id in existing_ids:
                    print(f"Skipping {location.name} (ID: {location.id}) - already processed")
                    continue
                
                success, coordinate_data = download_map(location, output_dir)
                if success:
                    # Save coordinate data incrementally
                    append_coordinate_to_json(coordinate_data, "image_coordinates.json")
                    processed_count += 1
                time.sleep(15)

        print(f"Processing complete. Total images processed in this session: {processed_count}")
        print(f"Total images in coordinate database: {len(existing_coordinates) + processed_count}")

    except Exception as e:
        print(f"error: {str(e)}")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
