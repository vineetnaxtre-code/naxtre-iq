// Initialize map
var map = L.map('map').setView([22.5937, 78.9629], 5);

// Black and White (Grayscale) theme tile layer
L.tileLayer('https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png', {
    attribution: '&copy; OpenStreetMap &copy; CARTO'
}).addTo(map);

var childLayerGroup = L.layerGroup().addTo(map);
var parentLayerGroup = L.layerGroup().addTo(map);
var selectionLayerGroup = L.layerGroup().addTo(map);

// Global for selection
var selectedHex = null;

// Helper: Map Zoom Level to H3 Resolution
function getH3Res(zoom) {
    if (zoom <= 4) return { child: 3, parent: 1 };
    if (zoom <= 6) return { child: 5, parent: 3 };
    if (zoom <= 9) return { child: 6, parent: 4 };
    if (zoom <= 12) return { child: 7, parent: 5 };
    return { child: 8, parent: 6 };
}

// Global Function for Clicking Categories in Popup
window.loadDetails = function (category, h3Index, res) {
    let container = document.getElementById('popup-details-container');
    if (!container) return;

    container.innerHTML = `<div style="font-size:11px; color:#64748b; margin-top:8px; display:flex; align-items:center;">
        <span class="spinner" style="width:12px; height:12px; border:2px solid #e2e8f0; border-top-color:#4f46e5; border-radius:50%; display:inline-block; margin-right:6px; animation: spin 1s linear infinite;"></span>
        Loading details...
    </div>`;

    fetch(`/api/details/${category}/${h3Index}?res=${res}`)
        .then(res => res.json())
        .then(response => {
            let data = response.data;
            let html = `<div style="font-size:10px; color:#94a3b8; margin-top:12px; margin-bottom:4px; border-top:1px solid #f1f5f9; padding-top:8px; text-transform:uppercase;">${category}s</div>`;

            if (Array.isArray(data) && data.length > 0) {
                html += `<ul style="max-height:80px; overflow:auto; padding-left:15px; margin:0; font-size:11px; line-height:1.5; color:#334155;">`;
                data.forEach(item => {
                    html += `<li style="margin-bottom:2px;">${item}</li>`;
                });
                html += `</ul>`;
            } else {
                html += `<div style="font-size:11px; color:#64748b;">No ${category} data found.</div>`;
            }
            container.innerHTML = html;
        })
        .catch(err => {
            container.innerHTML = `<div style="font-size:11px; color:#ef4444;">Failed to load data.</div>`;
        });
};

