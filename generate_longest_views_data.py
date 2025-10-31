"""
Generate Longest Views Data
Computes the 5 longest views from UK coastline and saves to JSON.
This separates expensive computation from visualization.
"""

import geopandas as gpd
import numpy as np
from pyproj import Geod
from shapely.geometry import Point, LineString, MultiLineString
import requests
import zipfile
from pathlib import Path
from tqdm import tqdm
import json
from multiprocessing import Pool, cpu_count
from functools import partial


def download_natural_earth_data():
    """Download Natural Earth data if not already cached."""
    data_dir = Path('data')
    data_dir.mkdir(exist_ok=True)

    shapefile_path = data_dir / 'ne_10m_admin_0_countries.shp'

    if shapefile_path.exists():
        print("Using cached Natural Earth data...")
        return str(shapefile_path)

    print("Downloading Natural Earth data...")
    url = 'https://naciscdn.org/naturalearth/10m/cultural/ne_10m_admin_0_countries.zip'

    response = requests.get(url, stream=True)
    zip_path = data_dir / 'ne_countries.zip'

    total_size = int(response.headers.get('content-length', 0))
    with open(zip_path, 'wb') as f:
        with tqdm(total=total_size, unit='B', unit_scale=True, desc="Downloading") as pbar:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
                pbar.update(len(chunk))

    print("Extracting...")
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        zip_ref.extractall(data_dir)

    zip_path.unlink()
    print("Data downloaded successfully!")
    return str(shapefile_path)


def load_geodata():
    """Load UK and world countries data from Natural Earth."""
    print("Loading geographical data...")
    shapefile_path = download_natural_earth_data()
    world = gpd.read_file(shapefile_path)
    uk = world[world['NAME'] == 'United Kingdom'].copy()
    all_countries = world.copy()
    return uk, all_countries, world


def get_coastline_points(uk_geom, spacing_km=1.0):
    """Extract points along the UK coastline at regular intervals."""
    geod = Geod(ellps='WGS84')

    # Get the exterior boundary
    if uk_geom.geom_type == 'MultiPolygon':
        lines = []
        for poly in uk_geom.geoms:
            lines.append(LineString(poly.exterior.coords))
        coastline = MultiLineString(lines)
    else:
        coastline = LineString(uk_geom.exterior.coords)

    # Calculate total coastline length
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


def calculate_outward_direction(point, coastline, uk_geom):
    """Calculate the outward-facing direction from a coastline point."""
    geod = Geod(ellps='WGS84')

    # Find the position of this point along the coastline
    point_distance = coastline.project(point)

    # Get a small distance ahead and behind on the coastline to estimate tangent
    delta = 0.001
    total_length = coastline.length

    # Get point slightly ahead
    ahead_dist = min(point_distance + delta, total_length)
    point_ahead = coastline.interpolate(ahead_dist)

    # Get point slightly behind
    behind_dist = max(point_distance - delta, 0)
    point_behind = coastline.interpolate(behind_dist)

    # Calculate azimuth of the tangent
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
    in_uk1 = uk_geom.contains(test_point1)
    in_uk2 = uk_geom.contains(test_point2)

    # Pick the direction that's NOT in the UK (outward direction)
    if not in_uk1:
        return azimuth_perp1
    elif not in_uk2:
        return azimuth_perp2
    else:
        return azimuth_perp1


def find_facing_country_and_distance(point, azimuth, countries_gdf, max_distance_km=20000):
    """
    Cast a ray from the coastline point and find which country it hits and the distance.
    Excludes UK to avoid counting rays that curve back and hit the UK.
    Returns (country_name, distance_km, hit_point)

    Uses dense sampling to avoid missing nearby countries:
    - Every 5km for first 500km (to catch nearby countries like France, Ireland)
    - Every 25km for 500-2000km (regional countries)
    - Every 100km for 2000-20000km (distant countries)

    Max distance is 20,000km (half Earth's circumference) - anything beyond this
    would be going "the long way" around the globe.
    """
    geod = Geod(ellps='WGS84')

    # Create spatial index if not already present
    if not hasattr(countries_gdf, 'sindex'):
        countries_gdf.sindex

    # Dense sampling to catch all countries, especially nearby ones
    near_distances = np.arange(5, 500, 5)           # Every 5km up to 500km
    mid_distances = np.arange(500, 2000, 25)        # Every 25km up to 2000km
    far_distances = np.arange(2000, max_distance_km, 100)  # Every 100km to max
    distances = np.concatenate([near_distances, mid_distances, far_distances])

    for dist_km in distances:
        lon, lat, _ = geod.fwd(point.x, point.y, azimuth, dist_km * 1000)
        ray_point = Point(lon, lat)

        # Use spatial index to find potential countries (much faster than checking all)
        possible_matches_index = list(countries_gdf.sindex.intersection(ray_point.bounds))
        possible_matches = countries_gdf.iloc[possible_matches_index]

        # Check which country this point falls in (only checking nearby countries)
        for idx, country in possible_matches.iterrows():
            if country.geometry.contains(ray_point):
                country_name = country['NAME']
                # Skip UK - we only want views to other countries
                if country_name == 'United Kingdom':
                    continue
                return country_name, dist_km, ray_point

    return None, None, None


