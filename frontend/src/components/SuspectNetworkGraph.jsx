import React, { useState, useEffect, useRef } from 'react';
import { Network, Activity } from 'lucide-react';

export default function SuspectNetworkGraph({ suspectId, apiKey }) {
  const [graphData, setGraphData] = useState({ nodes: [], links: [] });
  const [loading, setLoading] = useState(false);
  
  const mapRef = useRef(null);
  const mapInstanceRef = useRef(null);
  const API_BASE = 'http://127.0.0.1:8000';

  useEffect(() => {
    if (!suspectId) return;

    const fetchNetwork = async () => {
      setLoading(true);
      try {
        const res = await fetch(`${API_BASE}/suspect/${suspectId}/network?depth=2`, {
          headers: { 'X-API-Key': apiKey }
        });
        if (res.ok) {
          const data = await res.json();
          setGraphData(data);
        }
      } catch (err) {
        console.error('Failed to fetch network graph:', err);
      } finally {
        setLoading(false);
      }
    };

    fetchNetwork();
  }, [suspectId, apiKey]);

  // Leaflet Map Initialization and Node/Link Rendering
  useEffect(() => {
    // Check if Leaflet is loaded and ref is ready
    if (!window.L || !mapRef.current) return;

    // Clean up previous instance
    if (mapInstanceRef.current) {
      mapInstanceRef.current.remove();
      mapInstanceRef.current = null;
    }

    const L = window.L;

    // 1. Initialize Leaflet Map (CartoDB Dark Theme tiles)
    const map = L.map(mapRef.current, {
      zoomControl: true,
      attributionControl: false
    }).setView([37.7749, -122.4194], 13);

    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
      maxZoom: 20
    }).addTo(map);

    mapInstanceRef.current = map;

    // 2. Plot Nodes and Draw Lines if nodes are loaded
    if (graphData.nodes.length > 0) {
      const nodeMap = graphData.nodes.reduce((acc, curr) => {
        acc[curr.id] = curr;
        return acc;
      }, {});

      const getRiskColor = (level) => {
        switch (level) {
          case 'Critical': return '#ef4444';
          case 'High': return '#f97316';
          case 'Medium': return '#eab308';
          default: return '#22c55e';
        }
      };

      const getEdgeColor = (type) => {
        if (type.includes("Phone")) return "#3b82f6";
        if (type.includes("Transaction")) return "#00ffb7";
        return "#64748b";
      };

      // Draw Links/Edges between node coordinates
      graphData.links.forEach(link => {
        const sourceNode = nodeMap[link.source];
        const targetNode = nodeMap[link.target];
        
        if (sourceNode && targetNode) {
          L.polyline([
            [sourceNode.latitude, sourceNode.longitude],
            [targetNode.latitude, targetNode.longitude]
          ], {
            color: getEdgeColor(link.relation_type),
            weight: Math.max(1.5, link.weight),
            opacity: 0.7,
            dashArray: '4, 4'
          }).addTo(map);
        }
      });

      // Draw Nodes as markers
      const coordsList = [];
      graphData.nodes.forEach(node => {
        const isEgo = node.id === suspectId;
        const color = getRiskColor(node.risk_level);
        const radius = isEgo ? 9 : 6.5;
        
        coordsList.push([node.latitude, node.longitude]);

        const marker = L.circleMarker([node.latitude, node.longitude], {
          radius: radius,
          fillColor: color,
          color: isEgo ? '#00ffb7' : '#0e1225',
          weight: isEgo ? 2.5 : 1.5,
          opacity: 1.0,
          fillOpacity: 0.95
        }).addTo(map);

        // Bind interactive popup
        marker.bindPopup(`
          <div style="color: #cbd5e1; font-family: monospace; font-size: 10px; line-height: 1.4;">
            <strong style="color: ${color}; font-size: 11px;">
              ${node.name} ${isEgo ? '(TARGET)' : ''}
            </strong><br/>
            <span style="color: #64748b;">Risk Level:</span> ${node.risk_level}<br/>
            <span style="color: #64748b;">Recidivism:</span> ${(node.risk_score * 100).toFixed(1)}%<br/>
            <span style="color: #64748b;">Coords:</span> ${node.latitude.toFixed(4)}, ${node.longitude.toFixed(4)}
          </div>
        `);
      });

      // Fit map viewport to show all connected nodes
      try {
        if (coordsList.length > 0) {
          map.fitBounds(L.polyline(coordsList).getBounds(), { padding: [40, 40] });
        }
      } catch (err) {
        console.warn('Map fit bounds skipped:', err);
      }
    }

    return () => {
      if (mapInstanceRef.current) {
        mapInstanceRef.current.remove();
        mapInstanceRef.current = null;
      }
    };
  }, [graphData, suspectId]);

  return (
    <div className="bg-cyber-panel border border-cyber-border rounded-lg p-5 flex flex-col h-[400px] relative">
      <h3 className="text-sm font-bold uppercase tracking-wider text-gray-400 mb-3 flex items-center space-x-2">
        <Network className="h-4.5 w-4.5 text-cyber-accent" />
        <span>Fake Identity Detection // POI Geographic Association Map</span>
      </h3>

      {loading ? (
        <div className="flex-1 flex items-center justify-center text-gray-500 font-mono text-xs">
          <Activity className="h-5 w-5 animate-spin mr-2 text-cyber-accent" />
          <span>Generating Graph Nodes...</span>
        </div>
      ) : graphData.nodes.length <= 1 ? (
        <div className="flex-1 border border-dashed border-cyber-border rounded flex items-center justify-center text-gray-500 text-xs text-center p-4">
          No relationship linkages found for this suspect.
        </div>
      ) : (
        <div className="flex-1 relative border border-cyber-border bg-black bg-opacity-40 rounded overflow-hidden">
          {/* Legend */}
          <div className="absolute top-2 left-2 flex flex-col space-y-1 text-[8px] bg-cyber-panel border border-cyber-border rounded p-1.5 font-mono z-[1000] shadow-lg opacity-90">
            <div className="flex items-center space-x-1.5">
              <span className="h-2 w-2 rounded-full" style={{ backgroundColor: '#ef4444' }}></span>
              <span>Critical Risk</span>
            </div>
            <div className="flex items-center space-x-1.5">
              <span className="h-2 w-2 rounded-full" style={{ backgroundColor: '#00ffb7' }}></span>
              <span>Transaction Link</span>
            </div>
            <div className="flex items-center space-x-1.5">
              <span className="h-2 w-2 rounded-full" style={{ backgroundColor: '#3b82f6' }}></span>
              <span>Phone Link</span>
            </div>
          </div>

          {/* Map Element */}
          <div ref={mapRef} className="w-full h-full z-10" id="suspect-network-map" />
        </div>
      )}
    </div>
  );
}
