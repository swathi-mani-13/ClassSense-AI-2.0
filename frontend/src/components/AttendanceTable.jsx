import React, { useState } from 'react';
import { Search, Eye, UserCheck, AlertTriangle, Clock, Users } from 'lucide-react';

export default function AttendanceTable({ students, onSelectStudent }) {
  const [searchTerm, setSearchTerm] = useState('');
  const [filterStatus, setFilterStatus] = useState('ALL');

  const filtered = (students || []).filter(s => {
    const matchesSearch = 
      s.student_name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      s.student_id.toLowerCase().includes(searchTerm.toLowerCase());
    
    if (!matchesSearch) return false;

    if (filterStatus === 'ALL') return true;
    if (filterStatus === 'LATE') return s.entry_status === 'LATE';
    if (filterStatus === 'UNVERIFIED') return s.presence_status === 'PRESENCE_UNVERIFIED';
    if (filterStatus === 'EXIT') return s.possible_exit || s.presence_status === 'PRESENCE_EXCEPTION';
    if (filterStatus === 'RESTORED') return s.presence_status === 'PRESENCE_RESTORED';
    if (filterStatus === 'ON_TIME') return s.entry_status === 'ON_TIME';
    return true;
  });

  const getPresenceBadge = (presenceStatus, possibleExit) => {
    if (possibleExit || presenceStatus === 'PRESENCE_EXCEPTION') {
      return <span className="badge badge-exit">POSSIBLE EXIT</span>;
    }
    if (presenceStatus === 'PRESENCE_RESTORED') {
      return <span className="badge badge-restored">RESTORED</span>;
    }
    if (presenceStatus === 'PRESENCE_UNVERIFIED') {
      return <span className="badge badge-unverified">UNVERIFIED</span>;
    }
    return <span className="badge badge-present">PRESENT</span>;
  };

  const getEntryBadge = (entryStatus, lateMinutes, firstDetectedAt) => {
    const timeStr = firstDetectedAt ? new Date(firstDetectedAt).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '--:--';
    if (entryStatus === 'LATE') {
      return (
        <span className="badge badge-late" title={`Late by ${lateMinutes} min`}>
          <Clock size={12} /> {timeStr} ({lateMinutes}m)
        </span>
      );
    }
    return (
      <span className="badge badge-good">
        {timeStr}
      </span>
    );
  };

  return (
    <div className="glass-panel p-6 sm:p-7 flex flex-col h-full">
      {/* 1. Section Header Area */}
      <div className="mb-6">
        <div className="flex items-center gap-3.5">
          <span className="stat-icon !w-11 !h-11 !rounded-2xl" style={{ '--accent': 'var(--accent-primary)' }}>
            <UserCheck size={20} />
          </span>
          <div>
            <h2 className="text-base sm:text-lg font-extrabold text-white tracking-tight">
              Classroom Attendance &amp; Presence Roster
            </h2>
            <p className="text-xs sm:text-sm text-slate-400 mt-1">
              Real-time continuous presence verification • Click any student row to view full session timeline
            </p>
          </div>
        </div>
      </div>

      {/* 2. Search & Status Filter Controls (Clear Separation) */}
      <div className="flex flex-wrap items-center justify-between gap-4 mb-6">
        {/* Search Bar */}
        <div className="relative flex-1 min-w-[240px] max-w-md">
          <Search size={16} className="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-500 pointer-events-none" />
          <input
            type="text"
            placeholder="Search by student name or ID..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="form-input !h-10 !pl-10 !text-sm"
          />
        </div>

        {/* Filter Pills */}
        <div className="seg">
          {['ALL', 'ON_TIME', 'LATE', 'UNVERIFIED', 'RESTORED', 'EXIT'].map(status => (
            <button
              key={status}
              onClick={() => setFilterStatus(status)}
              className={`seg-item ${filterStatus === status ? 'seg-item-active' : ''}`}
            >
              {status.replace('_', ' ')}
            </button>
          ))}
        </div>
      </div>

      {/* 3. Table Container with spacious layout */}
      <div className="overflow-x-auto flex-1 rounded-2xl border border-white/[0.07] bg-black/20">
        <table className="data-table min-w-[900px]">
          <thead>
            <tr>
              <th className="!py-4 !px-5">Student</th>
              <th className="!py-4 !px-4">Student ID</th>
              <th className="!py-4 !px-4">Entry Time</th>
              <th className="!py-4 !px-4">Attendance</th>
              <th className="!py-4 !px-4">Presence Status</th>
              <th className="!py-4 !px-4">Last Seen</th>
              <th className="!py-4 !px-4">Alert</th>
              <th className="!py-4 !px-5 !text-right">Timeline</th>
            </tr>
          </thead>
          <tbody>
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={8}>
                  <div className="empty-state !py-12">
                    <Users size={32} className="text-slate-600 mb-3 mx-auto" />
                    <p className="text-sm font-semibold text-slate-400">No students matching criteria or no recognitions yet</p>
                    <span className="block mt-1.5 text-xs text-slate-500">
                      Use the Simulator controls above to trigger attendance events and presence intervals.
                    </span>
                  </div>
                </td>
              </tr>
            ) : (
              filtered.map((s) => {
                const lastSeenStr = s.last_detected_at 
                  ? new Date(s.last_detected_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
                  : '--:--';

                return (
                  <tr
                    key={s.id || s.student_id}
                    onClick={() => onSelectStudent(s.student_id)}
                    className="cursor-pointer group hover:bg-white/[0.04] transition-colors"
                  >
                    {/* Student Avatar + Name */}
                    <td className="!py-4.5 !px-5 font-bold text-white">
                      <div className="flex items-center gap-3.5">
                        <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500 to-cyan-500 flex items-center justify-center text-sm font-extrabold text-white shadow-md shadow-indigo-500/25 shrink-0 group-hover:scale-105 transition-transform">
                          {s.student_name.charAt(0)}
                        </div>
                        <span className="text-[14px] tracking-tight">{s.student_name}</span>
                      </div>
                    </td>

                    {/* ID */}
                    <td className="!py-4.5 !px-4 font-mono text-slate-400 text-[13px]">
                      {s.student_id}
                    </td>

                    {/* Entry Badge */}
                    <td className="!py-4.5 !px-4">
                      {getEntryBadge(s.entry_status, s.late_minutes, s.first_detected_at)}
                    </td>

                    {/* Attendance Status */}
                    <td className="!py-4.5 !px-4">
                      <span className="badge badge-present">
                        {s.attendance_status}
                      </span>
                    </td>

                    {/* Presence Status */}
                    <td className="!py-4.5 !px-4">
                      {getPresenceBadge(s.presence_status, s.possible_exit)}
                    </td>

                    {/* Last Seen */}
                    <td className="!py-4.5 !px-4 font-mono text-slate-400 text-[13px]">
                      {lastSeenStr}
                    </td>

                    {/* Alert Flag */}
                    <td className="!py-4.5 !px-4">
                      {s.possible_exit ? (
                        <span className="badge badge-exit">
                          <AlertTriangle size={12} /> Early Exit Risk
                        </span>
                      ) : s.presence_status === 'PRESENCE_UNVERIFIED' ? (
                        <span className="badge badge-unverified">
                          Unverified
                        </span>
                      ) : (
                        <span className="text-slate-500 text-xs font-mono">Normal</span>
                      )}
                    </td>

                    {/* View Button */}
                    <td className="!py-4.5 !px-5 text-right">
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          onSelectStudent(s.student_id);
                        }}
                        className="btn-secondary !py-2 !px-3.5 !text-xs !rounded-xl group-hover:border-indigo-400/40"
                      >
                        <Eye size={13} /> View
                      </button>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
