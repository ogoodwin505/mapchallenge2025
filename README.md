# UK Coastline Country Viewer

A visualization showing which country you would be facing when looking out from any point along the UK shoreline.

## How it works

1. Loads UK coastline geometry
2. Samples points along the coastline
3. Calculates the perpendicular (outward-facing) direction from each point
4. Determines which country lies in that direction
5. Creates a colored map showing destination countries

## Installation

```bash
pip install -r requirements.txt
```

## Usage

```bash
python uk_coastline_map.py
```

This will generate an interactive HTML map showing the UK coastline colored by destination country.