def path_intersects_land(start_point, azimuth, distance_km, all_countries, target_country):
    """
    Check if a great circle path intersects any land EXCEPT the target country at destination.
    Uses adaptive dense sampling to detect intersections.
    Start checking from 50km out to avoid detecting the starting point on the coast.

    Returns True if path crosses land (including UK if it curves back!), False if clear ocean view.
    """
    geod = Geod(ellps='WGS84')

    # Use adaptive sampling based on distance
    # For long distances, check every ~50km (faster but still accurate)
    # For short distances, check every ~10km
    if distance_km > 5000:
        num_check_points = int(distance_km / 50)
    else:
        num_check_points = int(distance_km / 10)

    num_check_points = max(100, num_check_points)  # Minimum 100 points

    # Check points from 50km out to 95% of distance (skip last 5% which is the destination)
    check_distance = distance_km * 0.95
    distances = np.linspace(50, check_distance, num_check_points)

    for dist_km in distances:
        lon, lat, _ = geod.fwd(start_point.x, start_point.y, azimuth, dist_km * 1000)
        test_point = Point(lon, lat)

        # Use spatial index to find potential countries (much faster)
        possible_matches_index = list(all_countries.sindex.intersection(test_point.bounds))
        possible_matches = all_countries.iloc[possible_matches_index]

        # Check if point intersects any country
        for idx, country in possible_matches.iterrows():
            if country.geometry.contains(test_point):
                country_name = country['NAME']
                # ONLY allow the target country (destination) - we're past the 50km buffer
                # so hitting UK here means the path curved back through UK (BAD!)
                if country_name == target_country:
                    continue
                # Any other country (including UK!) means the path crosses land
                return True

    return False


def process_single_point(point, coastline, uk_geom, all_countries):
    """Process a single coastline point to find facing country and distance."""
    # Calculate outward direction
    azimuth = calculate_outward_direction(point, coastline, uk_geom)

    # Find which country we're facing and the distance
    country, distance, hit_point = find_facing_country_and_distance(
        point, azimuth, all_countries
    )

    if country and country != 'United Kingdom':  # Exclude UK itself
        return {
            'point': point,
            'azimuth': azimuth,
            'country': country,
            'distance': distance,
            'hit_point': hit_point
        }
    return None


def check_view_valid(view, all_countries):
    """Check if a view's path doesn't intersect any land (except destination)."""
    if not path_intersects_land(view['point'], view['azimuth'], view['distance'],
                                  all_countries, view['country']):
        return view
    return None


def main():
    """Main execution function."""
    print("UK Longest Views - Data Generation")
    print("=" * 50)

    # Load data
    uk, all_countries, world = load_geodata()

    # Build spatial index for all countries (speeds up intersection checks)
    print("Building spatial index for countries...")
    _ = all_countries.sindex  # Force creation of spatial index

    # Get UK coastline points at 1km intervals for high accuracy
    uk_geom = uk.geometry.iloc[0]
    points, coastline = get_coastline_points(uk_geom, spacing_km=1.0)

    # Analyze each point in parallel
    num_cores = cpu_count()
    print(f"Analyzing coastline points using {num_cores} CPU cores...")

    # Create partial function with fixed parameters
    process_func = partial(process_single_point,
                          coastline=coastline,
                          uk_geom=uk_geom,
                          all_countries=all_countries)

    # Process in parallel
    with Pool(processes=num_cores) as pool:
        results = list(tqdm(
            pool.imap(process_func, points),
            total=len(points),
            desc="Processing coastline",
            unit="points"
        ))

    # Filter out None results
    views_data = [r for r in results if r is not None]

    # Filter out views where the great circle path intersects ANY land (also parallelized)
    print(f"\nFound {len(views_data)} potential views. Filtering out paths that cross land...")
    print(f"Checking all land masses along each path (excluding destination country)...")

    # Create partial function with all_countries
    validate_func = partial(check_view_valid, all_countries=all_countries)

    with Pool(processes=num_cores) as pool:
        valid_results = list(tqdm(
            pool.imap(validate_func, views_data),
            total=len(views_data),
            desc="Validating paths",
            unit="views"
        ))

    valid_views = [v for v in valid_results if v is not None]
    print(f"After filtering: {len(valid_views)} valid views remain")

    # Sort by distance and get top 5
    valid_views.sort(key=lambda x: x['distance'], reverse=True)
    top_5_views = valid_views[:5]

    # Print results
    print("\n" + "=" * 50)
    print("Top 5 Longest Views from UK Coastline:")
    print("=" * 50)
    for i, view in enumerate(top_5_views, 1):
        print(f"{i}. {view['country']}: {view['distance']:.0f} km")
        print(f"   From: ({view['point'].y:.4f}, {view['point'].x:.4f})")
        print(f"   Azimuth: {view['azimuth']:.1f}°")
        print()

    # Convert to JSON-serializable format
    geod = Geod(ellps='WGS84')
    json_data = {
        'views': []
    }

    for i, view in enumerate(top_5_views, 1):
        # Calculate endpoint
        end_lon, end_lat, _ = geod.fwd(
            view['point'].x, view['point'].y,
            view['azimuth'], view['distance'] * 1000
        )

        json_data['views'].append({
            'rank': i,
            'country': view['country'],
            'distance_km': float(view['distance']),
            'start': {
                'lon': float(view['point'].x),
                'lat': float(view['point'].y)
            },
            'end': {
                'lon': float(end_lon),
                'lat': float(end_lat)
            },
            'azimuth': float(view['azimuth'])
        })

    # Save to JSON
    output_file = 'longest_views_data.json'
    with open(output_file, 'w') as f:
        json.dump(json_data, f, indent=2)

    print(f"Data saved to {output_file}")
    print("You can now run visualization scripts without recomputing!")


if __name__ == '__main__':
    main()
