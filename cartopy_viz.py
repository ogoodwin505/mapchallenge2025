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
        facecolor='#0d1117',
        edgecolor='#58a6ff',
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
                color='#98c1d9',
                fontfamily='monospace',
                zorder=21)

        # Value
        ax.text(info_x + 0.01, y_pos - 0.018,
                value,
                transform=ax.transAxes,
                fontsize=10,
                color='#f8f9fa',
                fontfamily='monospace',
                zorder=21)

        y_pos -= 0.042

    t0 = time.time()
    plt.savefig("cartopytest.png", dpi=150, facecolor='#0a1628')
    print(f"⏱️  Save figure: {time.time() - t0:.2f}s")

    print(f"\n🏁 TOTAL TIME: {time.time() - start_time:.2f}s")


if __name__ == '__main__':
    main()