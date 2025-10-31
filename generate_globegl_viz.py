"""
Generate Globe.GL visualization with embedded data
This avoids CORS issues when opening locally
"""

import json

# Read the data
with open('longest_views_data.json', 'r') as f:
    data = json.load(f)

# Create HTML with embedded data
html_content = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>UK Longest Views - Globe.GL</title>
    <style>
        body {
            margin: 0;
            font-family: Arial, sans-serif;
            overflow: hidden;
            background: #000;
        }

        #globeViz {
            width: 100vw;
            height: 100vh;
        }

        #info {
            position: absolute;
            top: 20px;
            left: 20px;
            background: rgba(0, 0, 0, 0.8);
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.3);
            max-width: 300px;
            z-index: 100;
            color: white;
            backdrop-filter: blur(10px);
        }

        #info h2 {
            margin: 0 0 15px 0;
            font-size: 18px;
            color: #fff;
            border-bottom: 2px solid rgba(255,255,255,0.2);
            padding-bottom: 10px;
        }

        .view-item {
            margin: 8px 0;
            padding: 10px;
            border-left: 4px solid;
            background: rgba(255, 255, 255, 0.1);
            font-size: 13px;
            border-radius: 4px;
            cursor: pointer;
            transition: all 0.3s;
        }

        .view-item:hover {
            background: rgba(255, 255, 255, 0.2);
            transform: translateX(5px);
        }

        .view-item .country {
            font-weight: bold;
            color: #fff;
        }

        .view-item .distance {
            color: #ccc;
            font-size: 12px;
            margin-top: 4px;
        }

        .view-1 { border-left-color: #E74C3C; }
        .view-2 { border-left-color: #3498DB; }
        .view-3 { border-left-color: #2ECC71; }
        .view-4 { border-left-color: #F39C12; }
        .view-5 { border-left-color: #9B59B6; }

        #loading {
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            font-size: 24px;
            color: white;
            z-index: 1000;
            text-align: center;
        }

        #controls {
            position: absolute;
            bottom: 20px;
            left: 20px;
            background: rgba(0, 0, 0, 0.8);
            padding: 15px;
            border-radius: 8px;
            color: white;
            font-size: 12px;
            backdrop-filter: blur(10px);
            z-index: 100;
        }

        #controls button {
            background: rgba(255, 255, 255, 0.2);
            border: 1px solid rgba(255, 255, 255, 0.3);
            color: white;
            padding: 8px 15px;
            margin: 5px;
            border-radius: 4px;
            cursor: pointer;
            transition: all 0.3s;
        }

        #controls button:hover {
            background: rgba(255, 255, 255, 0.3);
        }
    </style>
</head>
<body>
    <div id="loading">
        <div>Loading 3D Globe...</div>
        <div style="font-size: 14px; margin-top: 10px; opacity: 0.7;">This may take a moment</div>
    </div>
    <div id="info">
        <h2>🌍 5 Longest Views from UK Coast</h2>
        <div id="viewsList"></div>
    </div>
    <div id="controls">
        <div style="margin-bottom: 8px;">🎮 Controls:</div>
        <button onclick="toggleRotation()">⏯️ Toggle Rotation</button>
        <button onclick="resetView()">🎯 Reset View</button>
    </div>
    <div id="globeViz"></div>

    <script src="https://unpkg.com/globe.gl"></script>
    <script>
        // Embedded data
        const data = """ + json.dumps(data, indent=2) + """;

        // Colors for each view
        const colors = ['#E74C3C', '#3498DB', '#2ECC71', '#F39C12', '#9B59B6'];

        let globe;
        let autoRotate = false;

        function initGlobe() {
            console.log('Initializing globe with data:', data);
            document.getElementById('loading').style.display = 'none';

            // Create the globe with clean political map texture
            const globeContainer = document.getElementById('globeViz');
            globe = Globe()(globeContainer)
                .globeImageUrl('https://raw.githubusercontent.com/vasturiano/three-globe/master/example/img/earth-day.jpg')
                .backgroundColor('#000011')
                .showAtmosphere(true)
                .atmosphereColor('#4a90e2')
                .atmosphereAltitude(0.25)
                .width(window.innerWidth)
                .height(window.innerHeight);

            // Set high resolution for retina/high DPI displays
            globe.renderer().setPixelRatio(window.devicePixelRatio);

            // Prepare arcs data
            const arcsData = data.views.map(view => ({
                startLat: view.start.lat,
                startLng: view.start.lon,
                endLat: view.end.lat,
                endLng: view.end.lon,
                color: colors[view.rank - 1],
                country: view.country,
                distance: view.distance_km,
                rank: view.rank
            }));

            console.log('Arcs data:', arcsData);

            // Add arcs (great circle routes)
            globe
                .arcsData(arcsData)
                .arcColor('color')
                .arcStroke(0.5)
                .arcDashLength(1)
                .arcDashGap(0)
                .arcDashAnimateTime(0)
                .arcAltitude(0.3)
                .arcLabel(d => `<div style="background: rgba(0,0,0,0.9); color: white; padding: 10px; border-radius: 6px; border-left: 4px solid ${d.color};">
                    <b>#${d.rank}: ${d.country}</b><br>
                    Distance: ${Math.round(d.distance)} km
                </div>`);

            // Prepare points data (start and end markers)
            const pointsData = [];
            data.views.forEach(view => {
                // Start point (UK coast)
                pointsData.push({
                    lat: view.start.lat,
                    lng: view.start.lon,
                    size: 1.2,
                    color: colors[view.rank - 1],
                    label: `<div style="background: rgba(0,0,0,0.9); color: white; padding: 10px; border-radius: 6px;">
                        <b>UK Coast</b><br>
                        View to: ${view.country}<br>
                        Distance: ${Math.round(view.distance)} km
                    </div>`
                });

                // End point (destination)
                pointsData.push({
                    lat: view.end.lat,
                    lng: view.end.lon,
                    size: 0.8,
                    color: colors[view.rank - 1],
                    label: `<div style="background: rgba(0,0,0,0.9); color: white; padding: 10px; border-radius: 6px;">
                        <b>${view.country}</b><br>
                        ${Math.round(view.distance)} km from UK
                    </div>`
                });
            });

            console.log('Points data:', pointsData);

            // Add points
            globe
                .pointsData(pointsData)
                .pointColor('color')
                .pointAltitude(0.01)
                .pointRadius('size')
                .pointLabel('label');

            // Populate info panel
            const viewsList = document.getElementById('viewsList');
            data.views.forEach(view => {
                const div = document.createElement('div');
                div.className = `view-item view-${view.rank}`;
                div.innerHTML = `
                    <div class="country">${view.rank}. ${view.country}</div>
                    <div class="distance">${Math.round(view.distance)} km</div>
                `;
                div.onclick = () => focusOnView(view);
                viewsList.appendChild(div);
            });

            // Set initial viewing angle (focus on UK)
            globe.pointOfView({
                lat: 54.5,
                lng: -3.5,
                altitude: 2.5
            }, 1000);

            // Handle window resize
            window.addEventListener('resize', () => {
                globe.width(window.innerWidth);
                globe.height(window.innerHeight);
            });

            // Auto-rotate disabled by default
            globe.controls().autoRotate = false;
            globe.controls().autoRotateSpeed = 0.3;

            console.log('Globe initialized successfully!');
        }

        function focusOnView(view) {
            // Calculate midpoint between start and end
            const midLat = (view.start.lat + view.end.lat) / 2;
            const midLng = (view.start.lon + view.end.lon) / 2;

            globe.pointOfView({
                lat: midLat,
                lng: midLng,
                altitude: 2.0
            }, 1000);
        }

        function toggleRotation() {
            autoRotate = !autoRotate;
            globe.controls().autoRotate = autoRotate;
        }

        function resetView() {
            globe.pointOfView({
                lat: 54.5,
                lng: -3.5,
                altitude: 2.5
            }, 1000);
        }

        // Initialize when page loads
        window.addEventListener('load', () => {
            console.log('Page loaded, initializing globe...');
            setTimeout(initGlobe, 100);
        });
    </script>
</body>
</html>
"""

# Write the HTML file
with open('visualize_globegl.html', 'w') as f:
    f.write(html_content)

print("Globe.GL visualization generated!")
print("Open visualize_globegl.html in your browser")
