"""
UK Coastline Country Viewer
Shows which country you'd be facing from different points on the UK shoreline.
"""

import geopandas as gpd
import folium
from shapely.geometry import Point, LineString, MultiLineString
from shapely.ops import nearest_points
import numpy as np
from pyproj import Geod
import requests
import zipfile
from pathlib import Path
import os
from tqdm import tqdm

# Color mapping for different countries
COUNTRY_COLORS = {
    'United Kingdom': '#E74C3C',  # Red for UK
    'France': '#FF6B6B',
    'Belgium': '#4ECDC4',
    'Netherlands': '#FFD93D',
    'Germany': '#95E1D3',
    'Denmark': '#F38181',
    'Norway': '#AA96DA',
    'Ireland': '#6BCB77',
    'Spain': '#FFA07A',
    'Portugal': '#87CEEB',
    'Iceland': '#DDA15E',
    'Faroe Islands': '#BC6C25',
    'Open Ocean': '#2C3E50',  # Atlantic/Arctic
    'Unknown': '#95A5A6'
}


def download_natural_earth_data():
    """Download Natural Earth data if not already cached."""
    data_dir = Path('data')
    data_dir.mkdir(exist_ok=True)

    # Use 10m resolution for much better coastline detail
    shapefile_path = data_dir / 'ne_10m_admin_0_countries.shp'

    if shapefile_path.exists():
        print("Using cached Natural Earth data...")
        return str(shapefile_path)

    print("Downloading high-resolution Natural Earth data (this may take a moment)...")
    url = 'https://naciscdn.org/naturalearth/10m/cultural/ne_10m_admin_0_countries.zip'

    # Download the zip file
    response = requests.get(url, stream=True)
    zip_path = data_dir / 'ne_countries.zip'

    total_size = int(response.headers.get('content-length', 0))
    with open(zip_path, 'wb') as f:
        with tqdm(total=total_size, unit='B', unit_scale=True, desc="Downloading") as pbar:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
                pbar.update(len(chunk))

    print("Extracting...")
    # Extract the zip file
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall(data_dir)

    # Clean up zip file
    zip_path.unlink()

    print("Natural Earth data downloaded successfully!")
    return str(shapefile_path)


def load_geodata():
    """Load UK and world countries data from Natural Earth."""
    print("Loading geographical data...")

    # Download and get path to Natural Earth data
    shapefile_path = download_natural_earth_data()

    # Load world countries
    world = gpd.read_file(shapefile_path)

    # Get UK geometry
    uk = world[world['NAME'] == 'United Kingdom'].copy()

    # Get all countries (including UK for detection)
    all_countries = world.copy()

    return uk, all_countries, world


def get_coastline_points(uk_geom, spacing_km=1.0):
    """Extract points along the UK coastline at regular intervals.

    Args:
        uk_geom: UK geometry
        spacing_km: Distance between points in kilometers
    """
    from pyproj import Geod
    geod = Geod(ellps='WGS84')

    # Get the exterior boundary
    if uk_geom.geom_type == 'MultiPolygon':
        # For MultiPolygon, get all exterior boundaries
        lines = []
        for poly in uk_geom.geoms:
            lines.append(LineString(poly.exterior.coords))
        coastline = MultiLineString(lines)
    else:
        coastline = LineString(uk_geom.exterior.coords)

    # Estimate total length in km
    # Convert degrees to approximate km (this is rough, but we'll sample densely)
    # For more accurate length, we'd need to reproject, but for sampling this is sufficient
    coords = list(coastline.coords) if coastline.geom_type == 'LineString' else []

    # For MultiLineString, combine all coordinates
    if coastline.geom_type == 'MultiLineString':
        total_length_m = 0
        for line in coastline.geoms:
            coords_list = list(line.coords)
            for i in range(len(coords_list) - 1):
                lon1, lat1 = coords_list[i]
                lon2, lat2 = coords_list[i + 1]
                _, _, dist = geod.inv(lon1, lat1, lon2, lat2)
                total_length_m += dist
    else:
        coords_list = list(coastline.coords)
        total_length_m = 0
        for i in range(len(coords_list) - 1):
            lon1, lat1 = coords_list[i]
            lon2, lat2 = coords_list[i + 1]
            _, _, dist = geod.inv(lon1, lat1, lon2, lat2)
            total_length_m += dist

    total_length_km = total_length_m / 1000
    num_points = int(total_length_km / spacing_km)

    print(f"UK coastline length: ~{total_length_km:.0f} km")
    print(f"Sampling {num_points} points at {spacing_km} km intervals...")

    # Sample points along the coastline
    distances = np.linspace(0, coastline.length, num_points)
    points = [coastline.interpolate(distance) for distance in distances]

    return points, coastline


