import React, { useState } from 'react';
import { Search, Link, FileText, CreditCard, MessageSquare, AlertCircle } from 'lucide-react';

export default function EvidenceCorrelationPanel({ apiKey }) {
  const [searchValue, setSearchValue] = useState('198.51.100.42');
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [searched, setSearched] = useState(false);

  const handleSearch = async (e) => {
    e.preventDefault();
    if (!searchValue.trim()) return;

    setLoading(true);
    setSearched(true);
    try {
      const res = await fetch('http://127.0.0.1:8000/evidence/correlate', {
        method: 'POST',
        headers: {
          'X-API-Key': apiKey,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({ entity_value: searchValue })
      });
      if (res.ok) {
        const data = await res.json();
        setResults(data);
      }
    } catch (err) {
      console.error('Failed to run evidence correlation:', err);
    } finally {
      setLoading(false);
    }
  };

  const getSourceIcon = (table) => {
    switch (table) {
      case 'transaction': return <CreditCard className="h-4 w-4 text-cyber-accent" />;
      case 'complaint': return <FileText className="h-4 w-4 text-yellow-400" />;
      default: return <MessageSquare className="h-4 w-4 text-blue-400" />;
    }
  };

  const getRiskClass = (level) => {
    switch (level) {
      case 'Critical': return 'text-red-400 border-red-500/30 bg-red-500/10';
      case 'High': return 'text-orange-400 border-orange-500/30 bg-orange-500/10';
      case 'Medium': return 'text-yellow-400 border-yellow-500/30 bg-yellow-500/10';
      default: return 'text-green-400 border-green-500/30 bg-green-500/10';
    }
  };

  return (
    <div className="bg-cyber-panel border border-cyber-border rounded-lg p-5 flex flex-col h-[400px]">
      <h3 className="text-sm font-bold uppercase tracking-wider text-gray-400 mb-3 flex items-center space-x-2">
        <Link className="h-4.5 w-4.5 text-cyber-accent" />
        <span>Cross-Record Evidence Correlator</span>
      </h3>
      <p className="text-[10px] text-gray-500 mb-4 font-mono">
        Query entities (IP, account, phone) to search and resolve associations across the SIEM dataset.
      </p>

      {/* Search Input Bar */}
      <form onSubmit={handleSearch} className="flex space-x-2 mb-4">
        <div className="relative flex-1">
          <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-gray-500" />
          <input
            id="correlator-search-input"
            type="text"
            value={searchValue}
            onChange={(e) => setSearchValue(e.target.value)}
            placeholder="Search IP, phone, bank account, or name..."
            className="w-full bg-cyber-card border border-cyber-border rounded pl-9 pr-3 py-2 text-xs text-gray-200 focus:outline-none focus:border-cyber-accent font-mono"
            required
          />
        </div>
        <button
          type="submit"
          disabled={loading}
          className="bg-cyber-blue hover:bg-opacity-90 active:scale-95 text-white text-xs font-semibold px-4 py-2 rounded transition-all font-mono"
        >
          {loading ? 'Cross-Matching...' : 'Correlate'}
        </button>
      </form>

      {/* Results Timeline Container */}
      <div className="flex-1 overflow-y-auto pr-1 space-y-2">
        {loading ? (
          <div className="h-full flex items-center justify-center text-xs font-mono text-gray-500">
            Scanning transaction, complaint, and communication logs...
          </div>
        ) : !searched ? (
          <div className="h-full flex flex-col items-center justify-center border border-dashed border-cyber-border rounded text-gray-500 text-xs p-4 text-center">
            <AlertCircle className="h-7 w-7 mb-1 opacity-55" />
            <span>Enter query token (e.g. 198.51.100.42) to run linkage search</span>
          </div>
        ) : results.length === 0 ? (
          <div className="h-full flex items-center justify-center text-xs font-mono text-gray-500 text-center p-4">
            No correlated entity match found across system tables.
          </div>
        ) : (
          <div className="space-y-2">
            {results.map((record) => (
              <div 
                key={record.id}
                className="bg-cyber-card border border-cyber-border rounded p-3 flex items-start justify-between font-mono text-[10px] hover:border-cyber-accent transition-all"
              >
                <div className="flex items-start space-x-2.5">
                  <div className="p-1.5 bg-black bg-opacity-35 rounded border border-cyber-border">
                    {getSourceIcon(record.table)}
                  </div>
                  <div>
                    <span className="text-gray-500 uppercase text-[9px] font-bold">
                      {record.table} // id: {record.id.substring(0, 8)}...
                    </span>
                    <p className="text-gray-200 mt-1 leading-relaxed">{record.summary}</p>
                    <p className="text-[8px] text-gray-500 mt-1">Record Owner: {record.user_id}</p>
                  </div>
                </div>

                <div className="text-right flex flex-col items-end space-y-1.5 shrink-0 ml-3">
                  <span className={`px-2 py-0.5 rounded text-[8px] font-bold uppercase border ${getRiskClass(record.risk_level)}`}>
                    {record.risk_level}
                  </span>
                  <span className="text-[8px] text-gray-500">
                    {new Date(record.date).toLocaleDateString()}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
