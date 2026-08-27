import React from 'react';
import { Users, UserCheck, Clock, UserX, AlertTriangle, HelpCircle, Video, TrendingUp } from 'lucide-react';

export default function KPICards({ summary }) {
  if (!summary) {
    return (
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5 sm:gap-6">
        {[...Array(8)].map((_, i) => (
          <div key={i} className="skeleton h-[148px] !rounded-[20px]" />
        ))}
      </div>
    );
  }

  const getAttendanceClass = (pct) => {
    if (pct >= 75) return 'badge-good';
    if (pct >= 65) return 'badge-warning';
    return 'badge-critical';
  };

  const getCamBadgeClass = (status) => {
    if (status === 'ONLINE') return 'badge-online';
    if (status === 'DEGRADED') return 'badge-warning';
    return 'badge-offline';
  };

  const cards = [
    {
      label: 'Total Students',
      value: summary.total_students,
      icon: Users,
      accent: '#818cf8',
      sub: 'Enrolled in CS101'
    },
    {
      label: 'Present',
      value: summary.present_count,
      icon: UserCheck,
      accent: '#60a5fa',
      sub: `${summary.present_count - summary.late_count} On-time arrivals`
    },
    {
      label: 'Late',
      value: summary.late_count,
      icon: Clock,
      accent: '#fbbf24',
      sub: summary.late_count > 0 ? '> 5m after class start' : 'No late arrivals'
    },
    {
      label: 'Presence Unverified',
      value: summary.presence_unverified_count,
      icon: UserX,
      accent: '#eab308',
      sub: 'Occlusion / Turned away'
    },
    {
      label: 'Possible Exit',
      value: summary.possible_exit_count,
      icon: AlertTriangle,
      accent: '#fb7185',
      sub: 'Missed ≥ 3 intervals',
      highlight: summary.possible_exit_count > 0
    },
    {
      label: 'Unknown Faces',
      value: summary.unknown_faces_count,
      icon: HelpCircle,
      accent: '#a78bfa',
      sub: 'Unregistered detections'
    },
    {
      label: 'Camera Status',
      value: summary.camera_status,
      icon: Video,
      accent: summary.camera_status === 'ONLINE' ? '#34d399' : '#fb7185',
      isBadge: true,
      badgeClass: getCamBadgeClass(summary.camera_status),
      sub: 'CAM_01 Room 302'
    },
    {
      label: 'Attendance %',
      value: `${summary.average_attendance_percentage}%`,
      icon: TrendingUp,
      accent: '#22d3ee',
      isBadge: true,
      badgeClass: getAttendanceClass(summary.average_attendance_percentage),
      sub: 'Current Session Average'
    },
  ];

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5 sm:gap-6">
      {cards.map((card, idx) => {
        const Icon = card.icon;
        return (
          <div
            key={idx}
            className="stat-card"
            style={{ '--accent': card.accent, ...(card.highlight ? { borderColor: 'rgba(244, 63, 94, 0.5)' } : {}) }}
          >
            {/* Header: Label + Icon */}
            <div className="flex items-center justify-between gap-3 mb-3">
              <span className="stat-label">{card.label}</span>
              <div className="stat-icon">
                <Icon size={20} />
              </div>
            </div>

            {/* Value / Badge */}
            <div className="my-auto py-1">
              {card.isBadge ? (
                <span className={`badge ${card.badgeClass}`} style={{ fontSize: '0.85rem', padding: '6px 14px' }}>
                  {card.value}
                </span>
              ) : (
                <div className="stat-value font-mono">{card.value}</div>
              )}
            </div>

            {/* Subtitle & Warning Alert */}
            <div className="mt-3 pt-2.5 border-t border-white/[0.05] flex items-center justify-between gap-2">
              <div className="stat-sub">{card.sub}</div>
              {card.highlight && (
                <span className="inline-flex items-center gap-1 text-[11px] font-bold text-rose-400 shrink-0">
                  <AlertTriangle size={12} /> Flagged
                </span>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