function setupPopup(feature, layer) {
    layer.on('click', function (e) {
        L.DomEvent.stopPropagation(e);

        // Selection Highlight (The "Square" on the hexagon)
        selectionLayerGroup.clearLayers();
        let bounds = layer.getBounds();
        L.rectangle(bounds, {
            color: "#2563eb", // Strong blue border
            weight: 3,
            fillColor: "#3b82f6", // Light blue fill
            fillOpacity: 0.2,
            dashArray: "8, 6"
        }).addTo(selectionLayerGroup);

        let p = feature.properties;
        let h3Index = p.h3_index;
        let h3Res = p.h3_res || getH3Res(map.getZoom()).child;

        let popupContent = `
            <div style="padding:4px; font-family:'Inter', sans-serif; min-width:220px;">
                <div style="font-size:10px; color:#94a3b8; margin-bottom:2px;">HEX INDEX</div>
                <div style="font-weight:600; color:#1e293b; margin-bottom:12px; font-family:monospace; border-bottom:1px solid #f1f5f9; padding-bottom:8px;">${h3Index}</div>
                
                <div style="display:grid; grid-template-columns: 1fr 1fr; gap:12px; margin-bottom:4px;">
                    <div>
                        <a href="javascript:void(0)" onclick="loadDetails('company', '${h3Index}', ${h3Res})" style="font-size:9px; color:#6366f1; text-transform:uppercase; text-decoration:none; font-weight:600;">Store ↗</a>
                        <div style="font-size:16px; font-weight:700; color:#1e293b;">${p.company || 0}</div>
                    </div>
                    <div>
                        <a href="javascript:void(0)" onclick="loadDetails('airport', '${h3Index}', ${h3Res})" style="font-size:9px; color:#6366f1; text-transform:uppercase; text-decoration:none; font-weight:600;">Airport ↗</a>
                        <div style="font-size:16px; font-weight:700; color:#1e293b;">${p.airport > 0 ? 'YES' : 'NO'}</div>
                    </div>
                    <div>
                        <a href="javascript:void(0)" onclick="loadDetails('population', '${h3Index}', ${h3Res})" style="font-size:9px; color:#6366f1; text-transform:uppercase; text-decoration:none; font-weight:600;">Pop ↗</a>
                        <div style="font-size:16px; font-weight:700; color:#1e293b;">${p.population || 0}</div>
                    </div>
                    <div>
                        <a href="javascript:void(0)" onclick="loadDetails('economy', '${h3Index}', ${h3Res})" style="font-size:9px; color:#6366f1; text-transform:uppercase; text-decoration:none; font-weight:600;">Econ ↗</a>
                        <div style="font-size:16px; font-weight:700; color:#1e293b;">${p.economy || 0}</div>
                    </div>
                </div>

                <div id="popup-details-container">
                    <div style="font-size:10px; color:#94a3b8; mt:8px; font-style:italic;">Click a category for details</div>
                </div>
            </div>
        `;

        L.popup().setLatLng(e.latlng).setContent(popupContent).openOn(map);
    });
}

function updateGridByViewport() {
    let zoom = map.getZoom();
    let resConfig = getH3Res(zoom);
    let bounds = map.getBounds();
    let sw = bounds.getSouthWest();
    let ne = bounds.getNorthEast();

    const baseParams = `sw_lat=${sw.lat}&sw_lng=${sw.lng}&ne_lat=${ne.lat}&ne_lng=${ne.lng}`;

    // Update Detailed Layer
    const isMaxZoom = zoom > 12;
    fetch(`/api/grid-by-bounds?${baseParams}&res=${resConfig.child}`)
        .then(res => res.json())
        .then(data => {
            childLayerGroup.clearLayers();
            L.geoJSON(data, {
                filter: function (feature) {
                    let count = feature.properties.company || 0;
                    return count > 0 || zoom > 10;
                },
                style: function (feature) {
                    let count = feature.properties.company || 0;
                    return {
                        color: count > 0 ? "#6366f1" : "#cbd5e1",
                        weight: isMaxZoom ? 1.2 : 0.8,
                        fillColor: count > 0 ? "#6366f1" : "transparent",
                        fillOpacity: count > 0 ? 0.3 : 0,
                        interactive: isMaxZoom // Selectable only at max zoom
                    };
                },
                onEachFeature: isMaxZoom ? setupPopup : null
            }).addTo(childLayerGroup);
        });

    // Update Parent Layer
    fetch(`/api/grid-by-bounds?${baseParams}&res=${resConfig.parent}`)
        .then(res => res.json())
        .then(data => {
            parentLayerGroup.clearLayers();
            L.geoJSON(data, {
                style: {
                    color: "#ef4444", // Red outer grid color
                    weight: 1.5,
                    fillOpacity: 0.01, // Invisible fill makes the ENTIRE hexagon clickable!
                    fillColor: "#ef4444",
                    interactive: true
                },
                onEachFeature: setupPopup
            }).addTo(parentLayerGroup);
            parentLayerGroup.bringToFront();
            selectionLayerGroup.bringToFront();
        });
}

let updateTimeout;
map.on('moveend', function () {
    clearTimeout(updateTimeout);
    updateTimeout = setTimeout(updateGridByViewport, 300);
});

updateGridByViewport();
