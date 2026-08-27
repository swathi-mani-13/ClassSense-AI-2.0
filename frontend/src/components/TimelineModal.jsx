import React, { useEffect, useState } from 'react';
import { X, Clock, Calendar, CheckCircle2, Award } from 'lucide-react';

export default function TimelineModal({ studentId, onClose, apiUrl }) {
  const [timelineData, setTimelineData] = useState(null);
  const [percentageData, setPercentageData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!studentId) return;

    const fetchData = async () => {
      setLoading(true);
      try {
        const [tlRes, pctRes] = await Promise.all([
          fetch(`${apiUrl}/student/${studentId}/timeline`),
          fetch(`${apiUrl}/student/${studentId}/percentage`)
        ]);

        if (tlRes.ok) {
          const tl = await tlRes.json();
          setTimelineData(tl);
        }
        if (pctRes.ok) {
          const pct = await pctRes.json();
          setPercentageData(pct);
        }
      } catch (err) {
        console.error('Failed to fetch student timeline', err);
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, [studentId, apiUrl]);

  if (!studentId) return null;

  const getBadgeComponent = (badge) => {
    switch (badge) {
      case 'PRESENT':
        return <span className="badge badge-present">PRESENT</span>;
      case 'LATE':
        return <span className="badge badge-late">LATE</span>;
      case 'UNVERIFIED':
        return <span className="badge badge-unverified">UNVERIFIED</span>;
      case 'RESTORED':
        return <span className="badge badge-restored">RESTORED</span>;
      case 'POSSIBLE EXIT':
        return <span className="badge badge-exit">POSSIBLE EXIT</span>;
      default:
        return <span className="badge badge-good">{badge}</span>;
    }
  };

  const getPercentageClassificationBadge = (cls) => {
    if (cls === 'GOOD') return <span className="badge badge-good">GOOD (≥ 75%)</span>;
    if (cls === 'WARNING') return <span className="badge badge-warning">WARNING (65-74%)</span>;
    return <span className="badge badge-critical">CRITICAL (&lt; 65%)</span>;
  };

  return (
    <div
      className="fixed inset-0 z-[1000] bg-black/75 backdrop-blur-md flex items-center justify-center p-4 sm:p-6 animate-fadeIn"
      onClick={onClose}
    >
      <div
        className="w-full max-w-2xl max-h-[90vh] flex flex-col overflow-hidden rounded-3xl border border-white/15 bg-[#0d121d] shadow-2xl animate-scaleIn"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Modal Header — Student Profile */}
        <div className="px-6 py-5 border-b border-white/[0.07] flex justify-between items-center gap-4 bg-gradient-to-r from-indigo-500/10 via-transparent to-cyan-500/10">
          <div className="flex items-center gap-4 min-w-0">
            <div className="w-12 h-12 rounded-2xl bg-gradient-to-br from-indigo-500 to-cyan-500 flex items-center justify-center text-lg font-extrabold text-white shadow-lg shadow-indigo-500/30 shrink-0">
              {(timelineData?.student_name || studentId).charAt(0)}
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
                <h2 className="text-xl font-extrabold text-white truncate">
                  {timelineData?.student_name || `Student ${studentId}`}
                </h2>
                <span className="badge badge-info" style={{ fontFamily: 'var(--font-mono)' }}>
                  {studentId}
                </span>
              </div>
              <p className="text-xs text-slate-400 mt-1">
                Presence verification stream • Class {timelineData?.class_id || 'CS101'} - Period {timelineData?.period_id || 'P1'}
              </p>
            </div>
          </div>
          <button onClick={onClose} className="btn-icon !w-9 !h-9 !rounded-full shrink-0" title="Close timeline">
            <X size={16} />
          </button>
        </div>

        {/* Modal Body */}
        <div className="p-6 overflow-y-auto flex-1">
          {loading ? (
            <div className="flex flex-col items-center justify-center gap-3 py-14 text-slate-400 text-sm">
              <span className="w-9 h-9 rounded-full border-2 border-white/10 border-t-indigo-400 animate-spin" />
              Loading presence telemetry...
            </div>
          ) : (
            <>
              {/* Top Stats Overview — Student Attendance Cards */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-7">
                {/* Attendance % Metric Card with Progress Bar */}
                <div
                  className="stat-card !p-4 sm:col-span-1"
                  style={{ '--accent': '#22d3ee' }}
                >
                  <div className="flex items-center justify-between gap-2 mb-2">
                    <span className="stat-label !text-[10px]">Overall Attendance</span>
                    <Award size={16} style={{ color: '#22d3ee' }} />
                  </div>
                  <div className="stat-value font-mono mb-1">
                    {percentageData?.attendance_percentage || 0}%
                  </div>
                  <div className="progress-track my-2.5" role="progressbar" aria-valuenow={percentageData?.attendance_percentage || 0}>
                    <div className="progress-bar" style={{ width: `${Math.min(percentageData?.attendance_percentage || 0, 100)}%` }} />
                  </div>
                  <div className="mt-2.5">
                    {getPercentageClassificationBadge(percentageData?.status_classification)}
                  </div>
                  <div className="stat-sub mt-2">
                    Present: {percentageData?.present_days || 0} • Working Days: {percentageData?.working_days || 80}
                  </div>
                </div>

                {/* Entry Status Card */}
                <div className="stat-card !p-4" style={{ '--accent': '#fbbf24' }}>
                  <div className="flex items-center justify-between gap-2 mb-2">
                    <span className="stat-label !text-[10px]">Entry Status</span>
                    <Clock size={16} style={{ color: '#fbbf24' }} />
                  </div>
                  <div className="text-lg font-bold text-white leading-snug mt-1">
                    {timelineData?.entry_status === 'LATE' ? `Late (${timelineData.late_minutes}m)` : 'On Time'}
                  </div>
                  <div className="stat-sub mt-auto pt-3">
                    First seen: {timelineData?.first_detected_at ? new Date(timelineData.first_detected_at).toLocaleTimeString() : 'N/A'}
                  </div>
                </div>

                {/* Current Presence Status Card */}
                <div className="stat-card !p-4" style={{ '--accent': '#34d399' }}>
                  <div className="flex items-center justify-between gap-2 mb-2">
                    <span className="stat-label !text-[10px]">Current Presence</span>
                    <CheckCircle2 size={16} style={{ color: '#34d399' }} />
                  </div>
                  <div className="mt-1.5">
                    {getBadgeComponent(
                      timelineData?.possible_exit ? 'POSSIBLE EXIT' :
                      timelineData?.current_presence_status === 'PRESENCE_RESTORED' ? 'RESTORED' :
                      timelineData?.current_presence_status === 'PRESENCE_UNVERIFIED' ? 'UNVERIFIED' : 'PRESENT'
                    )}
                  </div>
                  <div className="stat-sub mt-auto pt-3">
                    {timelineData?.possible_exit ? 'Safety warning: Possible turn-away/exit' : 'Continuous monitoring active'}
                  </div>
                </div>
              </div>

              {/* Visual Presence Verification Timeline */}
              <div>
                <h3 className="text-[15px] font-bold text-white mb-5 flex items-center gap-2">
                  <span className="stat-icon !w-8 !h-8 !rounded-lg" style={{ '--accent': 'var(--accent-primary)' }}>
                    <Calendar size={15} />
                  </span>
                  Presence Verification Timeline
                </h3>

                {(!timelineData?.timeline || timelineData.timeline.length === 0) ? (
                  <div className="empty-state !py-7 bg-black/20 rounded-xl border border-white/[0.05]">
                    <Calendar size={24} />
                    No presence interval events recorded for this session yet.
                  </div>
                ) : (
                  <div className="relative pl-9 flex flex-col gap-6 before:content-[''] before:absolute before:left-[11px] before:top-2 before:bottom-2 before:w-[2px] before:bg-gradient-to-b before:from-indigo-500/50 before:via-indigo-500/20 before:to-transparent before:rounded-full">
                    {timelineData.timeline.map((evt, idx) => {
                      const dotColor = evt.status_badge === 'PRESENT' ? '#3b82f6' :
                        evt.status_badge === 'LATE' ? '#f59e0b' :
                        evt.status_badge === 'UNVERIFIED' ? '#eab308' :
                        evt.status_badge === 'RESTORED' ? '#06b6d4' : '#f43f5e';

                      return (
                        <div key={idx} className="relative animate-slideUp" style={{ animationDelay: `${idx * 40}ms` }}>
                          {/* Bullet Dot */}
                          <span
                            className="tl-dot absolute -left-[34px] top-1"
                            style={{ background: dotColor, color: dotColor }}
                          />

                          <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 mb-1">
                            <span className="font-mono font-bold text-[15px] text-white tracking-tight">
                              {evt.time_str}
                            </span>
                            {getBadgeComponent(evt.status_badge)}
                            <span className="text-[11px] text-slate-500 font-mono">
                              {evt.camera_id}{evt.confidence ? ` • ${(evt.confidence * 100).toFixed(0)}% conf` : ''}
                            </span>
                          </div>

                          <div className="text-[13px] text-slate-300 leading-relaxed">
                            {evt.details || evt.event_type}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* Safe Terminology Notice */}
              <div className="mt-7 px-4 py-3.5 rounded-2xl bg-indigo-500/[0.07] border border-indigo-500/20 text-xs text-slate-300 leading-relaxed">
                <strong className="text-white">System Notice:</strong> Unverified detections reflect temporary occlusion, turn-away, or lighting variance. The system flags <em className="text-indigo-200 not-italic font-semibold">"Possible Early Exit"</em> rather than definitive departure.
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