def calculate_outward_direction(point, coastline, uk_geom, distance=100):
    """
    Calculate the outward-facing direction from a coastline point.
    Returns the azimuth perpendicular to the coastline, facing away from UK.
    """
    geod = Geod(ellps='WGS84')

    # Find the position of this point along the coastline
    point_distance = coastline.project(point)

    # Get a small distance ahead and behind on the coastline to estimate tangent
    delta = 0.001  # Small fraction of total length
    total_length = coastline.length

    # Get point slightly ahead
    ahead_dist = min(point_distance + delta, total_length)
    point_ahead = coastline.interpolate(ahead_dist)

    # Get point slightly behind
    behind_dist = max(point_distance - delta, 0)
    point_behind = coastline.interpolate(behind_dist)

    # Calculate azimuth of the tangent (from behind to ahead)
    azimuth_tangent, _, _ = geod.inv(point_behind.x, point_behind.y,
                                      point_ahead.x, point_ahead.y)

    # Perpendicular directions are +90 and -90 degrees from tangent
    azimuth_perp1 = (azimuth_tangent + 90) % 360
    azimuth_perp2 = (azimuth_tangent - 90) % 360

    # Project a short distance in both perpendicular directions
    test_dist = 1000  # 1km for testing
    lon1, lat1, _ = geod.fwd(point.x, point.y, azimuth_perp1, test_dist)
    lon2, lat2, _ = geod.fwd(point.x, point.y, azimuth_perp2, test_dist)

    test_point1 = Point(lon1, lat1)
    test_point2 = Point(lon2, lat2)

    # Check which direction is outward (not contained in UK)
    # For MultiPolygon, check all polygons
    in_uk1 = uk_geom.contains(test_point1)
    in_uk2 = uk_geom.contains(test_point2)

    # Pick the direction that's NOT in the UK (outward direction)
    if not in_uk1:
        return test_point1, azimuth_perp1
    elif not in_uk2:
        return test_point2, azimuth_perp2
    else:
        # If both are somehow in UK, pick perpendicular 1
        return test_point1, azimuth_perp1


def find_facing_country(point, azimuth, countries_gdf, max_distance_km=40075):
    """
    Cast a ray from the coastline point and find which country it hits.
    Follows the great circle line around the entire Earth if needed.
    """
    geod = Geod(ellps='WGS84')

    # Cast a ray up to Earth's circumference (~40,075 km)
    # Sample points along the ray - use more samples for better accuracy
    distances = np.linspace(10, max_distance_km, 400)  # Start at 10km, fine sampling

    for dist in distances:
        lon, lat, _ = geod.fwd(point.x, point.y, azimuth, dist * 1000)
        ray_point = Point(lon, lat)

        # Check which country this point falls in
        for idx, country in countries_gdf.iterrows():
            if country.geometry.contains(ray_point):
                return country['NAME']

    # If we still haven't hit anything after going around the entire Earth
    return 'No land found'


