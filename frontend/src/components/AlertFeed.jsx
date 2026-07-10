import React, { useState } from 'react';
import { AlertCircle, ChevronDown, ChevronUp, Clock, ShieldAlert } from 'lucide-react';

export default function AlertFeed({ alerts }) {
  const [expandedAlerts, setExpandedAlerts] = useState({});

  const toggleExpand = (id) => {
    setExpandedAlerts(prev => ({
      ...prev,
      [id]: !prev[id]
    }));
  };

  const getBadgeClass = (level) => {
    switch (level) {
      case 'Critical': return 'bg-red-500/10 text-red-400 border border-red-500/30 glow-critical';
      case 'High': return 'bg-orange-500/10 text-orange-400 border border-orange-500/30 glow-high';
      case 'Medium': return 'bg-yellow-500/10 text-yellow-400 border border-yellow-500/30';
      default: return 'bg-green-500/10 text-green-400 border border-green-500/30';
    }
  };

  return (
    <div className="bg-cyber-panel border border-cyber-border rounded-lg p-5 flex flex-col h-[520px]">
      <h2 className="text-md uppercase tracking-wider font-bold text-gray-400 mb-4 flex items-center space-x-2">
        <ShieldAlert className="h-4.5 w-4.5 text-cyber-critical animate-pulse" />
        <span>Real-Time Security Incident Stream (WS)</span>
      </h2>

      {alerts.length === 0 ? (
        <div className="flex-1 border-2 border-dashed border-cyber-border rounded-lg flex flex-col items-center justify-center p-6 text-center text-gray-500">
          <AlertCircle className="h-10 w-10 mb-2 opacity-50" />
          <p className="text-sm font-semibold">No critical incidents detected</p>
          <p className="text-xs text-gray-600 mt-1">Waiting for incoming telemetry stream...</p>
        </div>
      ) : (
        <div className="flex-1 overflow-y-auto pr-1 space-y-3">
          {alerts.map((alert) => {
            const eventId = alert['transaction_id/event_id'] || alert.event_id;
            const isExpanded = expandedAlerts[eventId];
            
            return (
              <div 
                key={eventId}
                className={`bg-cyber-card border rounded-lg transition-all duration-200 ${
                  alert.risk_level === 'Critical' 
                    ? 'border-red-500/30 hover:border-red-500/50' 
                    : 'border-orange-500/30 hover:border-orange-500/50'
                }`}
              >
                {/* Header Toggle */}
                <div 
                  onClick={() => toggleExpand(eventId)}
                  className="p-4 flex items-center justify-between cursor-pointer select-none"
                >
                  <div className="flex items-center space-x-3">
                    <span className={`px-2 py-0.5 rounded text-xs font-bold uppercase ${getBadgeClass(alert.risk_level)}`}>
                      {alert.risk_level}
                    </span>
                    <span className={`px-1.5 py-0.5 rounded text-[8px] font-extrabold uppercase border ${
                      alert.source === 'CCTV' 
                        ? 'bg-purple-500/10 text-purple-400 border-purple-500/30' 
                        : alert.source === 'NETWORK'
                        ? 'bg-blue-500/10 text-blue-400 border-blue-500/30'
                        : 'bg-teal-500/10 text-cyber-accent border-cyber-accent/30'
                    }`}>
                      {alert.source || 'FRAUD'}
                    </span>
                    <div>
                      <p className="text-xs font-semibold text-gray-200 font-mono">
                        ID: {eventId ? `${eventId.substring(0, 8)}...` : 'N/A'}
                      </p>
                      <p className="text-[10px] text-gray-400 flex items-center space-x-1 mt-0.5">
                        <Clock className="h-3 w-3" />
                        <span>{new Date(alert.processed_at).toLocaleTimeString()}</span>
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center space-x-4">
                    <div className="text-right">
                      <p className="text-xs text-gray-400">Risk Score</p>
                      <p className={`text-sm font-bold font-mono ${alert.risk_level === 'Critical' ? 'text-red-400' : 'text-orange-400'}`}>
                        {(alert.risk_score * 100).toFixed(1)}%
                      </p>
                    </div>
                    {isExpanded ? <ChevronUp className="h-4.5 w-4.5 text-gray-400" /> : <ChevronDown className="h-4.5 w-4.5 text-gray-400" />}
                  </div>
                </div>

                {/* Accordion Drawer */}
                {isExpanded && (
                  <div className="px-4 pb-4 pt-2 border-t border-cyber-border bg-black bg-opacity-30 rounded-b-lg">
                    <div className="grid grid-cols-2 gap-4 mb-3 font-mono text-xs">
                      <div>
                        <span className="text-gray-500">Confidence Rating:</span>{' '}
                        <span className="text-cyber-accent font-semibold">{(alert.confidence * 100).toFixed(1)}%</span>
                      </div>
                      <div>
                        <span className="text-gray-500">Processed At:</span>{' '}
                        <span className="text-gray-300">{alert.processed_at}</span>
                      </div>
                    </div>
                    
                    <div>
                      <span className="text-xs uppercase font-bold tracking-wider text-gray-500 block mb-1">
                        Detection Engineering Analysis:
                      </span>
                      {alert.reasons && alert.reasons.length > 0 ? (
                        <ul className="list-disc list-inside space-y-1 text-xs text-gray-300 pl-1">
                          {alert.reasons.map((reason, idx) => (
                            <li key={idx} className="leading-relaxed">
                              {reason}
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p className="text-xs italic text-gray-500 pl-1">Anomaly fit within high-confidence isolation boundary.</p>
                      )}
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
