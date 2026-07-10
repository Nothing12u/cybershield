import React, { useEffect, useRef } from 'react';
import { Globe, MapPin } from 'lucide-react';

export default function ThreatMap({ alerts }) {
  const mapRef = useRef(null);
  const mapInstanceRef = useRef(null);
  const markersRef = useRef({});

  useEffect(() => {
    // Check if Leaflet is loaded and ref is ready
    if (!window.L || !mapRef.current) return;

    // Clean up previous instance
    if (mapInstanceRef.current) {
      mapInstanceRef.current.remove();
      mapInstanceRef.current = null;
      markersRef.current = {};
    }

    const L = window.L;

    // Initialize Leaflet map with dark theme
    const map = L.map(mapRef.current, {
      zoomControl: true,
      attributionControl: false
    }).setView([37.7749, -122.4194], 3); // Default global view

    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
      maxZoom: 18
    }).addTo(map);

    mapInstanceRef.current = map;

    return () => {
      if (mapInstanceRef.current) {
        mapInstanceRef.current.remove();
        mapInstanceRef.current = null;
        markersRef.current = {};
      }
    };
  }, []);

  // Update/Plot alerts on map
  useEffect(() => {
    const map = mapInstanceRef.current;
    if (!map || !window.L || alerts.length === 0) return;

    const L = window.L;

    // Get the latest alert that has coordinates
    const geolocatedAlerts = alerts.filter(a => a.latitude && a.longitude);
    if (geolocatedAlerts.length === 0) return;

    // Add markers for geolocated alerts
    geolocatedAlerts.forEach(alert => {
      const eventId = alert['transaction_id/event_id'] || alert.event_id;
      
      // If marker already exists, don't duplicate
      if (markersRef.current[eventId]) return;

      const isCritical = alert.risk_level === 'Critical';
      const color = isCritical ? '#ef4444' : '#f97316';
      
      // Plot circle marker
      const marker = L.circleMarker([alert.latitude, alert.longitude], {
        radius: isCritical ? 9 : 7,
        fillColor: color,
        color: '#060814',
        weight: 1.5,
        opacity: 1.0,
        fillOpacity: 0.9
      }).addTo(map);

      // Pulse circle effect for the newest alert
      const pulseCircle = L.circle([alert.latitude, alert.longitude], {
        radius: 350000, // meters
        color: color,
        fillColor: color,
        fillOpacity: 0.15,
        weight: 1
      }).addTo(map);

      // Fade out pulse circle in background
      setTimeout(() => {
        try {
          map.removeLayer(pulseCircle);
        } catch (e) {}
      }, 3500);

      // Bind interactive HTML popup
      marker.bindPopup(`
        <div style="color: #cbd5e1; font-family: monospace; font-size: 10px; line-height: 1.4; width: 180px;">
          <strong style="color: ${isCritical ? '#ef4444' : '#f97316'}; font-size: 11px;">
            🚨 [${alert.source || 'FRAUD'}] ALERT
          </strong><br/>
          <span style="color: #64748b;">Target:</span> ${alert.ip_address || 'Geolocated IP'}<br/>
          <span style="color: #64748b;">Risk:</span> ${alert.risk_level} (${(alert.risk_score * 100).toFixed(0)}%)<br/>
          <span style="color: #64748b;">Reasons:</span> ${alert.reasons?.[0] || 'Anomaly detected'}<br/>
          <span style="color: #64748b;">Time:</span> ${new Date(alert.processed_at).toLocaleTimeString()}
        </div>
      `);

      markersRef.current[eventId] = marker;
    });

    // Center map on the latest geolocated threat
    const latestAlert = geolocatedAlerts[0];
    if (latestAlert) {
      map.setView([latestAlert.latitude, latestAlert.longitude], 6, {
        animate: true,
        duration: 1.5
      });
    }

  }, [alerts]);

  return (
    <div className="bg-cyber-panel border border-cyber-border rounded-lg p-5 flex flex-col h-[320px] mb-6 relative">
      <h3 className="text-sm font-bold uppercase tracking-wider text-gray-400 mb-3 flex items-center space-x-2">
        <Globe className="h-4.5 w-4.5 text-cyber-accent animate-spin-slow" />
        <span>Digital Threat Monitoring // Real-Time Global Map (Leaflet GIS)</span>
      </h3>
      
      <div className="flex-1 relative border border-cyber-border bg-black bg-opacity-40 rounded overflow-hidden">
        {/* Map div */}
        <div ref={mapRef} className="w-full h-full z-10" id="threat-map-leaflet" />
      </div>
    </div>
  );
}
