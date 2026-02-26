// Initialize map
var map = L.map('map').setView([22.5937, 78.9629], 5);

// Black and White (Grayscale) theme tile layer
L.tileLayer('https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png', {
    attribution: '&copy; OpenStreetMap &copy; CARTO'
}).addTo(map);

var districtsLayer = L.geoJSON(null, {
    style: {
        color: "#94a3b8",
        weight: 1,
        fillColor: "#6366f1",
        fillOpacity: 0.05
    },
    onEachFeature: function (feature, layer) {
        let props = feature.properties;
        let name = props.district || props.DISTRICT || 'Unknown District';

        let popupContent = `
            <div style="padding:5px; font-family:'Inter', sans-serif;">
                <div style="font-size:10px; color:#94a3b8; text-transform:uppercase;">District</div>
                <div style="font-weight:600; color:#1e293b; margin-bottom:8px; font-size:1.1rem;">${name}</div>
                <hr style="border:0; border-top:1px solid #eee; margin:8px 0;">
                <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px;">
                    <div>
                        <div style="font-size:9px; color:#6366f1; text-transform:uppercase; font-weight:600;">Companies</div>
                        <div style="font-size:14px; font-weight:700; color:#1e293b;">${props.company || 0}</div>
                    </div>
                    <div>
                        <div style="font-size:9px; color:#6366f1; text-transform:uppercase; font-weight:600;">Population</div>
                        <div style="font-size:14px; font-weight:700; color:#1e293b;">${props.population || 'N/A'}</div>
                    </div>
                </div>
            </div>
        `;
        layer.bindPopup(popupContent);

        layer.on({
            mouseover: function (e) {
                var l = e.target;
                l.setStyle({
                    weight: 2,
                    color: '#6366f1',
                    fillOpacity: 0.2
                });
                l.bringToFront();
            },
            mouseout: function (e) {
                districtsLayer.resetStyle(e.target);
            }
        });
    }
}).addTo(map);

// Load Districts GeoJSON
fetch('/api/districts-geojson')
    .then(res => res.json())
    .then(data => {
        districtsLayer.addData(data);
        document.getElementById('loading-overlay').style.display = 'none';
    })
    .catch(err => {
        console.error("Error loading districts:", err);
        document.getElementById('loading-overlay').innerHTML = `<p style="color:#ef4444;">Failed to load districts. Please refresh.</p>`;
    });
