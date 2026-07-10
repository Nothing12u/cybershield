import React from 'react';
import { AlertCircle, UserCheck, ShieldAlert } from 'lucide-react';

export default function OffenderRiskBadge({ probability, level, features }) {
  const getRiskColors = (lvl) => {
    switch (lvl) {
      case 'Critical': return { text: 'text-red-400', border: 'border-red-500/30', bg: 'bg-red-500/10' };
      case 'High': return { text: 'text-orange-400', border: 'border-orange-500/30', bg: 'bg-orange-500/10' };
      case 'Medium': return { text: 'text-yellow-400', border: 'border-yellow-500/30', bg: 'bg-yellow-500/10' };
      default: return { text: 'text-green-400', border: 'border-green-500/30', bg: 'bg-green-500/10' };
    }
  };

  const colors = getRiskColors(level);

  return (
    <div className={`p-4 rounded-lg border ${colors.border} ${colors.bg} font-mono flex items-center justify-between`}>
      <div className="flex items-center space-x-3.5">
        <div className={`p-2 rounded bg-black bg-opacity-35 border ${colors.border}`}>
          {level === 'Low' ? (
            <UserCheck className={`h-5 w-5 ${colors.text}`} />
          ) : (
            <ShieldAlert className={`h-5 w-5 ${colors.text} ${level === 'Critical' ? 'animate-pulse' : ''}`} />
          )}
        </div>
        <div>
          <span className="text-[10px] text-gray-500 uppercase font-bold tracking-wider">Recidivism Assessment</span>
          <div className="flex items-center space-x-2 mt-0.5">
            <span className={`text-base font-bold uppercase ${colors.text}`}>{level}</span>
            <span className="text-gray-600 text-xs">|</span>
            <span className="text-xs text-gray-300 font-semibold">Priors: {features?.priors_count ?? 0}</span>
          </div>
        </div>
      </div>
      
      <div className="text-right">
        <span className="text-[10px] text-gray-500 block uppercase font-bold tracking-wider">Reoffend Prob.</span>
        <span className={`text-lg font-bold ${colors.text} tracking-tighter mt-0.5 block`}>
          {(probability * 100).toFixed(1)}%
        </span>
      </div>
    </div>
  );
}
