# Historical Forest Map Downloader

This Python tool automates the download of historical forest map images for locations in Poland using a public WMS (Web Map Service). It parses location data from a CSV file, downloads georeferenced map images, and saves a structured JSON database linking each image to its coordinates and metadata.

## Features
- Downloads 1:25,000 scale historical map tiles from a WMS server
- Parses and normalizes Polish location data from CSV
- Saves each image with a sanitized filename
- Incrementally builds a JSON file with image coordinates and metadata
- Resume capability: skips already processed images

## Requirements
- Python 3.7+
- See `requirements.txt` for dependencies

## Usage
1. Place your input CSV file (e.g., `lasy-26-2 1(Arkusz1).csv`) in the project directory.
2. Run the main script:
   ```bash
   python Main.py
   ```
3. Downloaded images and the `image_coordinates.json` file will be saved in the output directory.

## License
[Louay Khemiri] 