import React, { useState, useEffect } from 'react';
import { 
  Calendar as CalendarIcon, ChevronLeft, ChevronRight, User, CheckCircle2, 
  XCircle, Clock, AlertTriangle, Info, School, Award, Sparkles, X, BookOpen, Coffee, Utensils
} from 'lucide-react';

const API_SCHEDULE = 'http://localhost:8000/api/schedule';

const MONTH_NAMES = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December'
];

const STUDENTS = [
  { id: '23CS001', name: 'Harris Vance' },
  { id: '23CS002', name: 'Elena Rostova' },
  { id: '23CS003', name: 'Marcus Chen' },
  { id: '23CS004', name: 'Amina Al-Mansoor' },
  { id: '23CS005', name: 'Devin Wright' },
  { id: '23CS006', name: 'Priya Sharma' },
  { id: '23CS007', name: 'Lucas Silva' },
  { id: '23CS008', name: 'Sophia Müller' },
];

export default function MonthlyCalendarView() {
  const [selectedYear, setSelectedYear] = useState(2026);
  const [selectedMonth, setSelectedMonth] = useState(8); // August (1-indexed)
  const [selectedStudent, setSelectedStudent] = useState('23CS001');
  const [classId, setClassId] = useState('CS101');
  
  const [monthlyData, setMonthlyData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const [selectedDayDetail, setSelectedDayDetail] = useState(null);
  const [dayScheduleSlots, setDayScheduleSlots] = useState([]);
  const [loadingDaySlots, setLoadingDaySlots] = useState(false);

  // Fetch monthly attendance report
  const fetchMonthlyData = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(
        `${API_SCHEDULE}/monthly-attendance?student_id=${selectedStudent}&year=${selectedYear}&month=${selectedMonth}&class_id=${classId}`
      );
      if (res.ok) {
        const data = await res.json();
        setMonthlyData(data);
      } else {
        setError('Failed to fetch monthly attendance data');
      }
    } catch (err) {
      console.error(err);
      setError('Server connection error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchMonthlyData();
  }, [selectedYear, selectedMonth, selectedStudent, classId]);

  // Handle Month Navigation
  const handlePrevMonth = () => {
    if (selectedMonth === 1) {
      setSelectedMonth(12);
      setSelectedYear(prev => prev - 1);
    } else {
      setSelectedMonth(prev => prev - 1);
    }
  };

  const handleNextMonth = () => {
    if (selectedMonth === 12) {
      setSelectedMonth(1);
      setSelectedYear(prev => prev + 1);
    } else {
      setSelectedMonth(prev => prev + 1);
    }
  };

  // Handle Day Click
  const handleDayClick = async (day) => {
    setSelectedDayDetail(day);
    setLoadingDaySlots(true);
    try {
      const res = await fetch(`${API_SCHEDULE}/date/${day.date}?class_id=${classId}`);
      if (res.ok) {
        const data = await res.json();
        setDayScheduleSlots(data.timetable || []);
      }
    } catch (e) {
      console.error(e);
    } finally {
      setLoadingDaySlots(false);
    }
  };

  // Helper for status badge color & label
  const getDayIndicator = (day) => {
    if (day.date_status === 'HOLIDAY') {
      return {
        bg: 'bg-slate-800/80 border-slate-700',
        dot: 'bg-slate-300',
        text: 'text-slate-300',
        badge: 'Holiday',
        badgeClass: 'bg-slate-700/80 text-slate-200'
      };
    }
    if (day.date_status === 'WEEKEND') {
      return {
        bg: 'bg-slate-950/40 border-slate-900',
        dot: 'bg-slate-600',
        text: 'text-slate-500',
        badge: 'Weekend',
        badgeClass: 'bg-slate-800 text-slate-400'
      };
    }
    if (day.date_status === 'SPECIAL_WORKING_DAY') {
      return {
        bg: 'bg-orange-950/30 border-orange-500/40',
        dot: 'bg-orange-400',
        text: 'text-orange-300',
        badge: 'Special Day',
        badgeClass: 'bg-orange-500/20 text-orange-300 border border-orange-500/30'
      };
    }

    // Regular working day: check student attendance
    if (day.attendance_status === 'PRESENT') {
      if (day.entry_status === 'LATE') {
        return {
          bg: 'bg-amber-950/30 border-amber-500/30',
          dot: 'bg-amber-400',
          text: 'text-amber-300',
          badge: `Late (${day.late_minutes}m)`,
          badgeClass: 'bg-amber-500/20 text-amber-300 border border-amber-500/30'
        };
      }
      return {
        bg: 'bg-blue-950/30 border-blue-500/40',
        dot: 'bg-blue-400',
        text: 'text-blue-300',
        badge: 'Present',
        badgeClass: 'bg-blue-500/20 text-blue-300 border border-blue-500/30'
      };
    }

    if (day.attendance_status === 'ABSENT') {
      return {
        bg: 'bg-rose-950/30 border-rose-500/30',
        dot: 'bg-rose-500',
        text: 'text-rose-300',
        badge: 'Absent',
        badgeClass: 'bg-rose-500/20 text-rose-300 border border-rose-500/30'
      };
    }

    return {
      bg: 'bg-slate-900/60 border-slate-800',
      dot: 'bg-emerald-400',
      text: 'text-slate-300',
      badge: 'Working',
      badgeClass: 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
    };
  };

  // Compute blank leading days for 1st day of month (Mon=0...Sun=6)
  const getFirstDayOffset = () => {
    if (!monthlyData || !monthlyData.days || monthlyData.days.length === 0) return 0;
    const firstDate = new Date(selectedYear, selectedMonth - 1, 1);
    const day = firstDate.getDay(); // 0 is Sunday
    return day === 0 ? 6 : day - 1; // Convert to Mon=0
  };

  const getPercentageColor = (pct) => {
    if (pct >= 75) return 'text-emerald-400 border-emerald-500/40 bg-emerald-950/30';
    if (pct >= 65) return 'text-amber-400 border-amber-500/40 bg-amber-950/30';
    return 'text-rose-400 border-rose-500/40 bg-rose-950/30';
  };

  return (
    <div className="space-y-6">
      
      {/* Top Filter & Selector Bar */}
      <div className="glass-card p-4 rounded-2xl flex flex-wrap items-center justify-between gap-4 border border-slate-800">
        
        {/* Month Navigator */}
        <div className="flex items-center gap-3">
          <button
            onClick={handlePrevMonth}
            className="p-2 rounded-xl bg-slate-800/80 hover:bg-slate-700 text-slate-300 hover:text-white transition"
          >
            <ChevronLeft className="w-5 h-5" />
          </button>
          
          <div className="flex items-center gap-2">
            <CalendarIcon className="w-5 h-5 text-cyan-400" />
            <span className="text-lg font-bold text-white tracking-wide">
              {MONTH_NAMES[selectedMonth - 1]} {selectedYear}
            </span>
          </div>

          <button
            onClick={handleNextMonth}
            className="p-2 rounded-xl bg-slate-800/80 hover:bg-slate-700 text-slate-300 hover:text-white transition"
          >
            <ChevronRight className="w-5 h-5" />
          </button>
        </div>

        {/* Student Selector */}
        <div className="flex items-center gap-3">
          <label className="text-xs font-semibold text-slate-400 flex items-center gap-1.5">
            <User className="w-3.5 h-3.5 text-indigo-400" /> Student:
          </label>
          <select
            value={selectedStudent}
            onChange={e => setSelectedStudent(e.target.value)}
            className="bg-slate-800/90 border border-slate-700 text-white text-xs font-semibold rounded-xl px-3 py-2 focus:outline-none focus:border-cyan-400"
          >
            {STUDENTS.map(s => (
              <option key={s.id} value={s.id}>
                {s.name} ({s.id})
              </option>
            ))}
          </select>
        </div>

      </div>

      {/* Monthly KPI Analytics Summary */}
      {monthlyData && (
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-3">
          
          <div className="glass-card p-3 rounded-xl border border-slate-800 flex flex-col">
            <span className="text-[11px] text-slate-400 font-medium">Calendar Days</span>
            <span className="text-xl font-bold text-white mt-1">{monthlyData.total_calendar_days}</span>
            <span className="text-[10px] text-slate-500">Days in month</span>
          </div>

          <div className="glass-card p-3 rounded-xl border border-emerald-500/20 bg-emerald-950/10 flex flex-col">
            <span className="text-[11px] text-emerald-300 font-medium">Working Days</span>
            <span className="text-xl font-bold text-emerald-400 mt-1">{monthlyData.total_working_days}</span>
            <span className="text-[10px] text-emerald-500/80">Scheduled classes</span>
          </div>

          <div className="glass-card p-3 rounded-xl border border-slate-800 flex flex-col">
            <span className="text-[11px] text-slate-400 font-medium">Holidays</span>
            <span className="text-xl font-bold text-slate-300 mt-1">{monthlyData.total_holidays}</span>
            <span className="text-[10px] text-slate-500">Excluded from %</span>
          </div>

          <div className="glass-card p-3 rounded-xl border border-slate-800 flex flex-col">
            <span className="text-[11px] text-slate-400 font-medium">Weekends</span>
            <span className="text-xl font-bold text-slate-400 mt-1">{monthlyData.total_weekends}</span>
            <span className="text-[10px] text-slate-500">Sat & Sun</span>
          </div>

          <div className="glass-card p-3 rounded-xl border border-cyan-500/20 bg-cyan-950/10 flex flex-col">
            <span className="text-[11px] text-cyan-300 font-medium">Present Days</span>
            <span className="text-xl font-bold text-cyan-400 mt-1">{monthlyData.present_days}</span>
            <span className="text-[10px] text-cyan-500/80">Attended classes</span>
          </div>

          <div className="glass-card p-3 rounded-xl border border-rose-500/20 bg-rose-950/10 flex flex-col">
            <span className="text-[11px] text-rose-300 font-medium">Absent Days</span>
            <span className="text-xl font-bold text-rose-400 mt-1">{monthlyData.absent_days}</span>
            <span className="text-[10px] text-rose-500/80">Missed days</span>
          </div>

          <div className="glass-card p-3 rounded-xl border border-amber-500/20 bg-amber-950/10 flex flex-col">
            <span className="text-[11px] text-amber-300 font-medium">Late Days</span>
            <span className="text-xl font-bold text-amber-400 mt-1">{monthlyData.late_days}</span>
            <span className="text-[10px] text-amber-500/80">Late arrivals</span>
          </div>

          <div className={`glass-card p-3 rounded-xl border flex flex-col ${getPercentageColor(monthlyData.attendance_percentage)}`}>
            <span className="text-[11px] font-semibold">Attendance %</span>
            <span className="text-xl font-black mt-1">{monthlyData.attendance_percentage}%</span>
            <span className="text-[10px] font-medium uppercase tracking-wider">{monthlyData.status_classification}</span>
          </div>

        </div>
      )}

      {/* Visual Legend Bar */}
      <div className="flex flex-wrap items-center gap-4 text-xs text-slate-300 glass-card px-4 py-2.5 rounded-xl border border-slate-800">
        <span className="font-semibold text-slate-400">Legend:</span>
        <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-emerald-400"></span> Working</span>
        <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-blue-400"></span> Present</span>
        <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-amber-400"></span> Late</span>
        <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-rose-500"></span> Absent</span>
        <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-slate-300"></span> Holiday</span>
        <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-slate-600"></span> Weekend</span>
        <span className="flex items-center gap-1.5"><span className="w-2.5 h-2.5 rounded-full bg-orange-400"></span> Special Working Day</span>
      </div>

      {/* Interactive Monthly Calendar Grid */}
      <div className="glass-card p-6 rounded-2xl border border-slate-800 space-y-4">
        
        {/* Weekday Header Columns */}
        <div className="grid grid-cols-7 gap-2 text-center text-xs font-bold text-slate-400 uppercase tracking-wider">
          <div className="py-2">Mon</div>
          <div className="py-2">Tue</div>
          <div className="py-2">Wed</div>
          <div className="py-2">Thu</div>
          <div className="py-2">Fri</div>
          <div className="py-2 text-indigo-400">Sat</div>
          <div className="py-2 text-rose-400">Sun</div>
        </div>

        {/* Days Grid */}
        {loading ? (
          <div className="grid grid-cols-7 gap-2">
            {Array.from({ length: 35 }).map((_, i) => (
              <div key={`skel-${i}`} className="skeleton min-h-[95px] opacity-60" />
            ))}
          </div>
        ) : monthlyData && monthlyData.days ? (
          <div className="grid grid-cols-7 gap-2">
            {/* Blank leading slots */}
            {Array.from({ length: getFirstDayOffset() }).map((_, i) => (
              <div key={`blank-${i}`} className="min-h-[90px] rounded-xl bg-slate-950/20 border border-slate-900/40 opacity-30" />
            ))}

            {/* Calendar Day Tiles */}
            {monthlyData.days.map((day) => {
              const ind = getDayIndicator(day);
              return (
                <div
                  key={day.date}
                  onClick={() => handleDayClick(day)}
                  className={`min-h-[95px] p-2.5 rounded-xl border transition-all duration-200 cursor-pointer flex flex-col justify-between hover:scale-[1.02] hover:shadow-lg ${ind.bg}`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-sm font-bold text-white">{day.day_number}</span>
                    <span className={`w-2 h-2 rounded-full ${ind.dot}`} />
                  </div>

                  <div className="space-y-1 my-1">
                    <span className={`inline-block px-1.5 py-0.5 rounded text-[10px] font-semibold ${ind.badgeClass}`}>
                      {ind.badge}
                    </span>
                    {day.holiday_name && (
                      <div className="text-[10px] text-slate-300 font-medium truncate" title={day.holiday_name}>
                        {day.holiday_name}
                      </div>
                    )}
                  </div>

                  <div className="text-[10px] text-slate-500 font-mono">
                    {day.date.slice(5)}
                  </div>
                </div>
              );
            })}
          </div>
        ) : null}

      </div>

      {/* Selected Day Detail Modal / Drawer */}
      {selectedDayDetail && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-fadeIn">
          <div className="bg-slate-900 border border-slate-700 rounded-2xl w-full max-w-lg shadow-2xl p-6 space-y-4 text-slate-100">
            
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div>
                <h3 className="text-base font-bold text-white flex items-center gap-2">
                  <CalendarIcon className="w-4 h-4 text-cyan-400" />
                  {selectedDayDetail.date} ({selectedDayDetail.day_name})
                </h3>
                <span className="text-xs text-slate-400">
                  Student: <strong className="text-white">{monthlyData?.student_name}</strong> ({monthlyData?.student_id})
                </span>
              </div>
              <button
                onClick={() => setSelectedDayDetail(null)}
                className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-400 hover:text-white"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Status overview */}
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-slate-800/60 border border-slate-700">
                <span className="text-slate-400 block mb-1">Calendar Status</span>
                <span className="font-bold text-white">{selectedDayDetail.date_status}</span>
                {selectedDayDetail.holiday_name && (
                  <span className="block text-slate-300 mt-1">{selectedDayDetail.holiday_name}</span>
                )}
              </div>
              <div className="p-3 rounded-xl bg-slate-800/60 border border-slate-700">
                <span className="text-slate-400 block mb-1">Attendance Status</span>
                <span className="font-bold text-cyan-300">{selectedDayDetail.attendance_status}</span>
                {selectedDayDetail.entry_status && (
                  <span className="block text-slate-300 mt-1">
                    {selectedDayDetail.entry_status} {selectedDayDetail.late_minutes > 0 ? `(${selectedDayDetail.late_minutes}m late)` : ''}
                  </span>
                )}
              </div>
            </div>

            {/* Timetable for the day */}
            <div className="space-y-2">
              <h4 className="text-xs font-bold text-slate-300 uppercase tracking-wider">Day Timetable Schedule</h4>
              {loadingDaySlots ? (
                <div className="text-xs text-slate-400 py-4 text-center">Loading timetable...</div>
              ) : dayScheduleSlots.length > 0 ? (
                <div className="space-y-1.5 max-h-48 overflow-y-auto pr-1">
                  {dayScheduleSlots.map(slot => (
                    <div key={slot.id} className="p-2 rounded-lg bg-slate-950/60 border border-slate-800 flex items-center justify-between text-xs">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-slate-400">{slot.start_time.slice(0, 5)} - {slot.end_time.slice(0, 5)}</span>
                        <span className="font-semibold text-white">{slot.name}</span>
                      </div>
                      <span className={`px-2 py-0.5 rounded text-[10px] font-semibold ${
                        slot.slot_type === 'CLASS' ? 'bg-emerald-500/20 text-emerald-300' :
                        slot.slot_type === 'BREAK' ? 'bg-amber-500/20 text-amber-300' :
                        slot.slot_type === 'LUNCH' ? 'bg-purple-500/20 text-purple-300' : 'bg-slate-700 text-slate-300'
                      }`}>
                        {slot.slot_type}
                      </span>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-xs text-slate-500 italic">No classes scheduled on this date.</div>
              )}
            </div>

            <div className="flex justify-end pt-2">
              <button
                onClick={() => setSelectedDayDetail(null)}
                className="px-4 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-white text-xs font-semibold"
              >
                Close
              </button>
            </div>

          </div>
        </div>
      )}

    </div>
  );
}