def create_map(uk, coastline_data):
    """Create an interactive folium map with colored coastline."""
    print("Creating map visualization...")

    # Center on UK
    m = folium.Map(
        location=[54.5, -3.5],
        zoom_start=6,
        tiles='OpenStreetMap'
    )

    # Group consecutive points with the same country into line segments
    segments = []
    current_country = None
    current_segment = []

    for i, data in enumerate(coastline_data):
        point = data['point']
        country = data['country']

        if country != current_country:
            # Save previous segment if it exists
            if current_segment:
                segments.append({
                    'points': current_segment,
                    'country': current_country
                })

            # Start new segment
            current_segment = [[point.y, point.x]]
            current_country = country
        else:
            # Continue current segment
            current_segment.append([point.y, point.x])

    # Don't forget the last segment
    if current_segment:
        segments.append({
            'points': current_segment,
            'country': current_country
        })

    # Draw line segments
    print(f"Drawing {len(segments)} colored segments...")
    for segment in segments:
        country = segment['country']
        points = segment['points']
        color = COUNTRY_COLORS.get(country, COUNTRY_COLORS['Unknown'])

        if len(points) >= 2:
            folium.PolyLine(
                points,
                color=color,
                weight=4,
                opacity=0.8,
                popup=f"Facing: {country}"
            ).add_to(m)
        elif len(points) == 1:
            # Single point, draw a marker
            folium.CircleMarker(
                location=points[0],
                radius=2,
                color=color,
                fill=True,
                fillColor=color,
                fillOpacity=0.8,
                popup=f"Facing: {country}"
            ).add_to(m)

    # Add legend
    unique_countries = sorted(set(seg['country'] for seg in segments))
    legend_html = '''
    <div style="position: fixed;
                bottom: 50px; right: 50px; width: 200px; max-height: 500px;
                overflow-y: auto;
                background-color: white; z-index:9999; font-size:12px;
                border:2px solid grey; border-radius: 5px; padding: 10px">
    <p style="margin-bottom: 8px; font-weight: bold;">Facing Country:</p>
    '''

    for country in unique_countries:
        color = COUNTRY_COLORS.get(country, COUNTRY_COLORS['Unknown'])
        legend_html += f'''
        <p style="margin: 4px 0;">
            <span style="background-color:{color}; padding: 3px 8px; margin-right: 5px;"></span>
            {country}
        </p>
        '''

    legend_html += '</div>'
    m.get_root().html.add_child(folium.Element(legend_html))

    return m


def main():
    """Main execution function."""
    print("UK Coastline Country Viewer")
    print("=" * 50)

    # Load data
    uk, all_countries, world = load_geodata()

    # Get UK coastline points at 1km intervals
    uk_geom = uk.geometry.iloc[0]
    points, coastline = get_coastline_points(uk_geom, spacing_km=1.0)

    # Analyze each point
    print("Analyzing coastline points...")
    coastline_data = []

    for i, point in enumerate(tqdm(points, desc="Processing coastline", unit="points")):
        # Calculate outward direction
        _, azimuth = calculate_outward_direction(point, coastline, uk_geom)

        # Find which country we're facing (including UK)
        country = find_facing_country(point, azimuth, all_countries)

        coastline_data.append({
            'point': point,
            'azimuth': azimuth,
            'country': country
        })

    # Print summary
    print("\nSummary of countries faced:")
    country_counts = {}
    for data in coastline_data:
        country = data['country']
        country_counts[country] = country_counts.get(country, 0) + 1

    for country, count in sorted(country_counts.items(), key=lambda x: x[1], reverse=True):
        percentage = (count / len(coastline_data)) * 100
        print(f"  {country}: {count} points ({percentage:.1f}%)")

    # Create and save map
    m = create_map(uk, coastline_data)
    output_file = 'uk_coastline_map.html'
    m.save(output_file)

    print(f"\n✓ Map saved to {output_file}")
    print("Open this file in a web browser to view the interactive map!")


if __name__ == '__main__':
    main()
