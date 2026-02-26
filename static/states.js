// Initialize map
var map = L.map('map').setView([22.5937, 78.9629], 5);

// Black and White (Grayscale) theme tile layer
L.tileLayer('https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png', {
    attribution: '&copy; OpenStreetMap &copy; CARTO'
}).addTo(map);

var statesLayer = L.geoJSON(null, {
    style: {
        color: "#6366f1",
        weight: 2,
        fillColor: "#6366f1",
        fillOpacity: 0.1
    },
    onEachFeature: function (feature, layer) {
        let props = feature.properties;
        let popupContent = `
            <div style="padding:5px; font-family:'Inter', sans-serif;">
                <div style="font-size:10px; color:#94a3b8; text-transform:uppercase;">State</div>
                <div style="font-weight:600; color:#1e293b; margin-bottom:8px; font-size:1.1rem;">${props.ST_NM || props.state_name || 'Unknown'}</div>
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
                    weight: 3,
                    color: '#ffffff',
                    fillOpacity: 0.3
                });
                l.bringToFront();
            },
            mouseout: function (e) {
                statesLayer.resetStyle(e.target);
            }
        });
    }
}).addTo(map);

// Load States GeoJSON
fetch('/api/states-geojson')
    .then(res => res.json())
    .then(data => {
        statesLayer.addData(data);
    })
    .catch(err => console.error("Error loading states:", err));
