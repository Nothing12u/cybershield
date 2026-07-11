import React, { useState, useEffect, useRef } from 'react';
import { Shield, Key, RefreshCw, AlertTriangle, Eye, Compass, Link as LinkIcon, Network, UserCheck } from 'lucide-react';
import SystemHealthDashboard from './components/SystemHealthDashboard';
import InputPanels from './components/InputPanels';
import AlertFeed from './components/AlertFeed';
import ThreatMap from './components/ThreatMap';

// CIST Components
import SuspectNetworkGraph from './components/SuspectNetworkGraph';
import MovementTimeline from './components/MovementTimeline';
import EvidenceCorrelationPanel from './components/EvidenceCorrelationPanel';
import OffenderRiskBadge from './components/OffenderRiskBadge';

export default function App() {
  const [apiKey, setApiKey] = useState('CYBERSHIELD_SECRET_KEY');
  const [activeTab, setActiveTab] = useState('fraud'); // 'fraud' or 'cist'
  const [alerts, setAlerts] = useState([]);
  const [totalEvents, setTotalEvents] = useState(0);
  const [flaggedCount, setFlaggedCount] = useState(0);
  const [latencies, setLatencies] = useState([12.4, 18.2, 9.8]);
  const [wsStatus, setWsStatus] = useState('disconnected');
  
  // CIST Suspect State
  const [suspects, setSuspects] = useState([
    { id: 'suspect_01', name: 'John Doe', alias: 'Ghost', status: 'Under Surveillance' },
    { id: 'suspect_02', name: 'Alice Smith', alias: 'Slick', status: 'Active' },
    { id: 'suspect_03', name: 'Bob Johnson', alias: 'Shadow', status: 'Apprehended' }
  ]);
  const [selectedSuspectId, setSelectedSuspectId] = useState('suspect_01');
  const [suspectRiskData, setSuspectRiskData] = useState(null);
  
  // CCTV state
  const [cctvImage, setCctvImage] = useState(null);
  const [scanningCctv, setScanningCctv] = useState(false);
  const [cctvResult, setCctvResult] = useState(null);
  
  const wsRef = useRef(null);
  const API_BASE = 'http://127.0.0.1:8000';

  // Seed data on mount to populate SQLite tables with CIST database relationships
  const seedCistDatabase = async () => {
    try {
      console.log('Seeding CIST database...');
      // 1. Create Suspects
      for (const s of suspects) {
        await fetch(`${API_BASE}/suspect`, {
          method: 'POST',
          headers: { 'X-API-Key': apiKey, 'Content-Type': 'application/json' },
          body: JSON.stringify(s)
        });
      }
      
      // 2. Log Location Tracks
      const locations = [
        { suspect_id: 'suspect_01', latitude: 37.7749, longitude: -122.4194, source: 'Cell Tower' },
        { suspect_id: 'suspect_01', latitude: 37.7849, longitude: -122.4094, source: 'IP Geolocation' },
        { suspect_id: 'suspect_02', latitude: 37.7649, longitude: -122.4294, source: 'Cell Tower' },
        { suspect_id: 'suspect_03', latitude: 37.7549, longitude: -122.4394, source: 'CCTV Match' }
      ];
      for (const loc of locations) {
        await fetch(`${API_BASE}/suspect/location`, {
          method: 'POST',
          headers: { 'X-API-Key': apiKey, 'Content-Type': 'application/json' },
          body: JSON.stringify(loc)
        });
      }

      // 3. Log Network Edges (Relationships)
      const edges = [
        { suspect_id_a: 'suspect_01', suspect_id_b: 'suspect_02', relation_type: 'Shared Counterparty', weight: 3.5 },
        { suspect_id_a: 'suspect_02', suspect_id_b: 'suspect_03', relation_type: 'Phone Link', weight: 4.2 },
        { suspect_id_a: 'suspect_01', suspect_id_b: 'suspect_03', relation_type: 'Co-mentioned in Complaint', weight: 2.0 }
      ];
      for (const edge of edges) {
        await fetch(`${API_BASE}/suspect/network-edge`, {
          method: 'POST',
          headers: { 'X-API-Key': apiKey, 'Content-Type': 'application/json' },
          body: JSON.stringify(edge)
        });
      }

      // 4. Log Offense Histories (Prior Criminal Records)
      const offenses = [
        { suspect_id: 'suspect_01', offense_type: 'financial_fraud', severity: 'High' },
        { suspect_id: 'suspect_01', offense_type: 'phishing', severity: 'Critical' },
        { suspect_id: 'suspect_02', offense_type: 'hacking', severity: 'Medium' },
        { suspect_id: 'suspect_03', offense_type: 'ransomware', severity: 'Critical' },
        { suspect_id: 'suspect_03', offense_type: 'financial_fraud', severity: 'High' }
      ];
      for (const off of offenses) {
        await fetch(`${API_BASE}/suspect/offense`, {
          method: 'POST',
          headers: { 'X-API-Key': apiKey, 'Content-Type': 'application/json' },
          body: JSON.stringify(off)
        });
      }
      
      // Trigger risk score calculation/refresh
      fetchSuspectRiskScore();
      fetchSuspects();
    } catch (err) {
      console.warn('DB seeding skipped (servers offline or already seeded):', err);
    }
  };

  const fetchSuspectRiskScore = async () => {
    if (!selectedSuspectId) return;
    try {
      const res = await fetch(`${API_BASE}/suspect/${selectedSuspectId}/risk-score`, {
        headers: { 'X-API-Key': apiKey }
      });
      if (res.ok) {
        const data = await res.json();
        setSuspectRiskData(data);
      }
    } catch (err) {
      console.error(err);
    }
  };

  const fetchSuspects = async () => {
    try {
      const res = await fetch(`${API_BASE}/suspects`, {
        headers: { 'X-API-Key': apiKey }
      });
      if (res.ok) {
        const data = await res.json();
        if (data.length > 0) {
          setSuspects(data);
        }
      }
    } catch (err) {
      console.error("Error fetching suspects:", err);
    }
  };

  useEffect(() => {
    seedCistDatabase().then(() => {
      fetchSuspects();
    });
  }, []);

  useEffect(() => {
    fetchSuspectRiskScore();
  }, [selectedSuspectId]);

  // Setup WebSocket connection
  const connectWebSocket = () => {
    if (wsRef.current) wsRef.current.close();

    setWsStatus('connecting');
    const wsUrl = `ws://127.0.0.1:8000/ws/alerts?api_key=${apiKey}`;
    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      setWsStatus('connected');
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        setAlerts(prev => {
          const alertId = data['transaction_id/event_id'] || data.event_id;
          const exists = prev.some(item => (item['transaction_id/event_id'] || item.event_id) === alertId);
          if (exists) return prev;
          
          setFlaggedCount(f => f + 1);
          setTotalEvents(t => t + 1);
          return [data, ...prev];
        });
        // Refresh suspects dropdown dynamically when new threat alerts arrive
        fetchSuspects();
      } catch (err) {
        console.error('Error parsing WS message:', err);
      }
    };

    ws.onerror = () => setWsStatus('disconnected');
    ws.onclose = () => setWsStatus('disconnected');
  };

  useEffect(() => {
    connectWebSocket();
    return () => {
      if (wsRef.current) wsRef.current.close();
    };
  }, [apiKey]);

  const handleNewEvent = (eventData) => {
    setTotalEvents(prev => prev + 1);
    setLatencies(prev => [...prev, eventData.latency].slice(-50));
  };

  // Process CCTV image scan
  const handleCctvUpload = async (e) => {
    e.preventDefault();
    if (!cctvImage) return;

    setScanningCctv(true);
    setCctvResult(null);

    const formData = new FormData();
    formData.append('file', cctvImage);

    try {
      const start = performance.now();
      const res = await fetch(`${API_BASE}/cctv/scan`, {
        method: 'POST',
        headers: { 'X-API-Key': apiKey },
        body: formData
      });
      const end = performance.now();
      const latency = end - start;
      
      const data = await res.json();
      setCctvResult(data);
      handleNewEvent({ type: 'cctv_scan', latency: latency, response: data });
    } catch (err) {
      console.error(err);
    } finally {
      setScanningCctv(false);
    }
  };

  const clearLogs = () => {
    setAlerts([]);
    setTotalEvents(0);
    setFlaggedCount(0);
    setLatencies([10.0]);
  };

  const avgLatency = latencies.length > 0 
    ? latencies.reduce((a, b) => a + b, 0) / latencies.length 
    : 0.0;

  return (
    <div className="min-h-screen bg-cyber-bg p-4 md:p-6 text-gray-100 flex flex-col justify-between">
      <div>
        {/* Top Header */}
        <header className="flex flex-col md:flex-row md:items-center md:justify-between pb-4 border-b border-cyber-border mb-6">
          <div className="flex items-center space-x-3 mb-4 md:mb-0">
            <div className="bg-cyber-blue p-2 rounded-lg glow-accent text-cyber-accent">
              <Shield className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-lg md:text-xl font-bold tracking-tight font-mono text-white flex items-center">
                CYBERSHIELD <span className="text-xs text-cyber-accent ml-2 px-1.5 py-0.5 border border-cyber-accent/30 rounded font-normal">CIST MULTI-MODULE</span>
              </h1>
              <p className="text-xs text-gray-400">Decoupled Intrusion Detection & Fraud Analytics Console</p>
            </div>
          </div>

          {/* Tab Switchers & API key */}
          <div className="flex flex-wrap items-center gap-3">
            <div className="flex bg-cyber-panel border border-cyber-border rounded p-0.5">
              <button
                onClick={() => setActiveTab('fraud')}
                className={`px-3 py-1 text-xs font-mono rounded ${activeTab === 'fraud' ? 'bg-cyber-blue text-white' : 'text-gray-400 hover:text-white'}`}
              >
                Fraud Streams
              </button>
              <button
                onClick={() => setActiveTab('cist')}
                className={`px-3 py-1 text-xs font-mono rounded ${activeTab === 'cist' ? 'bg-cyber-blue text-white' : 'text-gray-400 hover:text-white'}`}
              >
                Criminal Intelligence (CIST)
              </button>
            </div>

            <div className="relative flex items-center">
              <Key className="absolute left-2.5 h-4 w-4 text-gray-500" />
              <input
                id="api-key-input"
                type="password"
                placeholder="X-API-Key"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                className="bg-cyber-panel border border-cyber-border rounded pl-9 pr-3 py-1.5 text-xs text-gray-200 focus:outline-none focus:border-cyber-accent w-40 md:w-56"
              />
            </div>
            <button
              onClick={connectWebSocket}
              className="bg-cyber-card border border-cyber-border hover:border-cyber-accent hover:text-cyber-accent p-2 rounded text-gray-400 transition-all active:scale-95"
              title="Reconnect Stream"
            >
              <RefreshCw className="h-4 w-4" />
            </button>
            <button
              onClick={clearLogs}
              className="bg-red-500/10 border border-red-500/30 hover:bg-red-500/20 text-red-400 px-3 py-1.5 rounded text-xs transition-all active:scale-95"
            >
              Reset
            </button>
          </div>
        </header>

        {/* Dashboard Stats */}
        <SystemHealthDashboard
          totalEvents={totalEvents}
          flaggedCount={flaggedCount}
          avgLatency={avgLatency}
          wsStatus={wsStatus}
        />

        {/* Threat Map */}
        <ThreatMap alerts={alerts} />

        {/* Main Workspaces Layout */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          
          {/* Left panel: Active Tab (Fraud Console vs CIST Intelligence Console) */}
          <div className="lg:col-span-7">
            {activeTab === 'fraud' ? (
              <InputPanels apiKey={apiKey} onNewEvent={handleNewEvent} />
            ) : (
              <div className="space-y-6">
                
                {/* Suspect Selector & Profile Status */}
                <div className="bg-cyber-panel border border-cyber-border rounded-lg p-5">
                  <div className="flex flex-col md:flex-row md:items-center md:justify-between border-b border-cyber-border pb-4 mb-4">
                    <div>
                      <h2 className="text-md uppercase tracking-wider font-bold text-gray-400 flex items-center space-x-2">
                        <UserCheck className="h-4.5 w-4.5 text-cyber-accent" />
                        <span>POI Profile Management</span>
                      </h2>
                      <p className="text-[10px] text-gray-500 font-mono mt-0.5">
                        Select a suspect file to load live geographic logs and relationship networks.
                      </p>
                    </div>

                    <div className="mt-3 md:mt-0 flex items-center space-x-2">
                      <label className="text-xs font-mono text-gray-400">Target File:</label>
                      <select
                        id="suspect-selector"
                        value={selectedSuspectId}
                        onChange={(e) => setSelectedSuspectId(e.target.value)}
                        className="bg-cyber-card border border-cyber-border rounded text-xs text-gray-200 px-2 py-1.5 focus:outline-none focus:border-cyber-accent font-mono"
                      >
                        {suspects.map(s => (
                          <option key={s.id} value={s.id}>{s.name} ({s.alias})</option>
                        ))}
                      </select>
                    </div>
                  </div>

                  {/* Offender Recidivism Model score */}
                  {suspectRiskData && (
                    <OffenderRiskBadge
                      probability={suspectRiskData.reoffend_probability}
                      level={suspectRiskData.risk_level}
                      features={suspectRiskData.features}
                    />
                  )}
                </div>

                {/* Sub-grid of visualization tools */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <SuspectNetworkGraph suspectId={selectedSuspectId} apiKey={apiKey} />
                  <MovementTimeline suspectId={selectedSuspectId} apiKey={apiKey} />
                </div>

                {/* Evidence Correlation and CCTV scans */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <EvidenceCorrelationPanel apiKey={apiKey} />
                  
                  {/* CCTV POI Face Scan Scanner */}
                  <div className="bg-cyber-panel border border-cyber-border rounded-lg p-5 flex flex-col h-[400px] justify-between">
                    <div>
                      <h3 className="text-sm font-bold uppercase tracking-wider text-gray-400 mb-3 flex items-center space-x-2">
                        <Eye className="h-4.5 w-4.5 text-cyber-accent" />
                        <span>CCTV POI Surveillance Scanner</span>
                      </h3>
                      <p className="text-[10px] text-gray-500 mb-4 font-mono">
                        Submit a security feed frame image to scan for faces and reference POIs in SQLite database.
                      </p>
                      
                      <form onSubmit={handleCctvUpload} className="space-y-4">
                        <div className="border-2 border-dashed border-cyber-border hover:border-cyber-accent rounded p-4 text-center cursor-pointer transition-all">
                          <input
                            id="cctv-file-input"
                            type="file"
                            accept="image/*"
                            onChange={(e) => setCctvImage(e.target.files[0])}
                            className="hidden"
                          />
                          <label htmlFor="cctv-file-input" className="cursor-pointer text-xs font-mono text-gray-400 hover:text-cyber-accent block">
                            {cctvImage ? `Frame selected: ${cctvImage.name}` : 'Click to select CCTV frame file'}
                          </label>
                        </div>
                        
                        <button
                          type="submit"
                          disabled={scanningCctv || !cctvImage}
                          className="w-full bg-cyber-blue hover:bg-opacity-90 active:scale-[0.98] transition-all text-white font-semibold py-2 px-4 rounded text-xs font-mono"
                        >
                          {scanningCctv ? 'Running OpenCV Cascade Matcher...' : 'Process CCTV Feed Frame'}
                        </button>
                      </form>
                    </div>

                    {cctvResult && (
                      <div className="border-t border-cyber-border pt-3">
                        <p className="text-[9px] uppercase tracking-wider text-gray-500 font-mono mb-1">Surveillance Log Output:</p>
                        <pre className="p-2 bg-black border border-cyber-border rounded font-mono text-[9px] text-purple-400 overflow-x-auto max-h-24">
                          {JSON.stringify(cctvResult, null, 2)}
                        </pre>
                      </div>
                    )}
                  </div>
                </div>

              </div>
            )}
          </div>

          {/* Right panel: Alerts Feed (WebSocket timeline) */}
          <div className="lg:col-span-5">
            <AlertFeed alerts={alerts} />
          </div>
        </div>
      </div>

      {/* Footer banner */}
      <footer className="mt-8 pt-4 border-t border-cyber-border flex justify-between items-center text-[10px] text-gray-500 font-mono">
        <div>SYSTEM STATUS: NORMAL // ACTIVE SCANS ONPORTS [8000, 3000]</div>
        <div>CIST CRIMINAL TRACKING CORE // © 2026 CYBERSHIELD</div>
      </footer>
    </div>
  );
}
