import React, { useState, useEffect } from 'react';
import { CreditCard, FileWarning, MessageSquare, Terminal } from 'lucide-react';

export default function InputPanels({ apiKey, onNewEvent }) {
  const [activeTab, setActiveTab] = useState('transaction');
  const [loading, setLoading] = useState(false);
  const [responseJson, setResponseJson] = useState(null);
  const [errorPayload, setErrorPayload] = useState(null);

  // Form states
  const [txForm, setTxForm] = useState({ userId: 'user_dev_01', amount: '250.00', ipAddress: '198.51.100.42' });
  const [complaintForm, setComplaintForm] = useState({ userId: 'user_dev_02', description: 'Immediate threat: ransomware locked our SQL database!' });
  const [messageForm, setMessageForm] = useState({ userId: 'user_dev_03', content: 'Urgent action required! Verify your account immediately.', url: 'http://paypa1.com/login' });

  useEffect(() => {
    const fetchPublicIp = async () => {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 1000);
      try {
        const res = await fetch('https://api.ipify.org?format=json', {
          signal: controller.signal
        });
        clearTimeout(timeoutId);
        if (res.ok) {
          const data = await res.json();
          if (data.ip) {
            setTxForm(prev => ({ ...prev, ipAddress: data.ip }));
          }
        }
      } catch (err) {
        console.warn('Failed to retrieve public client IP:', err);
      }
    };
    fetchPublicIp();
  }, []);

  const API_BASE = 'http://127.0.0.1:8000';

  const getDeviceFingerprint = () => {
    const navigatorInfo = window.navigator.userAgent + window.navigator.language + window.screen.colorDepth + window.screen.width + window.screen.height + window.navigator.hardwareConcurrency;
    let hash = 0;
    for (let i = 0; i < navigatorInfo.length; i++) {
      const char = navigatorInfo.charCodeAt(i);
      hash = ((hash << 5) - hash) + char;
      hash |= 0;
    }
    return 'DF-' + Math.abs(hash).toString(16).toUpperCase();
  };

  const handleInputChange = (tab, field, value) => {
    if (tab === 'transaction') setTxForm({ ...txForm, [field]: value });
    if (tab === 'complaint') setComplaintForm({ ...complaintForm, [field]: value });
    if (tab === 'message') setMessageForm({ ...messageForm, [field]: value });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setResponseJson(null);
    setErrorPayload(null);

    let url = '';
    let body = {};

    if (activeTab === 'transaction') {
      url = `${API_BASE}/transaction`;
      body = {
        user_id: txForm.userId,
        amount: parseFloat(txForm.amount) || 0,
        ip_address: txForm.ipAddress,
        device_fingerprint: getDeviceFingerprint()
      };
    } else if (activeTab === 'complaint') {
      url = `${API_BASE}/complaint`;
      body = {
        user_id: complaintForm.userId,
        description: complaintForm.description
      };
    } else {
      url = `${API_BASE}/message`;
      body = {
        user_id: messageForm.userId,
        content: messageForm.content,
        url: messageForm.url || null
      };
    }

    try {
      const start = performance.now();
      const res = await fetch(url, {
        method: 'POST',
        headers: {
          'X-API-Key': apiKey,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(body)
      });
      const end = performance.now();
      const latency = end - start;

      const data = await res.json();

      if (res.ok) {
        setResponseJson(data);
        // Bubble up telemetry to dashboard
        onNewEvent({
          type: activeTab,
          latency: latency,
          response: data
        });
      } else {
        setErrorPayload(data);
      }
    } catch (err) {
      setErrorPayload({ detail: 'Failed to establish connection to the backend API.' });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-cyber-panel border border-cyber-border rounded-lg p-5">
      <h2 className="text-md uppercase tracking-wider font-bold text-gray-400 mb-4 flex items-center space-x-2">
        <Terminal className="h-4 w-4 text-cyber-accent" />
        <span>Adversarial Testing Consoles</span>
      </h2>

      {/* Tabs */}
      <div className="flex border-b border-cyber-border mb-5">
        <button
          onClick={() => { setActiveTab('transaction'); setResponseJson(null); setErrorPayload(null); }}
          className={`flex items-center space-x-2 px-4 py-2 text-sm font-medium border-b-2 transition-all ${
            activeTab === 'transaction'
              ? 'border-cyber-accent text-cyber-accent'
              : 'border-transparent text-gray-400 hover:text-gray-200'
          }`}
        >
          <CreditCard className="h-4 w-4" />
          <span>Financial Fraud Detection</span>
        </button>
        <button
          onClick={() => { setActiveTab('complaint'); setResponseJson(null); setErrorPayload(null); }}
          className={`flex items-center space-x-2 px-4 py-2 text-sm font-medium border-b-2 transition-all ${
            activeTab === 'complaint'
              ? 'border-cyber-accent text-cyber-accent'
              : 'border-transparent text-gray-400 hover:text-gray-200'
          }`}
        >
          <FileWarning className="h-4 w-4" />
          <span>Cyber Complaint Classification</span>
        </button>
        <button
          onClick={() => { setActiveTab('message'); setResponseJson(null); setErrorPayload(null); }}
          className={`flex items-center space-x-2 px-4 py-2 text-sm font-medium border-b-2 transition-all ${
            activeTab === 'message'
              ? 'border-cyber-accent text-cyber-accent'
              : 'border-transparent text-gray-400 hover:text-gray-200'
          }`}
        >
          <MessageSquare className="h-4 w-4" />
          <span>Phishing & Scam Detection</span>
        </button>
      </div>

      {/* Forms */}
      <form onSubmit={handleSubmit} className="space-y-4">
        {activeTab === 'transaction' && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs uppercase tracking-wider text-gray-400 mb-1">User ID</label>
              <input
                id="tx-userid"
                type="text"
                value={txForm.userId}
                onChange={(e) => handleInputChange('transaction', 'userId', e.target.value)}
                className="w-full bg-cyber-card border border-cyber-border rounded px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-cyber-accent"
                required
              />
            </div>
            <div>
              <label className="block text-xs uppercase tracking-wider text-gray-400 mb-1">Amount ($)</label>
              <input
                id="tx-amount"
                type="number"
                step="0.01"
                value={txForm.amount}
                onChange={(e) => handleInputChange('transaction', 'amount', e.target.value)}
                className="w-full bg-cyber-card border border-cyber-border rounded px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-cyber-accent"
                required
              />
            </div>
            <div>
              <label className="block text-xs uppercase tracking-wider text-gray-400 mb-1">IP Address</label>
              <input
                id="tx-ipaddress"
                type="text"
                value={txForm.ipAddress}
                onChange={(e) => handleInputChange('transaction', 'ipAddress', e.target.value)}
                className="w-full bg-cyber-card border border-cyber-border rounded px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-cyber-accent"
                required
              />
            </div>
            <div className="md:col-span-3 flex justify-between items-center text-[10px] text-gray-500 font-mono pt-1">
              <span>Local Device Signature: <span className="text-cyber-accent font-bold">{getDeviceFingerprint()}</span></span>
            </div>
          </div>
        )}

        {activeTab === 'complaint' && (
          <div className="space-y-3">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="md:col-span-1">
                <label className="block text-xs uppercase tracking-wider text-gray-400 mb-1">User ID</label>
                <input
                  id="complaint-userid"
                  type="text"
                  value={complaintForm.userId}
                  onChange={(e) => handleInputChange('complaint', 'userId', e.target.value)}
                  className="w-full bg-cyber-card border border-cyber-border rounded px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-cyber-accent"
                  required
                />
              </div>
            </div>
            <div>
              <label className="block text-xs uppercase tracking-wider text-gray-400 mb-1">Incident Description</label>
              <textarea
                id="complaint-desc"
                rows="3"
                value={complaintForm.description}
                onChange={(e) => handleInputChange('complaint', 'description', e.target.value)}
                className="w-full bg-cyber-card border border-cyber-border rounded px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-cyber-accent resize-none"
                required
              />
            </div>
          </div>
        )}

        {activeTab === 'message' && (
          <div className="space-y-3">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs uppercase tracking-wider text-gray-400 mb-1">User ID</label>
                <input
                  id="msg-userid"
                  type="text"
                  value={messageForm.userId}
                  onChange={(e) => handleInputChange('message', 'userId', e.target.value)}
                  className="w-full bg-cyber-card border border-cyber-border rounded px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-cyber-accent"
                  required
                />
              </div>
              <div>
                <label className="block text-xs uppercase tracking-wider text-gray-400 mb-1">Embedded URL (Optional)</label>
                <input
                  id="msg-url"
                  type="text"
                  value={messageForm.url}
                  onChange={(e) => handleInputChange('message', 'url', e.target.value)}
                  className="w-full bg-cyber-card border border-cyber-border rounded px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-cyber-accent"
                  placeholder="e.g., http://paypa1.com"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs uppercase tracking-wider text-gray-400 mb-1">Message Content</label>
              <textarea
                id="msg-content"
                rows="2"
                value={messageForm.content}
                onChange={(e) => handleInputChange('message', 'content', e.target.value)}
                className="w-full bg-cyber-card border border-cyber-border rounded px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-cyber-accent resize-none"
                required
              />
            </div>
          </div>
        )}

        <button
          type="submit"
          disabled={loading}
          className="w-full bg-cyber-blue hover:bg-opacity-90 active:scale-[0.98] transition-all text-white font-semibold py-2 px-4 rounded text-sm flex items-center justify-center space-x-2"
        >
          {loading ? 'Evaluating...' : `Run Analysis on ${activeTab}`}
        </button>
      </form>

      {/* Terminal Outputs */}
      {(responseJson || errorPayload) && (
        <div className="mt-5 border-t border-cyber-border pt-4">
          
          {/* Correlated Evidence Dossier */}
          {responseJson && responseJson.evidences && responseJson.evidences.length > 0 && (
            <div className="mb-4 bg-red-950/20 border border-red-500/30 rounded p-4 font-mono">
              <h4 className="text-xs font-bold text-red-400 uppercase tracking-wider mb-2.5 flex items-center space-x-1.5">
                <span className="h-2 w-2 rounded-full bg-red-500 animate-ping"></span>
                <span>Correlated Crime Dossier Evidence ({responseJson.evidences.length})</span>
              </h4>
              <div className="space-y-2 max-h-40 overflow-y-auto pr-1">
                {responseJson.evidences.map((ev, idx) => (
                  <div key={idx} className="p-2.5 bg-black bg-opacity-40 border border-cyber-border rounded text-[10px] flex justify-between items-start space-x-2">
                    <div>
                      <span className={`font-bold uppercase text-[8px] px-1.5 py-0.5 rounded ${
                        ev.severity === 'Critical' ? 'bg-red-500 text-white' : 'bg-orange-500 text-black'
                      }`}>
                        {ev.type}
                      </span>
                      <p className="text-gray-300 mt-1.5 leading-relaxed">{ev.description}</p>
                    </div>
                    <span className="text-[9px] font-bold text-red-500 uppercase shrink-0 mt-0.5">{ev.severity}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          <p className="text-xs uppercase tracking-wider text-gray-400 mb-2 font-mono flex items-center space-x-1.5">
            <span className="h-2 w-2 rounded-full bg-cyber-accent animate-ping"></span>
            <span>API Response Output:</span>
          </p>
          <pre className="p-3 bg-black border border-cyber-border rounded font-mono text-xs text-cyber-accent overflow-x-auto max-h-48 font-mono">
            {responseJson 
              ? JSON.stringify(responseJson, null, 2) 
              : JSON.stringify(errorPayload, null, 2)
            }
          </pre>
        </div>
      )}
    </div>
  );
}
