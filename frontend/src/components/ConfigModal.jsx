import React, { useState, useEffect } from 'react';
import { X, Sliders, CheckCircle, Save } from 'lucide-react';

export default function ConfigModal({ onClose, apiUrl }) {
  const [config, setConfig] = useState(null);
  const [saving, setSaving] = useState(false);
  const [success, setSuccess] = useState(false);

  useEffect(() => {
    fetch(`${apiUrl}/config`)
      .then(res => res.json())
      .then(data => setConfig(data))
      .catch(err => console.error('Failed to load config', err));
  }, [apiUrl]);

  const handleSave = async () => {
    if (!config) return;
    setSaving(true);
    try {
      const res = await fetch(`${apiUrl}/config`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(config)
      });
      if (res.ok) {
        setSuccess(true);
        setTimeout(() => setSuccess(false), 2500);
      }
    } catch (err) {
      console.error('Failed to update config', err);
    } finally {
      setSaving(false);
    }
  };

  if (!config) {
    return (
      <div className="fixed inset-0 z-[1000] bg-black/75 backdrop-blur-md flex items-center justify-center p-5">
        <div className="flex flex-col items-center gap-3 text-slate-400 text-sm">
          <span className="w-9 h-9 rounded-full border-2 border-white/10 border-t-indigo-400 animate-spin" />
          Loading engine configuration...
        </div>
      </div>
    );
  }

  return (
    <div
      className="fixed inset-0 z-[1000] bg-black/75 backdrop-blur-md flex items-center justify-center p-4 sm:p-6 animate-fadeIn"
      onClick={onClose}
    >
      <div
        className="w-full max-w-xl rounded-3xl border border-white/15 bg-[#0d121d] shadow-2xl overflow-hidden animate-scaleIn"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="px-6 py-5 border-b border-white/[0.07] flex justify-between items-center bg-gradient-to-r from-indigo-500/10 to-transparent">
          <div className="flex items-center gap-3">
            <span className="stat-icon !w-9 !h-9 !rounded-xl" style={{ '--accent': 'var(--accent-primary)' }}>
              <Sliders size={17} />
            </span>
            <div>
              <h2 className="text-base font-extrabold text-white">Stage 4 Engine Configuration</h2>
              <p className="text-[11px] text-slate-500 mt-0.5">Thresholds applied live to the monitoring engine</p>
            </div>
          </div>
          <button onClick={onClose} className="btn-icon !w-9 !h-9 !rounded-full" title="Close configuration">
            <X size={16} />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 space-y-5 max-h-[68vh] overflow-y-auto">
          {/* 1. Late Threshold */}
          <div>
            <label className="form-label">
              Late Entry Threshold (Minutes)
            </label>
            <p className="form-hint">
              Minutes after class start before arrival is classified as LATE.
            </p>
            <input
              type="number"
              min="0"
              value={config.late_threshold_minutes}
              onChange={(e) => setConfig({ ...config, late_threshold_minutes: parseInt(e.target.value) || 0 })}
              className="form-input font-mono mt-2"
            />
          </div>

          {/* 2. Verification Interval */}
          <div>
            <label className="form-label">
              Presence Verification Interval (Minutes)
            </label>
            <p className="form-hint">
              Periodic interval for continuous presence checks.
            </p>
            <input
              type="number"
              min="0"
              value={config.verification_interval_minutes}
              onChange={(e) => setConfig({ ...config, verification_interval_minutes: parseInt(e.target.value) || 0 })}
              className="form-input font-mono mt-2"
            />
          </div>

          {/* 3. Absence Confirmation Intervals */}
          <div>
            <label className="form-label">
              Consecutive Missed Intervals for Early Exit Warning
            </label>
            <p className="form-hint">
              Number of consecutive unverified intervals before raising "Possible Early Exit".
            </p>
            <input
              type="number"
              min="1"
              value={config.absence_confirmation_intervals}
              onChange={(e) => setConfig({ ...config, absence_confirmation_intervals: parseInt(e.target.value) || 0 })}
              className="form-input font-mono mt-2"
            />
          </div>

          {/* 4. Confidence Threshold */}
          <div>
            <label className="form-label">
              Face Recognition Confidence Threshold (0.00 – 1.00)
            </label>
            <p className="form-hint">
              Minimum Stage 3 confidence required for automatic attendance marking.
            </p>
            <input
              type="number"
              step="0.05"
              min="0.0"
              max="1.0"
              value={config.confidence_threshold}
              onChange={(e) => setConfig({ ...config, confidence_threshold: parseFloat(e.target.value) || 0.0 })}
              className="form-input font-mono mt-2"
            />
          </div>

          {/* 5. Deduplication Window */}
          <div>
            <label className="form-label">
              Recognition Deduplication Window (Seconds)
            </label>
            <p className="form-hint">
              Multiple detections within this window are treated as one event.
            </p>
            <input
              type="number"
              min="0"
              value={config.recognition_deduplication_seconds}
              onChange={(e) => setConfig({ ...config, recognition_deduplication_seconds: parseInt(e.target.value) || 0 })}
              className="form-input font-mono mt-2"
            />
          </div>
        </div>

        {/* Footer */}
        <div className="px-6 py-4 border-t border-white/[0.07] bg-black/20 flex flex-wrap gap-3 justify-between items-center">
          <div>
            {success && (
              <span className="inline-flex items-center gap-1.5 text-emerald-400 text-[13px] font-semibold">
                <CheckCircle size={14} /> Configuration saved &amp; applied live!
              </span>
            )}
          </div>
          <div className="flex gap-2.5 ml-auto">
            <button onClick={onClose} className="btn-secondary">Close</button>
            <button onClick={handleSave} disabled={saving} className="btn-primary">
              <Save size={14} /> {saving ? 'Saving...' : 'Apply Live'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
