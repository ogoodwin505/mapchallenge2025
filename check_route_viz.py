"""
Simple interactive map to verify the longest route calculation
Shows the UK coastline used for sampling and the longest view route
"""

import folium
from folium import plugins
import geopandas as gpd
import json
import numpy as np
from pyproj import Geod
from pathlib import Path


def create_great_circle_points(start_lon, start_lat, end_lon, end_lat, num_points=100):
    """Create points along a great circle route."""
    geod = Geod(ellps='WGS84')
    azimuth, _, distance = geod.inv(start_lon, start_lat, end_lon, end_lat)

    distances = np.linspace(0, distance, num_points)
    points = []

    for dist in distances:
        lon, lat, _ = geod.fwd(start_lon, start_lat, azimuth, dist)
        points.append([lat, lon])

    return points


def main():
    # Load longest view data
    with open('longest_view_result.json', 'r') as f:
        views_data = json.load(f)
    longest = views_data['longest_view']

    # Load Natural Earth 10m coastline (all countries)
    data_dir = Path('data')
    countries = gpd.read_file(str(data_dir / 'ne_10m_admin_0_countries.shp'))

    # Create map centered on route midpoint
    mid_lat = (longest['start']['lat'] + longest['end']['lat']) / 2
    mid_lon = (longest['start']['lon'] + longest['end']['lon']) / 2

    m = folium.Map(
        location=[mid_lat, mid_lon],
        zoom_start=2,
        tiles='CartoDB positron',
        attr='CartoDB'
    )

    # Add Natural Earth 10m coastline (whole world, black outlines)
    folium.GeoJson(
        countries,
        style_function=lambda x: {
            'fillColor': 'none',
            'fillOpacity': 0,
            'color': 'black',
            'weight': 1,
            'opacity': 0.8
        },
        name='Natural Earth 10m Coastline'
    ).add_to(m)

    # Add start point
    folium.Marker(
        location=[longest['start']['lat'], longest['start']['lon']],
        popup=f"<b>START</b><br>Lon: {longest['start']['lon']:.4f}<br>Lat: {longest['start']['lat']:.4f}",
        tooltip='Start Point',
        icon=folium.Icon(color='green', icon='play')
    ).add_to(m)

    # Add end point
    folium.Marker(
        location=[longest['end']['lat'], longest['end']['lon']],
        popup=f"<b>END: {longest['country']}</b><br>Lon: {longest['end']['lon']:.4f}<br>Lat: {longest['end']['lat']:.4f}<br>Distance: {longest['distance_km']:.0f} km",
        tooltip=f"End Point: {longest['country']}",
        icon=folium.Icon(color='red', icon='stop')
    ).add_to(m)

    # Add great circle route for longest view
    gc_points = create_great_circle_points(
        longest['start']['lon'], longest['start']['lat'],
        longest['end']['lon'], longest['end']['lat'],
        num_points=200
    )

    folium.PolyLine(
        gc_points,
        color='red',
        weight=4,
        opacity=0.9,
        popup=f"#1 Longest View: {longest['distance_km']:.0f} km to {longest['country']}"
    ).add_to(m)

    # Add top 10 views
    colors = ['red', 'orangered', 'darkorange', 'orange', 'gold', 'yellow', 'greenyellow', 'lightgreen', 'lightblue', 'lightsteelblue']
    top_10 = views_data.get('top_10_for_reference', [])

    for i, view in enumerate(top_10):
        # Calculate end point for this view
        geod = Geod(ellps='WGS84')
        end_lon, end_lat, _ = geod.fwd(
            view['start']['lon'], view['start']['lat'],
            view['azimuth'], view['distance_km'] * 1000
        )

        # Add start marker for top 10
        folium.CircleMarker(
            location=[view['start']['lat'], view['start']['lon']],
            radius=5 if i == 0 else 3,
            popup=f"<b>#{i+1}</b><br>Distance: {view['distance_km']:.0f} km<br>To: {view['country']}<br>Lat: {view['start']['lat']:.4f}<br>Lon: {view['start']['lon']:.4f}",
            tooltip=f"#{i+1}: {view['distance_km']:.0f} km",
            color=colors[i],
            fill=True,
            fillColor=colors[i],
            fillOpacity=0.8
        ).add_to(m)

        # Add route line for top 10
        gc_points_view = create_great_circle_points(
            view['start']['lon'], view['start']['lat'],
            end_lon, end_lat,
            num_points=200
        )

        folium.PolyLine(
            gc_points_view,
            color=colors[i],
            weight=3 if i == 0 else 2,
            opacity=0.7 if i == 0 else 0.4,
            popup=f"#{i+1}: {view['distance_km']:.0f} km to {view['country']}"
        ).add_to(m)

    # Add layer control
    folium.LayerControl().add_to(m)

    # Add scale bar
    plugins.MeasureControl(
        position='bottomleft',
        primary_length_unit='kilometers',
        secondary_length_unit='miles',
        primary_area_unit='sqkilometers',
        secondary_area_unit='sqmiles'
    ).add_to(m)

    # Save map
    output_file = 'check_route.html'
    m.save(output_file)
    print(f"✓ Interactive map saved to {output_file}")
    print(f"  Route: {longest['distance_km']:.0f} km to {longest['country']}")
    print(f"  Start: {longest['start']['lat']:.4f}°N, {longest['start']['lon']:.4f}°E")
    print(f"  End: {longest['end']['lat']:.4f}°N, {longest['end']['lon']:.4f}°E")
    print(f"  Azimuth: {longest['azimuth']:.1f}°")


if __name__ == '__main__':
    main()
