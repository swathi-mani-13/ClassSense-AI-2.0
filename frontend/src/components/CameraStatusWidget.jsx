import React from 'react';
import { Video, Wifi, WifiOff, Activity, Clock, Layers } from 'lucide-react';

export default function CameraStatusWidget({ cameras }) {
  if (!cameras || cameras.length === 0) {
    return (
      <div className="glass-panel p-6 sm:p-7">
        <div className="flex items-center gap-3.5 mb-4">
          <span className="stat-icon !w-11 !h-11 !rounded-2xl" style={{ '--accent': '#22d3ee' }}>
            <Video size={20} />
          </span>
          <div>
            <h2 className="text-base sm:text-lg font-extrabold text-white tracking-tight">Camera Health &amp; Vision Telemetry</h2>
            <p className="text-xs sm:text-sm text-slate-400 mt-0.5">Stage 1 Ingestion Feeds &amp; Frame Rate Status</p>
          </div>
        </div>
        <div className="empty-state !py-8 !text-sm">No camera feeds registered yet.</div>
      </div>
    );
  }

  return (
    <div className="glass-panel p-6 sm:p-7">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4 mb-6">
        <div className="flex items-center gap-3.5">
          <span className="stat-icon !w-11 !h-11 !rounded-2xl" style={{ '--accent': '#22d3ee' }}>
            <Video size={20} />
          </span>
          <div>
            <h2 className="text-base sm:text-lg font-extrabold text-white tracking-tight">Camera Health &amp; Vision Telemetry</h2>
            <p className="text-xs sm:text-sm text-slate-400 mt-0.5">Stage 1 Ingestion Feeds &amp; Edge Heartbeat Monitoring</p>
          </div>
        </div>

        <span className="badge badge-info" style={{ fontSize: '0.7rem', padding: '6px 14px' }}>
          {cameras.length} REGISTERED FEED{cameras.length > 1 ? 'S' : ''}
        </span>
      </div>

      {/* Cameras Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5 sm:gap-6">
        {cameras.map(cam => {
          const isOnline = cam.status === 'ONLINE';
          const lastSeen = cam.last_heartbeat
            ? new Date(cam.last_heartbeat).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
            : '--:--';

          return (
            <div
              key={cam.camera_id}
              className={`rounded-2xl border p-5 sm:p-6 flex flex-col justify-between gap-5 transition-all duration-200 hover:-translate-y-0.5 shadow-lg ${
                isOnline ? 'border-emerald-500/30 bg-emerald-500/[0.04]' : 'border-rose-500/35 bg-rose-500/[0.06]'
              }`}
            >
              {/* Top Row: Info + Status */}
              <div className="flex items-start justify-between gap-4">
                <div className="flex items-center gap-3.5 min-w-0">
                  <span className={`pulse-dot ${isOnline ? 'online' : ''}`} style={{ background: isOnline ? '#10b981' : '#f43f5e', width: '10px', height: '10px' }} />
                  <div className="min-w-0">
                    <h3 className="font-bold text-base text-white truncate">{cam.name}</h3>
                    <p className="text-xs text-slate-400 truncate mt-1">
                      {cam.location} <span className="text-slate-600">•</span> <span className="font-mono text-slate-300 font-semibold">{cam.camera_id}</span>
                    </p>
                  </div>
                </div>

                <span className={`badge ${isOnline ? 'badge-online' : 'badge-offline'} shrink-0`} style={{ fontSize: '0.72rem', padding: '5px 12px' }}>
                  {isOnline ? <Wifi size={12} /> : <WifiOff size={12} />} {cam.status}
                </span>
              </div>

              {/* Bottom Telemetry Metrics Strip */}
              <div className="grid grid-cols-3 gap-3 border-t border-white/[0.08] pt-4 font-mono text-xs">
                <div className="bg-black/25 rounded-xl p-2.5 border border-white/[0.04] text-center">
                  <span className="text-[10px] uppercase font-bold text-slate-400 tracking-wider block mb-1">FPS</span>
                  <span className="text-emerald-300 font-bold text-sm">{cam.fps} FPS</span>
                </div>

                <div className="bg-black/25 rounded-xl p-2.5 border border-white/[0.04] text-center">
                  <span className="text-[10px] uppercase font-bold text-slate-400 tracking-wider block mb-1">Detections</span>
                  <span className="text-slate-200 font-bold text-sm">{cam.total_detections_today} frames</span>
                </div>

                <div className="bg-black/25 rounded-xl p-2.5 border border-white/[0.04] text-center">
                  <span className="text-[10px] uppercase font-bold text-slate-400 tracking-wider block mb-1">Last Heartbeat</span>
                  <span className="text-sky-300 font-bold text-xs">{lastSeen}</span>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
