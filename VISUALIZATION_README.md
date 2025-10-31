# UK Longest Views Visualization

This project computes and visualizes the 5 longest direct views from the UK coastline to distant countries.

## Project Structure

The project is now separated into data generation and visualization:

### Data Generation

**File:** `generate_longest_views_data.py`

Computes the longest views from the UK coastline and saves results to `longest_views_data.json`.

```bash
python generate_longest_views_data.py
```

This process:
- Samples the UK coastline at 10km intervals (~1,222 points)
- Calculates outward-facing directions
- Finds destination countries via ray casting
- Filters out paths that intersect the UK
- Saves the top 5 longest views to JSON

**Output:** `longest_views_data.json` - Contains view data including start/end coordinates, distances, and countries

### Visualizations

Once you have the data file, you can generate visualizations without recomputing:

#### 1. Plotly 3D Globe (Python)

**File:** `visualize_plotly.py`

```bash
python visualize_plotly.py
```

**Output:** `longest_views_plotly.html`

Features:
- Interactive 3D orthographic globe projection
- Drag to rotate
- Scroll to zoom
- Full great circle routes
- Markers at start and end points
- Legend with distances

#### 2. Globe.GL (WebGL)

**File:** `visualize_globegl.html`

Simply open `visualize_globegl.html` in a web browser!

Features:
- Stunning WebGL-powered 3D Earth
- Real Earth imagery and topology
- Auto-rotation
- Animated arcs along great circles
- Hover tooltips
- Info panel with view details

**Note:** Requires internet connection to load globe.gl library and Earth textures.

#### 3. Folium 2D Map (Legacy)

**File:** `longest_views_map.py`

```bash
python longest_views_map.py
```

**Output:** `longest_views_map.html`

Features:
- Traditional 2D map view
- Full great circle routes drawn
- Color-coded paths
- Interactive legend

## Current Results

### Top 5 Longest Views from UK Coastline:

1. **Antarctica** - 14,771 km
   - From: (54.35°N, -3.43°W) - Irish Sea coast
   - Azimuth: 206.1° (southwest)

2. **Antarctica** - 14,570 km
   - From: (54.68°N, -4.41°W) - Northwest England coast
   - Azimuth: 204.1° (southwest)

3. **Panama** - 8,344 km
   - From: (55.48°N, -5.72°W) - Scottish west coast
   - Azimuth: 263.0° (west)

4. **Costa Rica** - 8,344 km
   - From: (50.86°N, -4.55°W) - Cornwall coast
   - Azimuth: 268.0° (west)

5. **Brazil** - 7,842 km
   - From: (60.23°N, -1.66°W) - Shetland Islands
   - Azimuth: 227.3° (southwest)

## Workflow

### Quick Tweaking

To experiment with visualizations without recomputing:

1. Run data generation once: `python generate_longest_views_data.py`
2. Tweak visualizations as much as you want:
   - `python visualize_plotly.py` (modify colors, sizes, layout, etc.)
   - Edit `visualize_globegl.html` (modify appearance, animations, etc.)

### Full Recompute

To change parameters (coastline sampling, filtering, etc.):

1. Modify `generate_longest_views_data.py`
2. Run: `python generate_longest_views_data.py`
3. Generate visualizations

## Technical Details

### Great Circle Calculations

All routes follow geodesic (great circle) paths calculated using the WGS84 ellipsoid. The PyProj library's `Geod` class provides accurate distance and azimuth calculations.

### UK Intersection Filtering

Paths are validated by sampling 200 points along each great circle route. If any point (beyond the first 10km) intersects UK territory, the view is excluded. This prevents counting views where the great circle curves back through the UK.

### Coastline Sampling

The UK coastline is approximately 12,225 km long. Sampling at 10km intervals provides good coverage while keeping computation time reasonable.

## Dependencies

```
geopandas>=0.14.0
folium>=0.15.0
shapely>=2.0.0
pyproj>=3.6.0
matplotlib>=3.8.0
numpy>=1.24.0
requests>=2.31.0
tqdm>=4.66.0
plotly>=5.18.0
```

Install with:
```bash
pip install -r requirements.txt
```

## Data Source

Geographic data from [Natural Earth](https://www.naturalearthdata.com/):
- 10m resolution country boundaries
- Automatically downloaded and cached in `data/` directory
