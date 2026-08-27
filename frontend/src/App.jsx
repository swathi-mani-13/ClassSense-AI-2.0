import React, { useState, useEffect, useRef } from 'react';
import {
  Sliders, RefreshCw, Radio,
  Layers,
  Calendar as CalendarIcon,
  Clock, Coffee, Utensils, Flag, Settings, Activity, ShieldAlert
} from 'lucide-react';

import KPICards from './components/KPICards';
import AttendanceTable from './components/AttendanceTable';
import AnomaliesPanel from './components/AnomaliesPanel';
import SimulatorBar from './components/SimulatorBar';
import TimelineModal from './components/TimelineModal';
import ConfigModal from './components/ConfigModal';
import CameraStatusWidget from './components/CameraStatusWidget';
import ScheduleAdminModal from './components/ScheduleAdminModal';
import MonthlyCalendarView from './components/MonthlyCalendarView';

const API_BASE = 'http://localhost:8000/api/attendance';
const API_SCHEDULE = 'http://localhost:8000/api/schedule';
const WS_BASE = 'ws://localhost:8000/ws/attendance';

export default function App() {
  const [activeTab, setActiveTab] = useState('live'); // 'live', 'monthly', 'schedule_admin'

  const [summary, setSummary] = useState(null);
  const [anomalies, setAnomalies] = useState([]);
  const [cameras, setCameras] = useState([]);
  const [currentSchedule, setCurrentSchedule] = useState(null);
  const [selectedStudentId, setSelectedStudentId] = useState(null);
  
  const [showConfig, setShowConfig] = useState(false);
  const [showScheduleAdmin, setShowScheduleAdmin] = useState(false);
  const [wsConnected, setWsConnected] = useState(false);
  const [recentEvents, setRecentEvents] = useState([]);
  const [currentTime, setCurrentTime] = useState(new Date().toLocaleTimeString());

  const wsRef = useRef(null);

  // Fetch initial summary, anomalies, camera status, and active schedule
  const refreshData = async () => {
    try {
      const [sumRes, anomRes, camRes, schedRes] = await Promise.all([
        fetch(`${API_BASE}/summary?class_id=CS101&period_id=P1`),
        fetch(`${API_BASE}/anomalies?class_id=CS101`),
        fetch(`${API_BASE}/camera/status`),
        fetch(`${API_SCHEDULE}/current?class_id=CS101`)
      ]);

      if (sumRes.ok) setSummary(await sumRes.json());
      if (anomRes.ok) setAnomalies(await anomRes.json());
      if (camRes.ok) setCameras(await camRes.json());
      if (schedRes.ok) setCurrentSchedule(await schedRes.json());
    } catch (err) {
      console.error('Failed to fetch attendance state', err);
    }
  };

  // Clock interval
  useEffect(() => {
    const timer = setInterval(() => {
      setCurrentTime(new Date().toLocaleTimeString());
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  // Initial fetch and polling fallback
  useEffect(() => {
    refreshData();
    const pollTimer = setInterval(refreshData, 5000);
    return () => clearInterval(pollTimer);
  }, []);

  // WebSocket Connection
  useEffect(() => {
    let ws;
    const connectWs = () => {
      try {
        ws = new WebSocket(WS_BASE);
        wsRef.current = ws;

        ws.onopen = () => {
          setWsConnected(true);
          console.log('Connected to Stage 4 Attendance WebSocket');
        };

        ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            setRecentEvents(prev => [data, ...prev.slice(0, 7)]);
            refreshData();
          } catch (e) {
            console.error('WS Parse Error', e);
          }
        };

        ws.onclose = () => {
          setWsConnected(false);
          setTimeout(connectWs, 3000);
        };

        ws.onerror = () => {
          setWsConnected(false);
        };
      } catch (err) {
        console.error('WS connection failure', err);
      }
    };

    connectWs();
    return () => {
      if (ws) ws.close();
    };
  }, []);

  // Simulator Trigger Actions
  const handleTriggerSimulation = async ({ type, studentId, lateMinutes, confidence, timestamp, periodId }) => {
    let endpoint = `${API_BASE}/event`;
    let body = {
      student_id: studentId || '23CS001',
      class_id: 'CS101',
      period_id: periodId || 'P1',
      camera_id: 'CAM_01',
      confidence: confidence || 0.94,
      timestamp: timestamp || new Date().toISOString()
    };

    if (type === 'ON_TIME') {
      body.timestamp = '2026-08-25T09:02:00';
    } else if (type === 'LATE') {
      body.timestamp = '2026-08-25T09:22:00';
    } else if (type === 'UNKNOWN_FACE') {
      body.student_id = null;
      body.confidence = 0.55;
    } else if (type === 'LOW_CONFIDENCE') {
      body.confidence = confidence || 0.62;
    } else if (type === 'RESTORE') {
      body.timestamp = '2026-08-25T09:50:00';
    }

    if (type === 'DUPLICATE') {
      await fetch(endpoint, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      await fetch(endpoint, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      await fetch(endpoint, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    } else {
      await fetch(endpoint, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    }

    refreshData();
  };

  const handleTriggerVerification = async ({ type, studentId }) => {
    if (type === 'MISS_THREE') {
      for (let i = 0; i < 3; i++) {
        await fetch(`${API_BASE}/verify-presence`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ class_id: 'CS101', period_id: 'P1' })
        });
      }
    } else {
      await fetch(`${API_BASE}/verify-presence`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ class_id: 'CS101', period_id: 'P1' })
      });
    }
    refreshData();
  };

  const handleCameraToggle = async () => {
    const isOnline = cameras[0]?.status === 'ONLINE';
    const newStatus = isOnline ? 'OFFLINE' : 'ONLINE';
    await fetch(`${API_BASE}/camera/heartbeat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        camera_id: 'CAM_01',
        name: 'Front Wide-Angle AI Cam',
        location: 'Room 302 - Front Center',
        status: newStatus
      })
    });
    refreshData();
  };

  const handleResolveAnomaly = async (eventId) => {
    await fetch(`${API_BASE}/anomalies/${eventId}/resolve`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ resolved_by: 'Prof. Alan Turing', notes: 'Verified via manual check' })
    });
    refreshData();
  };

  const getSchedulePill = () => {
    if (!currentSchedule) return null;
    const type = currentSchedule.current_schedule_type;
    const isWorking = currentSchedule.is_working_day;
    const slot = currentSchedule.current_slot;

    if (!isWorking) {
      return (
        <div className="flex items-center gap-2 px-3.5 py-1.5 rounded-xl bg-slate-800/90 border border-slate-700 text-xs font-semibold text-slate-300">
          <Flag className="w-4 h-4 text-rose-400" />
          <span>{currentSchedule.holiday_name || currentSchedule.date_status}</span>
          <span className="text-[10px] text-slate-400 font-mono font-bold">• PAUSED</span>
        </div>
      );
    }

    if (type === 'BREAK') {
      return (
        <div className="flex items-center gap-2 px-3.5 py-1.5 rounded-xl bg-amber-500/20 border border-amber-500/40 text-xs font-semibold text-amber-300 animate-pulse">
          <Coffee className="w-4 h-4" />
          <span>{slot?.name || 'Break'} ({slot?.start_time.slice(0,5)} - {slot?.end_time.slice(0,5)})</span>
          <span className="text-[10px] text-amber-400 font-mono font-bold">• PAUSED</span>
        </div>
      );
    }

    if (type === 'LUNCH') {
      return (
        <div className="flex items-center gap-2 px-3.5 py-1.5 rounded-xl bg-purple-500/20 border border-purple-500/40 text-xs font-semibold text-purple-300 animate-pulse">
          <Utensils className="w-4 h-4" />
          <span>{slot?.name || 'Lunch'} ({slot?.start_time.slice(0,5)} - {slot?.end_time.slice(0,5)})</span>
          <span className="text-[10px] text-purple-400 font-mono font-bold">• PAUSED</span>
        </div>
      );
    }

    if (type === 'CLASS') {
      return (
        <div className="flex items-center gap-2 px-3.5 py-1.5 rounded-xl bg-emerald-500/20 border border-emerald-500/40 text-xs font-semibold text-emerald-300">
          <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-ping" />
          <span>{slot?.name || 'Class'} ({slot?.start_time.slice(0,5)} - {slot?.end_time.slice(0,5)})</span>
          <span className="text-[10px] text-emerald-400 font-mono font-bold">• ACTIVE</span>
        </div>
      );
    }

    return (
      <div className="flex items-center gap-2 px-3.5 py-1.5 rounded-xl bg-slate-800/90 border border-slate-700 text-xs font-semibold text-slate-400">
        <Clock className="w-4 h-4" />
        <span>{type || 'Closed'}</span>
      </div>
    );
  };

  return (
    <div className="min-h-screen max-w-[1680px] mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">

      {/* 1. TOP HEADER SECTION */}
      <header className="glass-panel p-6 sm:px-8 sm:py-6 flex flex-wrap items-center justify-between gap-x-8 gap-y-5">
        {/* Brand */}
        <div className="flex items-center gap-4 min-w-0">
          <div className="w-13 h-13 rounded-2xl bg-gradient-to-br from-indigo-500 to-cyan-500 flex items-center justify-center shadow-lg shadow-indigo-500/30 shrink-0">
            <Layers size={26} color="#fff" />
          </div>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-3">
              <h1 className="text-lg sm:text-xl font-extrabold text-white tracking-tight leading-tight">
                Classroom Attendance &amp; Presence Engine
              </h1>
              <span className="badge badge-good" style={{ fontSize: '0.66rem', padding: '4px 11px' }}>
                STAGE 4 ACTIVE
              </span>
            </div>
            <p className="text-xs sm:text-sm text-slate-400 mt-1">
              Configurable Academic Timetables • Real-Time Attendance • Presence Verification
            </p>
          </div>
        </div>

        {/* Center Real-Time Schedule Pill & IST Clock */}
        <div className="flex items-center justify-between lg:justify-start gap-4 bg-black/35 border border-white/10 rounded-2xl px-5 py-3 w-full lg:w-auto order-3 lg:order-none shadow-inner">
          {getSchedulePill()}
          <div className="hidden sm:block w-px h-6 bg-white/10 mx-1" />
          <div className="font-mono text-sm text-sky-400 font-bold whitespace-nowrap">
            {currentTime} <span className="text-xs text-slate-500 font-normal ml-0.5">IST</span>
          </div>
        </div>

        {/* Right Controls */}
        <div className="flex items-center gap-3 order-2">
          {/* WebSocket Live Status */}
          <div
            className={`live-chip border ${wsConnected ? 'bg-emerald-500/10 border-emerald-500/35 text-emerald-300' : 'bg-rose-500/10 border-rose-500/35 text-rose-300'}`}
            title={wsConnected ? 'Realtime WebSocket connected' : 'Reconnecting to realtime feed'}
          >
            <div className={`pulse-dot ${wsConnected ? 'online' : ''}`} style={{ background: wsConnected ? '#10b981' : '#f43f5e' }} />
            {wsConnected ? 'LIVE FEED' : 'CONNECTING'}
          </div>

          <button onClick={() => setShowScheduleAdmin(true)} className="btn-secondary" title="Manage Timetable & Holidays">
            <CalendarIcon size={16} className="text-cyan-400" />
            <span className="hidden md:inline">Schedule Admin</span>
            <span className="md:hidden">Admin</span>
          </button>

          <button onClick={() => setShowConfig(true)} className="btn-secondary" title="Engine Thresholds Configuration">
            <Sliders size={16} />
            <span className="hidden md:inline">Thresholds</span>
          </button>

          <button onClick={refreshData} className="btn-icon" title="Refresh live state">
            <RefreshCw size={16} />
          </button>
        </div>
      </header>

      {/* 2. MAIN TOP NAVIGATION TABS */}
      <nav className="nav-rail w-full sm:w-fit sm:max-w-full" aria-label="Stage 4 sections">
        <button
          onClick={() => setActiveTab('live')}
          className={`nav-tab ${activeTab === 'live' ? 'nav-tab-active' : ''}`}
        >
          <Radio size={17} /> Classroom Live Monitor
        </button>

        <button
          onClick={() => setActiveTab('monthly')}
          className={`nav-tab ${activeTab === 'monthly' ? 'nav-tab-active' : ''}`}
        >
          <CalendarIcon size={17} /> Monthly Attendance &amp; Calendar
        </button>

        <button
          onClick={() => setShowScheduleAdmin(true)}
          className="nav-tab"
        >
          <Settings size={17} className="text-indigo-300" /> Timetable &amp; Holiday Admin
        </button>
      </nav>

      {/* TAB 1: LIVE CLASSROOM MONITOR */}
      {activeTab === 'live' && (
        <div className="space-y-8">
          
          {/* Section A: Statistics Cards */}
          <section aria-label="Key Performance Indicators">
            <KPICards summary={summary} />
          </section>

          {/* Section B: Vision Pipeline & Timetable Event Simulator */}
          <section aria-label="Stages 1-3 Simulator Controls">
            <SimulatorBar
              onTriggerSimulation={handleTriggerSimulation}
              onTriggerVerification={handleTriggerVerification}
              onCameraToggle={handleCameraToggle}
            />
          </section>

          {/* Section C: Main 2-Column Grid (Attendance Roster + Anomaly & Telemetry) */}
          <section aria-label="Attendance Roster and Anomaly Center">
            <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1.8fr)_minmax(0,1fr)] gap-8 items-start">
              
              {/* Left Column: Attendance Roster */}
              <div className="min-w-0">
                <AttendanceTable
                  students={summary?.students}
                  onSelectStudent={(id) => setSelectedStudentId(id)}
                />
              </div>

              {/* Right Column: Anomaly Center & Telemetry Feed (Clearly separated) */}
              <div className="flex flex-col gap-8 min-w-0">
                
                {/* 1. Anomaly & Exception Center */}
                <div className="h-[460px]">
                  <AnomaliesPanel
                    anomalies={anomalies}
                    onResolveAnomaly={handleResolveAnomaly}
                    apiUrl={API_BASE}
                  />
                </div>

                {/* 2. Real-Time Telemetry Feed (Separate Card) */}
                <div className="glass-panel p-6 sm:p-7">
                  <div className="flex items-center justify-between gap-4 mb-5">
                    <div className="flex items-center gap-3">
                      <span className="stat-icon !w-10 !h-10 !rounded-xl" style={{ '--accent': 'var(--accent-emerald)' }}>
                        <Radio size={16} />
                      </span>
                      <div>
                        <h3 className="text-base font-bold text-white">Stage 4 Telemetry Feed</h3>
                        <p className="text-xs text-slate-400 mt-0.5">Live Ingestion Event Stream</p>
                      </div>
                    </div>
                    <span className="badge badge-info" style={{ fontSize: '0.66rem' }}>
                      REAL-TIME
                    </span>
                  </div>

                  {recentEvents.length === 0 ? (
                    <div className="empty-state !py-8 !text-xs bg-black/15 rounded-2xl border border-white/[0.05]">
                      <Activity size={24} className="mb-2 mx-auto text-slate-600" />
                      Awaiting upstream recognition events...
                      <span className="block mt-1 text-slate-500">Trigger events in the simulator above.</span>
                    </div>
                  ) : (
                    <div className="space-y-2.5 max-h-[220px] overflow-y-auto pr-1">
                      {recentEvents.map((evt, idx) => (
                        <div
                          key={idx}
                          className="flex items-center justify-between gap-3 bg-black/30 hover:bg-black/45 border border-white/[0.05] transition-colors p-3 rounded-xl font-mono text-xs"
                        >
                          <span className="text-sky-400 font-bold shrink-0">{evt.type}</span>
                          <span className="text-slate-200 truncate flex-1 text-right">
                            {evt.data?.student_name || evt.data?.student_id || evt.data?.status || 'Event Processed'}
                          </span>
                          <span className="text-slate-400 text-[11px] whitespace-nowrap pl-2 border-l border-white/[0.08]">
                            {new Date(evt.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

              </div>
            </div>
          </section>

          {/* Section D: Camera Health & Vision Telemetry */}
          <section aria-label="Camera Health Telemetry">
            <CameraStatusWidget cameras={cameras} />
          </section>

        </div>
      )}

      {/* TAB 2: MONTHLY ATTENDANCE & CALENDAR VIEW */}
      {activeTab === 'monthly' && (
        <MonthlyCalendarView />
      )}

      {/* Presence Timeline Modal */}
      {selectedStudentId && (
        <TimelineModal
          studentId={selectedStudentId}
          onClose={() => setSelectedStudentId(null)}
          apiUrl={API_BASE}
        />
      )}

      {/* Thresholds Config Modal */}
      {showConfig && (
        <ConfigModal
          onClose={() => {
            setShowConfig(false);
            refreshData();
          }}
          apiUrl={API_BASE}
        />
      )}

      {/* Schedule & Timetable Admin Modal */}
      <ScheduleAdminModal
        isOpen={showScheduleAdmin}
        onClose={() => {
          setShowScheduleAdmin(false);
          refreshData();
        }}
        onUpdated={refreshData}
      />

    </div>
  );
}
