import React, { useState } from 'react';
import { CheckCircle, ShieldAlert, Filter } from 'lucide-react';

export default function AnomaliesPanel({ anomalies, onResolveAnomaly, apiUrl }) {
  const [filterSeverity, setFilterSeverity] = useState('ALL');
  const [showResolved, setShowResolved] = useState(false);

  const filtered = (anomalies || []).filter(a => {
    if (!showResolved && a.resolved) return false;
    if (showResolved && !a.resolved) return true;
    if (filterSeverity === 'ALL') return true;
    return a.severity === filterSeverity;
  });

  const getSeverityBadge = (sev) => {
    switch (sev) {
      case 'CRITICAL':
        return <span className="badge badge-critical">CRITICAL</span>;
      case 'HIGH':
        return <span className="badge badge-exit">HIGH</span>;
      case 'MEDIUM':
        return <span className="badge badge-late">MEDIUM</span>;
      default:
        return <span className="badge badge-good">LOW</span>;
    }
  };

  const getEventTypeBadge = (type) => {
    const formatted = type.replace(/_/g, ' ');
    return (
      <span className="text-[11px] font-bold font-mono text-slate-300 bg-white/[0.07] px-2.5 py-1 rounded-md border border-white/[0.08]">
        {formatted}
      </span>
    );
  };

  return (
    <div className="glass-panel p-6 sm:p-7 flex flex-col h-full">
      {/* 1. Header Area */}
      <div className="flex flex-wrap justify-between items-center gap-3 mb-5">
        <div className="flex items-center gap-3.5">
          <span className="stat-icon !w-11 !h-11 !rounded-2xl" style={{ '--accent': '#fb7185' }}>
            <ShieldAlert size={20} />
          </span>
          <div>
            <h2 className="text-base sm:text-lg font-extrabold text-white tracking-tight">
              Anomaly &amp; Exception Center
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Live safety flags &amp; vision pipeline exceptions
            </p>
          </div>
        </div>

        <button 
          onClick={() => setShowResolved(!showResolved)} 
          className="btn-secondary !py-2 !px-3.5 !text-xs !rounded-xl"
        >
          <Filter size={13} /> {showResolved ? 'Hide Resolved' : 'Show All'}
        </button>
      </div>

      {/* 2. Severity Filter Tabs */}
      <div className="seg w-full mb-5">
        {['ALL', 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW'].map(sev => (
          <button
            key={sev}
            onClick={() => setFilterSeverity(sev)}
            className={`seg-item flex-1 !text-xs !py-2 ${filterSeverity === sev ? 'seg-item-active' : ''}`}
          >
            {sev}
          </button>
        ))}
      </div>

      {/* 3. Anomalies Cards List (12-16px Spacing) */}
      <div className="overflow-y-auto flex-1 flex flex-col gap-4 pr-1">
        {filtered.length === 0 ? (
          <div className="empty-state !py-10 bg-black/15 rounded-2xl border border-white/[0.05]">
            <CheckCircle size={32} style={{ color: '#10b981' }} className="mb-2 mx-auto" />
            <p className="text-sm font-semibold text-white">No unresolved anomalies found</p>
            <span className="block mt-1 text-xs text-slate-500">Classroom attendance &amp; cameras running normally!</span>
          </div>
        ) : (
          filtered.map(anom => {
            const timeStr = new Date(anom.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
            const accent = anom.resolved ? '#475569'
              : anom.severity === 'CRITICAL' ? '#f43f5e'
              : anom.severity === 'HIGH' ? '#fb7185'
              : anom.severity === 'MEDIUM' ? '#f59e0b' : '#34d399';

            return (
              <div
                key={anom.event_id}
                className={`rounded-2xl border p-4 sm:p-5 flex flex-col justify-between gap-3.5 transition-all shadow-md ${
                  anom.resolved
                    ? 'border-white/[0.06] bg-white/[0.02] opacity-60'
                    : anom.severity === 'CRITICAL'
                      ? 'border-rose-500/40 bg-rose-500/[0.06] hover:bg-rose-500/[0.09]'
                      : 'border-white/10 bg-black/30 hover:bg-black/45'
                }`}
                style={{ borderLeftWidth: '4px', borderLeftColor: accent }}
              >
                {/* Top Row: Status Badge + Event Type Badge + Timestamp */}
                <div className="flex justify-between items-center gap-2 flex-wrap">
                  <div className="flex items-center gap-2 flex-wrap">
                    {getSeverityBadge(anom.severity)}
                    {getEventTypeBadge(anom.event_type)}
                  </div>
                  <span className="text-xs font-mono text-slate-400">
                    {timeStr}
                  </span>
                </div>

                {/* Middle: Description */}
                <p className="text-sm text-slate-100 font-medium leading-relaxed my-0.5">
                  {anom.description}
                </p>

                {/* Bottom Row: Student / Camera Info + Resolve Button */}
                <div className="flex justify-between items-center gap-3 pt-2 border-t border-white/[0.06] flex-wrap">
                  <span className="text-xs font-mono text-slate-400 truncate">
                    {anom.student_id ? `Student: ${anom.student_id}` : `Camera: ${anom.camera_id || 'System Engine'}`}
                  </span>

                  {!anom.resolved ? (
                    <button
                      onClick={() => onResolveAnomaly(anom.event_id)}
                      className="btn-secondary !py-1.5 !px-3.5 !text-xs !rounded-xl shrink-0 hover:scale-105"
                      style={{ background: 'rgba(16, 185, 129, 0.12)', color: '#34d399', borderColor: 'rgba(16, 185, 129, 0.35)' }}
                    >
                      <CheckCircle size={13} /> Resolve
                    </button>
                  ) : (
                    <span className="inline-flex items-center gap-1.5 text-xs text-emerald-400 font-semibold whitespace-nowrap">
                      <CheckCircle size={13} /> Resolved ({anom.resolved_by || 'Admin'})
                    </span>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
