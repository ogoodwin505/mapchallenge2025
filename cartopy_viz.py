import matplotlib.pyplot as plt
import cartopy.crs as ccrs
import cartopy.feature as cfeature
import rasterio
import numpy as np
from pathlib import Path
import json
from pyproj import Geod
from matplotlib.patches import FancyBboxPatch
import time
import geopandas as gpd


def create_great_circle_points(start_lon, start_lat, end_lon, end_lat, num_points=500):
    """Create points along a great circle route."""
    geod = Geod(ellps='WGS84')
    azimuth, _, distance = geod.inv(start_lon, start_lat, end_lon, end_lat)

    distances = np.linspace(0, distance, num_points)
    lons, lats = [], []

    for dist in distances:
        lon, lat, _ = geod.fwd(start_lon, start_lat, azimuth, dist)
        lons.append(lon)
        lats.append(lat)

    return lons, lats


def main():
    start_time = time.time()

    # Flag to enable/disable raster rendering (slow!)
    RENDER_RASTER = True

    # Load longest view data
    t0 = time.time()
    with open('longest_view_result.json', 'r') as f:
        views_data = json.load(f)
    longest = views_data['longest_view']
    print(f"⏱️  Load JSON: {time.time() - t0:.2f}s")

    t0 = time.time()
    fig = plt.figure(figsize=(10, 5))
    ax = fig.add_subplot(1, 1, 1, projection=ccrs.Robinson())
    ax.set_global()
    data_crs = ccrs.PlateCarree()
    print(f"⏱️  Create figure/axes: {time.time() - t0:.2f}s")

    # Load and display raster basemap
    if RENDER_RASTER:
        raster_path = Path('data/HYP_HR_SR_OB_DR.tif')
        if raster_path.exists():
            t0 = time.time()
            print("Loading raster basemap...")
            raster = rasterio.open(str(raster_path))
            raster_data = raster.read()
            print(f"⏱️  Load raster file: {time.time() - t0:.2f}s")

            t0 = time.time()
            extent = [-180, 180, -90, 90]
            ax.imshow(np.moveaxis(raster_data, 0, -1),
                     extent=extent,
                     transform=ccrs.PlateCarree(),
                     origin='upper',
                     zorder=1)
            raster.close()
            print(f"⏱️  Render raster: {time.time() - t0:.2f}s")
        else:
            ax.stock_img()
    else:
        print("⏭️  Skipping raster rendering (RENDER_RASTER=False)")
        ax.stock_img()

    # Add cartopy features
    t0 = time.time()
    ax.add_feature(cfeature.OCEAN)
    ax.add_feature(cfeature.LAND.with_scale('10m'))
    ax.add_feature(cfeature.COASTLINE.with_scale('10m'), linewidth=0.3)
    ax.add_feature(cfeature.BORDERS.with_scale('50m'), linestyle=':', linewidth=0.3)
    print(f"⏱️  Add features: {time.time() - t0:.2f}s")

    # Plot the great circle arc (the view line) - THINNER
    gc_lons, gc_lats = create_great_circle_points(
        longest['start']['lon'], longest['start']['lat'],
        longest['end']['lon'], longest['end']['lat'],
        num_points=500
    )

    # Add outer glow effect (thinner)
    ax.plot(gc_lons, gc_lats,
            color='#ff006e',
            linewidth=6,
            alpha=0.15,
            transform=data_crs,
            zorder=8,
            solid_capstyle='round')

    # Add middle glow (thinner)
    ax.plot(gc_lons, gc_lats,
            color='#ff006e',
            linewidth=3,
            alpha=0.35,
            transform=data_crs,
            zorder=9,
            solid_capstyle='round')

    # Plot the main arc line (thinner)
    ax.plot(gc_lons, gc_lats,
            color='#ff006e',
            linewidth=1.5,
            alpha=1.0,
            transform=data_crs,
            zorder=10,
            solid_capstyle='round')

    # Add info box (adjusted position to avoid clipping)
    info_x, info_y = 0.03, 0.05
    info_width, info_height = 0.20, 0.18

    info_box = FancyBboxPatch(
        (info_x, info_y),
        info_width, info_height,
        boxstyle="round,pad=0.01",
        transform=ax.transAxes,
        facecolor='white',
        edgecolor='#2c5282',
        linewidth=2,
        alpha=0.95,
        zorder=20
    )
    ax.add_patch(info_box)

    # Info text (better formatting)
    info_lines = [
        ('ORIGIN', f'{abs(longest["start"]["lon"]):.2f}°W, {longest["start"]["lat"]:.2f}°N'),
        ('AZIMUTH', f'{longest["azimuth"]:.1f}°'),
        ('DISTANCE', f'{longest["distance_km"]:.0f} km'),
        ('DESTINATION', longest["country"]),
    ]

    y_pos = info_y + info_height - 0.03
    for label, value in info_lines:
        # Label
        ax.text(info_x + 0.01, y_pos,
                f'{label}:',
                transform=ax.transAxes,
                fontsize=9,
                fontweight='bold',
                color='#2c5282',
                fontfamily='monospace',
                zorder=21)

        # Value
        ax.text(info_x + 0.01, y_pos - 0.018,
                value,
                transform=ax.transAxes,
                fontsize=10,
                color='#1a202c',
                fontfamily='monospace',
                zorder=21)

        y_pos -= 0.042

    # Add inset for start point (England)
    t0 = time.time()
    # Use Lambert Conformal Conic centered on the UK for better local representation
    uk_proj = ccrs.LambertConformal(
        central_longitude=longest['start']['lon'],
        central_latitude=longest['start']['lat'],
        standard_parallels=(50, 55)
    )
    inset_start = fig.add_axes([0.72, 0.68, 0.25, 0.25], projection=uk_proj)
    inset_start.set_extent([
        longest['start']['lon'] - 2, longest['start']['lon'] + 2,
        longest['start']['lat'] - 1.5, longest['start']['lat'] + 1.5
    ], crs=ccrs.PlateCarree())

    inset_start.add_feature(cfeature.LAND.with_scale('10m'), facecolor='#e8f4ea', edgecolor='#333333', linewidth=0.3)
    inset_start.add_feature(cfeature.OCEAN, facecolor='#d4e9f7')
    inset_start.add_feature(cfeature.COASTLINE.with_scale('10m'), linewidth=0.6, edgecolor='#555555')
    inset_start.add_feature(cfeature.BORDERS.with_scale('10m'), linestyle=':', linewidth=0.4, edgecolor='#666666')

    # Load Natural Earth populated places for labels
    try:
        places = gpd.read_file('ne_10m_populated_places_simple.shp')
        # Filter places within the inset extent
        places_in_view = places.cx[
            longest['start']['lon'] - 2:longest['start']['lon'] + 2,
            longest['start']['lat'] - 1.5:longest['start']['lat'] + 1.5
        ]
        # Sort by population and show top cities
        if 'pop_max' in places_in_view.columns:
            places_in_view = places_in_view.sort_values('pop_max', ascending=False).head(5)

        for idx, place in places_in_view.iterrows():
            if place.geometry:
                inset_start.text(place.geometry.x, place.geometry.y + 0.1, place['name'],
                                fontsize=7, transform=ccrs.PlateCarree(),
                                ha='center', va='bottom', color='#1a202c',
                                fontweight='bold',
                                bbox=dict(boxstyle='round,pad=0.2', facecolor='white',
                                         edgecolor='#cbd5e0', alpha=0.8, linewidth=0.5))
    except Exception as e:
        print(f"Could not load place names for start inset: {e}")

    # Mark start point
    inset_start.plot(longest['start']['lon'], longest['start']['lat'],
                     marker='o', markersize=8, color='#2d7a3e',
                     markeredgecolor='white', markeredgewidth=1.5,
                     transform=ccrs.PlateCarree(), zorder=10)

    # Label
    inset_start.text(0.5, 0.95, 'START POINT', transform=inset_start.transAxes,
                     ha='center', fontsize=8, fontweight='bold', color='#2d7a3e',
                     bbox=dict(boxstyle='round,pad=0.3', facecolor='white',
                              edgecolor='#2d7a3e', linewidth=1.5))

    # Add inset for end point (Antarctica)
    # Use Antarctic Polar Stereographic for Antarctica
    antarctic_proj = ccrs.SouthPolarStereo(central_longitude=longest['end']['lon'])
    inset_end = fig.add_axes([0.72, 0.05, 0.25, 0.25], projection=antarctic_proj)
    inset_end.set_extent([
        longest['end']['lon'] - 8, longest['end']['lon'] + 8,
        longest['end']['lat'] - 3, longest['end']['lat'] + 3
    ], crs=ccrs.PlateCarree())

    inset_end.add_feature(cfeature.LAND.with_scale('10m'), facecolor='#e8f4ea', edgecolor='#333333', linewidth=0.3)
    inset_end.add_feature(cfeature.OCEAN, facecolor='#d4e9f7')
    inset_end.add_feature(cfeature.COASTLINE.with_scale('10m'), linewidth=0.6, edgecolor='#555555')
    inset_end.add_feature(cfeature.BORDERS.with_scale('10m'), linestyle=':', linewidth=0.4, edgecolor='#666666')

    # Load Natural Earth populated places for labels
    try:
        places = gpd.read_file('ne_10m_populated_places_simple.shp')
        # Filter places within the inset extent
        places_in_view = places.cx[
            longest['end']['lon'] - 3:longest['end']['lon'] + 3,
            longest['end']['lat'] - 2:longest['end']['lat'] + 2
        ]
        # Sort by population and show top cities
        if 'pop_max' in places_in_view.columns:
            places_in_view = places_in_view.sort_values('pop_max', ascending=False).head(5)

        for idx, place in places_in_view.iterrows():
            if place.geometry:
                inset_end.text(place.geometry.x, place.geometry.y + 0.1, place['name'],
                              fontsize=7, transform=ccrs.PlateCarree(),
                              ha='center', va='bottom', color='#1a202c',
                              fontweight='bold',
                              bbox=dict(boxstyle='round,pad=0.2', facecolor='white',
                                       edgecolor='#cbd5e0', alpha=0.8, linewidth=0.5))
    except Exception as e:
        print(f"Could not load place names for end inset: {e}")

    # Mark end point
    inset_end.plot(longest['end']['lon'], longest['end']['lat'],
                   marker='o', markersize=8, color='#c53030',
                   markeredgecolor='white', markeredgewidth=1.5,
                   transform=ccrs.PlateCarree(), zorder=10)

    # Label
    inset_end.text(0.5, 0.95, 'END POINT', transform=inset_end.transAxes,
                   ha='center', fontsize=8, fontweight='bold', color='#c53030',
                   bbox=dict(boxstyle='round,pad=0.3', facecolor='white',
                            edgecolor='#c53030', linewidth=1.5))

    print(f"⏱️  Create insets: {time.time() - t0:.2f}s")

    # Add title and subtitle
    fig.text(0.5, 0.96, 'A long swim?',
             ha='center', fontsize=20, fontweight='bold', color='#1a202c')

    fig.text(0.5, 0.92,
             f'Great circle from Wales to Antarctica: {longest["distance_km"]:.0f} km, crossing no land',
             ha='center', fontsize=11, color='#4a5568', style='italic')

    # Add attribution at bottom
    fig.text(0.5, 0.02,
             'Made with Natural Earth 1:10m scale data (vector coastlines and raster relief)',
             ha='center', fontsize=7, color='#718096')

    t0 = time.time()
    plt.savefig("cartopy_viz.png", dpi=150, facecolor='white', bbox_inches='tight')
    print(f"⏱️  Save figure: {time.time() - t0:.2f}s")

    print(f"\n🏁 TOTAL TIME: {time.time() - start_time:.2f}s")


if __name__ == '__main__':
    main()