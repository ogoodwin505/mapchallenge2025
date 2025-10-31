"""
Plotly 3D Globe Visualization
Reads data from longest_views_data.json and creates an interactive 3D globe.
"""

import json
import plotly.graph_objects as go
import numpy as np
from pyproj import Geod


def create_great_circle_points(start_lon, start_lat, end_lon, end_lat, num_points=100):
    """
    Create points along a great circle route between two points.
    Returns lists of longitudes and latitudes.
    """
    geod = Geod(ellps='WGS84')

    # Get the total distance and azimuth
    azimuth, _, distance = geod.inv(start_lon, start_lat, end_lon, end_lat)

    # Create points at regular intervals
    distances = np.linspace(0, distance, num_points)
    lons = []
    lats = []

    for dist in distances:
        lon, lat, _ = geod.fwd(start_lon, start_lat, azimuth, dist)
        lons.append(lon)
        lats.append(lat)

    return lons, lats


def create_3d_globe(views_data):
    """Create an interactive 3D globe visualization with the longest views."""
    print("Creating 3D globe visualization...")

    # Create the figure
    fig = go.Figure()

    # Add Earth coastlines (using plotly's built-in)
    fig.add_trace(go.Scattergeo(
        lon=[0],
        lat=[0],
        mode='markers',
        marker=dict(size=0),
        showlegend=False
    ))

    # Colors for the 5 longest views
    colors = ['#E74C3C', '#3498DB', '#2ECC71', '#F39C12', '#9B59B6']
    names = ['1st Longest', '2nd Longest', '3rd Longest', '4th Longest', '5th Longest']

    # Add great circle routes and markers for each view
    for view in views_data['views']:
        i = view['rank'] - 1
        color = colors[i]
        country = view['country']
        distance = view['distance_km']
        start = view['start']
        end = view['end']

        # Create great circle arc
        gc_lons, gc_lats = create_great_circle_points(
            start['lon'], start['lat'], end['lon'], end['lat'], num_points=100
        )

        # Add the great circle arc
        fig.add_trace(go.Scattergeo(
            lon=gc_lons,
            lat=gc_lats,
            mode='lines',
            line=dict(width=2, color=color),
            name=f'{names[i]}: {country} ({distance:.0f} km)',
            showlegend=True
        ))

        # Add start point marker
        fig.add_trace(go.Scattergeo(
            lon=[start['lon']],
            lat=[start['lat']],
            mode='markers',
            marker=dict(
                size=10,
                color=color,
                line=dict(width=2, color='white')
            ),
            text=f'Start: UK Coast<br>To: {country}<br>Distance: {distance:.0f} km',
            hoverinfo='text',
            showlegend=False
        ))

        # Add end point marker
        fig.add_trace(go.Scattergeo(
            lon=[end['lon']],
            lat=[end['lat']],
            mode='markers',
            marker=dict(
                size=8,
                color=color,
                symbol='star',
                line=dict(width=1, color='white')
            ),
            text=f'{country}',
            hoverinfo='text',
            showlegend=False
        ))

    # Update layout for 3D globe
    fig.update_geos(
        projection_type="orthographic",
        showland=True,
        landcolor="rgb(243, 243, 243)",
        coastlinecolor="rgb(204, 204, 204)",
        showocean=True,
        oceancolor="rgb(230, 245, 255)",
        showcountries=True,
        countrycolor="rgb(204, 204, 204)",
        center=dict(lon=-3.5, lat=54.5),  # Center on UK
    )

    fig.update_layout(
        title=dict(
            text='<b>5 Longest Views from UK Coastline</b><br><sub>Interactive 3D Globe - Drag to rotate</sub>',
            x=0.5,
            xanchor='center',
            font=dict(size=20)
        ),
        height=800,
        margin=dict(l=0, r=0, t=80, b=0),
        showlegend=True,
        legend=dict(
            yanchor="top",
            y=0.99,
            xanchor="left",
            x=0.01,
            bgcolor="rgba(255, 255, 255, 0.8)"
        )
    )

    return fig


def main():
    """Main execution function."""
    print("Plotly 3D Globe Visualization")
    print("=" * 50)

    # Load data from JSON
    with open('longest_views_data.json', 'r') as f:
        views_data = json.load(f)

    print(f"Loaded {len(views_data['views'])} views from data file")

    # Create and save 3D globe
    fig = create_3d_globe(views_data)
    output_file = 'longest_views_plotly.html'
    fig.write_html(output_file)

    print(f"\n3D Globe saved to {output_file}")
    print("Open this file in a web browser to view the interactive 3D globe!")
    print("Tip: Drag the globe to rotate it and explore the views from different angles.")


if __name__ == '__main__':
    main()
