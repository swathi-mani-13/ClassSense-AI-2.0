import React, { useState } from 'react';
import { 
  Sparkles, UserPlus, Clock, AlertTriangle, RefreshCw, 
  VideoOff, ShieldAlert, Cpu, Coffee, Utensils, Flag, Calendar,
  User, CheckCircle2, SlidersHorizontal
} from 'lucide-react';

export default function SimulatorBar({ onTriggerSimulation, onTriggerVerification, onCameraToggle }) {
  const [selectedStudent, setSelectedStudent] = useState('23CS001');
  const [busy, setBusy] = useState(false);

  const handleAction = async (fn) => {
    setBusy(true);
    try {
      await fn();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="glass-panel p-6 sm:p-7" style={{ borderColor: 'rgba(99, 102, 241, 0.28)' }}>
      {/* Section Header */}
      <div className="flex flex-wrap justify-between items-start gap-4 mb-6">
        <div className="flex items-center gap-3.5">
          <span className="stat-icon !w-11 !h-11 !rounded-2xl" style={{ '--accent': '#22d3ee' }}>
            <Cpu size={20} />
          </span>
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <h2 className="text-base sm:text-lg font-extrabold text-white tracking-tight">
                Stages 1–3 Vision Pipeline &amp; Timetable Event Simulator
              </h2>
              <span className="badge badge-info" style={{ fontSize: '0.62rem' }}>
                Stage 4 Ingestion Testbed
              </span>
            </div>
            <p className="text-xs sm:text-sm text-slate-400 mt-1">
              Emulates real-time face detections, periodic intervals, academic timetable transitions, and anomaly events.
            </p>
          </div>
        </div>
      </div>

      {/* Main Grid: Student Selection Bar + Grouped Event Sections */}
      <div className="space-y-5">
        
        {/* 1. Student Selection Row */}
        <div className="sub-panel flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-indigo-500/15 border border-indigo-500/30 flex items-center justify-center text-indigo-400 shrink-0">
              <User size={16} />
            </div>
            <div>
              <span className="text-xs font-bold text-slate-300 uppercase tracking-wider block">Target Student</span>
              <span className="text-[11px] text-slate-500">Select target student for downstream emulation</span>
            </div>
          </div>

          <div className="w-full sm:w-auto min-w-[280px]">
            <select
              value={selectedStudent}
              onChange={(e) => setSelectedStudent(e.target.value)}
              className="form-input !h-10 !text-sm font-semibold"
            >
              <option value="23CS001">Harris Vance (23CS001)</option>
              <option value="23CS002">Elena Rostova (23CS002)</option>
              <option value="23CS003">Marcus Chen (23CS003)</option>
              <option value="23CS004">Amina Al-Mansoor (23CS004)</option>
              <option value="23CS005">Devin Wright (23CS005)</option>
              <option value="23CS006">Priya Sharma (23CS006)</option>
              <option value="23CS007">Lucas Silva (23CS007)</option>
              <option value="23CS008">Sophia Müller (23CS008)</option>
            </select>
          </div>
        </div>

        {/* 2. Grouped Action Buttons */}
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4 sm:gap-5">
          
          {/* GROUP A: CLASS EVENTS */}
          <div className="sub-panel flex flex-col justify-between gap-3.5">
            <div>
              <div className="flex items-center justify-between gap-2 mb-2">
                <span className="text-xs font-bold text-emerald-400 uppercase tracking-wider flex items-center gap-1.5">
                  <UserPlus size={14} /> Class Events
                </span>
                <span className="text-[10px] text-slate-500 font-mono">ENTRY MARKS</span>
              </div>
              <p className="text-[11px] text-slate-400">Classroom entry recognition within active class period.</p>
            </div>
            
            <div className="flex flex-wrap gap-2.5 pt-1">
              <button
                disabled={busy}
                onClick={() => handleAction(() => onTriggerSimulation({ type: 'ON_TIME', studentId: selectedStudent }))}
                className="btn-secondary flex-1 min-w-[130px]"
                style={{ color: '#34d399', borderColor: 'rgba(16, 185, 129, 0.35)', background: 'rgba(16, 185, 129, 0.08)' }}
                title="Emulate face recognized at 09:02 AM (Period 1 Class)"
              >
                <UserPlus size={14} /> On-Time (09:02)
              </button>

              <button
                disabled={busy}
                onClick={() => handleAction(() => onTriggerSimulation({ type: 'LATE', studentId: selectedStudent, lateMinutes: 22 }))}
                className="btn-secondary flex-1 min-w-[130px]"
                style={{ color: '#fbbf24', borderColor: 'rgba(245, 158, 11, 0.35)', background: 'rgba(245, 158, 11, 0.08)' }}
                title="Emulate face recognized at 09:22 AM (> 5m threshold)"
              >
                <Clock size={14} /> Late Entry (09:22)
              </button>
            </div>
          </div>

          {/* GROUP B: SCHEDULE EVENTS */}
          <div className="sub-panel flex flex-col justify-between gap-3.5">
            <div>
              <div className="flex items-center justify-between gap-2 mb-2">
                <span className="text-xs font-bold text-amber-400 uppercase tracking-wider flex items-center gap-1.5">
                  <Calendar size={14} /> Schedule Events
                </span>
                <span className="text-[10px] text-slate-500 font-mono">TIMETABLE</span>
              </div>
              <p className="text-[11px] text-slate-400">Emulate recognitions across pauses, breaks &amp; holidays.</p>
            </div>

            <div className="flex flex-wrap gap-2.5 pt-1">
              <button
                disabled={busy}
                onClick={() => handleAction(() => onTriggerSimulation({ 
                  type: 'CUSTOM_TIME', 
                  studentId: selectedStudent,
                  timestamp: '2026-08-25T10:45:00',
                  periodId: 'BREAK_1'
                }))}
                className="btn-secondary flex-1 min-w-[120px]"
                style={{ color: '#fdba74', borderColor: 'rgba(251, 146, 60, 0.35)', background: 'rgba(251, 146, 60, 0.08)' }}
                title="Emulate recognition at 10:45 AM during Short Break -> Paused"
              >
                <Coffee size={14} /> Short Break (10:45)
              </button>

              <button
                disabled={busy}
                onClick={() => handleAction(() => onTriggerSimulation({ 
                  type: 'CUSTOM_TIME', 
                  studentId: selectedStudent,
                  timestamp: '2026-08-25T12:50:00',
                  periodId: 'LUNCH'
                }))}
                className="btn-secondary flex-1 min-w-[120px]"
                style={{ color: '#c084fc', borderColor: 'rgba(192, 132, 252, 0.35)', background: 'rgba(192, 132, 252, 0.08)' }}
                title="Emulate recognition at 12:50 PM during Lunch -> Paused"
              >
                <Utensils size={14} /> Lunch Break (12:50)
              </button>

              <button
                disabled={busy}
                onClick={() => handleAction(() => onTriggerSimulation({ 
                  type: 'CUSTOM_TIME', 
                  studentId: selectedStudent,
                  timestamp: '2026-08-15T09:10:00',
                  periodId: 'P1'
                }))}
                className="btn-secondary flex-1 min-w-[120px]"
                style={{ color: '#f43f5e', borderColor: 'rgba(244, 63, 94, 0.35)', background: 'rgba(244, 63, 94, 0.08)' }}
                title="Emulate recognition on 15-Aug Independence Day -> Skipped"
              >
                <Flag size={14} /> Holiday (15-Aug)
              </button>

              <button
                disabled={busy}
                onClick={() => handleAction(() => onTriggerSimulation({ 
                  type: 'CUSTOM_TIME', 
                  studentId: selectedStudent,
                  timestamp: '2026-08-29T09:10:00',
                  periodId: 'P1'
                }))}
                className="btn-secondary flex-1 min-w-[120px]"
                style={{ color: '#38bdf8', borderColor: 'rgba(56, 189, 248, 0.35)', background: 'rgba(56, 189, 248, 0.08)' }}
                title="Emulate recognition on Saturday 29-Aug Special Working Day -> Active"
              >
                <Calendar size={14} /> Special Sat (29-Aug)
              </button>
            </div>
          </div>

          {/* GROUP C: PRESENCE EVENTS */}
          <div className="sub-panel flex flex-col justify-between gap-3.5">
            <div>
              <div className="flex items-center justify-between gap-2 mb-2">
                <span className="text-xs font-bold text-cyan-400 uppercase tracking-wider flex items-center gap-1.5">
                  <RefreshCw size={14} /> Presence Events
                </span>
                <span className="text-[10px] text-slate-500 font-mono">CONTINUOUS VERIFICATION</span>
              </div>
              <p className="text-[11px] text-slate-400">Trigger periodic absence, early exit risk, and presence recovery.</p>
            </div>

            <div className="flex flex-wrap gap-2.5 pt-1">
              <button
                disabled={busy}
                onClick={() => handleAction(() => onTriggerVerification({ type: 'MISS_ONE', studentId: selectedStudent }))}
                className="btn-secondary flex-1 min-w-[125px]"
                style={{ color: '#fde047', borderColor: 'rgba(234, 179, 8, 0.35)', background: 'rgba(234, 179, 8, 0.08)' }}
                title="Periodic check where face is turned away / occluded"
              >
                <AlertTriangle size={14} /> 1 Missed (Unverified)
              </button>

              <button
                disabled={busy}
                onClick={() => handleAction(() => onTriggerVerification({ type: 'MISS_THREE', studentId: selectedStudent }))}
                className="btn-secondary flex-1 min-w-[125px]"
                style={{ color: '#fb7185', borderColor: 'rgba(244, 63, 94, 0.45)', background: 'rgba(244, 63, 94, 0.08)' }}
                title="3 consecutive missed intervals -> Flag Possible Early Exit"
              >
                <ShieldAlert size={14} /> 3 Missed (Possible Exit)
              </button>

              <button
                disabled={busy}
                onClick={() => handleAction(() => onTriggerSimulation({ type: 'RESTORE', studentId: selectedStudent }))}
                className="btn-secondary flex-1 min-w-[125px]"
                style={{ color: '#22d3ee', borderColor: 'rgba(6, 182, 212, 0.35)', background: 'rgba(6, 182, 212, 0.08)' }}
                title="Student re-detected after unverified duration"
              >
                <RefreshCw size={14} /> Presence Restored
              </button>
            </div>
          </div>

          {/* GROUP D: ANOMALY EVENTS */}
          <div className="sub-panel flex flex-col justify-between gap-3.5">
            <div>
              <div className="flex items-center justify-between gap-2 mb-2">
                <span className="text-xs font-bold text-purple-400 uppercase tracking-wider flex items-center gap-1.5">
                  <ShieldAlert size={14} /> Anomaly Events
                </span>
                <span className="text-[10px] text-slate-500 font-mono">SAFETY &amp; CONFIDENCE</span>
              </div>
              <p className="text-[11px] text-slate-400">Trigger low confidence, unlisted faces, and camera failures.</p>
            </div>

            <div className="flex flex-wrap gap-2.5 pt-1">
              <button
                disabled={busy}
                onClick={() => handleAction(() => onTriggerSimulation({ type: 'LOW_CONFIDENCE', studentId: selectedStudent, confidence: 0.62 }))}
                className="btn-secondary flex-1 min-w-[110px]"
                style={{ color: '#a78bfa', borderColor: 'rgba(139, 92, 246, 0.35)', background: 'rgba(139, 92, 246, 0.08)' }}
                title="Confidence 0.62 < 0.80 threshold"
              >
                Low Conf (0.62)
              </button>

              <button
                disabled={busy}
                onClick={() => handleAction(() => onTriggerSimulation({ type: 'UNKNOWN_FACE' }))}
                className="btn-secondary flex-1 min-w-[110px]"
                style={{ color: '#e879f9', borderColor: 'rgba(232, 121, 249, 0.35)', background: 'rgba(232, 121, 249, 0.08)' }}
                title="Unregistered face detected"
              >
                Unknown Face
              </button>

              <button
                disabled={busy}
                onClick={() => handleAction(onCameraToggle)}
                className="btn-secondary flex-1 min-w-[130px]"
                style={{ color: '#f87171', borderColor: 'rgba(248, 113, 113, 0.35)', background: 'rgba(248, 113, 113, 0.08)' }}
                title="Toggle camera offline / trigger heartbeat"
              >
                <VideoOff size={14} /> Toggle Cam Offline
              </button>
            </div>
          </div>

          {/* GROUP E: UTILITY / PIPELINE */}
          <div className="sub-panel flex flex-col justify-between gap-3.5">
            <div>
              <div className="flex items-center justify-between gap-2 mb-2">
                <span className="text-xs font-bold text-sky-400 uppercase tracking-wider flex items-center gap-1.5">
                  <Sparkles size={14} /> Utility
                </span>
                <span className="text-[10px] text-slate-500 font-mono">INGESTION QUALITY</span>
              </div>
              <p className="text-[11px] text-slate-400">Test high-frequency multi-detection bursts and deduplication.</p>
            </div>

            <div className="flex flex-wrap gap-2.5 pt-1">
              <button
                disabled={busy}
                onClick={() => handleAction(() => onTriggerSimulation({ type: 'DUPLICATE', studentId: selectedStudent }))}
                className="btn-secondary flex-1"
                style={{ color: '#38bdf8', borderColor: 'rgba(56, 189, 248, 0.35)', background: 'rgba(56, 189, 248, 0.08)' }}
                title="Fire 3 detections in 2 seconds"
              >
                <Sparkles size={14} /> Bursts (Deduplication)
              </button>
            </div>
          </div>

        </div>

      </div>
    </div>
  );
}
