import React from 'react';
import { Activity, ShieldAlert, Cpu, Radio } from 'lucide-react';

export default function SystemHealthDashboard({ 
  totalEvents, 
  flaggedCount, 
  avgLatency, 
  wsStatus 
}) {
  const flagRate = totalEvents > 0 ? ((flaggedCount / totalEvents) * 100).toFixed(1) : '0.0';
  
  const getStatusColor = () => {
    switch (wsStatus) {
      case 'connected': return 'bg-cyber-accent text-cyber-accent shadow-[0_0_8px_#00ffb7]';
      case 'connecting': return 'bg-cyber-medium text-cyber-medium animate-pulse';
      default: return 'bg-cyber-critical text-cyber-critical shadow-[0_0_8px_#ef4444]';
    }
  };

  return (
    <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
      {/* WebSocket Telemetry Status */}
      <div className="bg-cyber-panel border border-cyber-border rounded-lg p-4 flex items-center justify-between glow-accent">
        <div>
          <p className="text-gray-400 text-xs uppercase tracking-wider font-semibold">SIEM Broadcast</p>
          <h3 className="text-xl font-bold font-mono mt-1 text-gray-100 capitalize">
            {wsStatus}
          </h3>
        </div>
        <div className="flex items-center space-x-2">
          <Radio className={`h-5 w-5 ${wsStatus === 'connected' ? 'text-cyber-accent' : 'text-gray-500'}`} />
          <span className={`h-3.5 w-3.5 rounded-full ${getStatusColor()}`}></span>
        </div>
      </div>

      {/* Average Processing Latency */}
      <div className="bg-cyber-panel border border-cyber-border rounded-lg p-4 flex items-center justify-between">
        <div>
          <p className="text-gray-400 text-xs uppercase tracking-wider font-semibold">Avg Latency</p>
          <h3 className="text-xl font-bold font-mono mt-1 text-cyber-accent">
            {avgLatency.toFixed(1)} <span className="text-xs text-gray-400">ms</span>
          </h3>
        </div>
        <Cpu className="h-6 w-6 text-cyber-accent opacity-80" />
      </div>

      {/* Total Events Processed */}
      <div className="bg-cyber-panel border border-cyber-border rounded-lg p-4 flex items-center justify-between">
        <div>
          <p className="text-gray-400 text-xs uppercase tracking-wider font-semibold">Total Audits</p>
          <h3 className="text-xl font-bold font-mono mt-1 text-gray-100">
            {totalEvents}
          </h3>
        </div>
        <Activity className="h-6 w-6 text-blue-400 opacity-80" />
      </div>

      {/* Global Flag Rate */}
      <div className="bg-cyber-panel border border-cyber-border rounded-lg p-4 flex items-center justify-between">
        <div>
          <p className="text-gray-400 text-xs uppercase tracking-wider font-semibold">Alert Flag Rate</p>
          <h3 className="text-xl font-bold font-mono mt-1 text-cyber-critical">
            {flagRate}%
          </h3>
        </div>
        <ShieldAlert className="h-6 w-6 text-cyber-critical opacity-80" />
      </div>
    </div>
  );
}
