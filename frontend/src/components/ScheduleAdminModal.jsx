import React, { useState, useEffect } from 'react';
import { 
  Calendar, Clock, Plus, Trash2, Edit2, Save, X, 
  CheckCircle2, AlertTriangle, Coffee, Utensils, BookOpen, Sun, 
  Sparkles, Check, ChevronUp, ChevronDown, Flag
} from 'lucide-react';

const API_SCHEDULE = 'http://localhost:8000/api/schedule';

export default function ScheduleAdminModal({ isOpen, onClose, onUpdated }) {
  const [activeSubTab, setActiveSubTab] = useState('timings'); // timings, periods, weekly, holidays, overrides
  const [loading, setLoading] = useState(false);
  const [toastMessage, setToastMessage] = useState(null);
  const [errorMessage, setErrorMessage] = useState(null);

  // Data states
  const [calendarConfig, setCalendarConfig] = useState(null);
  const [weeklyDays, setWeeklyDays] = useState([]);
  const [periods, setPeriods] = useState([]);
  const [holidays, setHolidays] = useState([]);
  const [specialDates, setSpecialDates] = useState([]);

  // Form states
  const [editingPeriod, setEditingPeriod] = useState(null);
  const [newPeriodForm, setNewPeriodForm] = useState({
    class_id: 'CS101',
    period_id: '',
    name: '',
    slot_type: 'CLASS',
    start_time: '09:00',
    end_time: '09:50',
    subject: '',
    teacher_name: '',
    camera_id: 'CAM_01'
  });
  const [showAddPeriod, setShowAddPeriod] = useState(false);

  const [newHolidayForm, setNewHolidayForm] = useState({
    name: '',
    start_date: '2026-08-15',
    end_date: '2026-08-15',
    holiday_type: 'NATIONAL',
    description: ''
  });

  const [newOverrideForm, setNewOverrideForm] = useState({
    date: '2026-08-29',
    is_working_day: true,
    reason: 'Special Working Day',
    apply_timetable: 'DEFAULT'
  });

  const showToast = (msg) => {
    setToastMessage(msg);
    setErrorMessage(null);
    setTimeout(() => setToastMessage(null), 3500);
  };

  const showError = (msg) => {
    setErrorMessage(msg);
    setTimeout(() => setErrorMessage(null), 5000);
  };

  // Fetch all schedule configs
  const loadAllConfigs = async () => {
    setLoading(true);
    try {
      const [calRes, weekRes, perRes, holRes, specRes] = await Promise.all([
        fetch(`${API_SCHEDULE}/academic-calendar`),
        fetch(`${API_SCHEDULE}/weekly-working-days`),
        fetch(`${API_SCHEDULE}/periods?class_id=CS101`),
        fetch(`${API_SCHEDULE}/holidays`),
        fetch(`${API_SCHEDULE}/special-dates`)
      ]);

      if (calRes.ok) setCalendarConfig(await calRes.json());
      if (weekRes.ok) setWeeklyDays(await weekRes.json());
      if (perRes.ok) setPeriods(await perRes.json());
      if (holRes.ok) setHolidays(await holRes.json());
      if (specRes.ok) setSpecialDates(await specRes.json());
    } catch (err) {
      console.error(err);
      showError('Failed to load schedule configurations');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      loadAllConfigs();
    }
  }, [isOpen]);

  if (!isOpen) return null;

  // 1. Save Academic Calendar
  const handleSaveCalendar = async (e) => {
    e.preventDefault();
    try {
      const res = await fetch(`${API_SCHEDULE}/academic-calendar`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(calendarConfig)
      });
      if (res.ok) {
        showToast('Academic Calendar & College Timings updated successfully!');
        if (onUpdated) onUpdated();
      } else {
        const err = await res.json();
        showError(err.detail || 'Failed to update calendar');
      }
    } catch (err) {
      showError('Server connection error');
    }
  };

  // 2. Toggle Weekly Working Day
  const handleToggleDay = async (day) => {
    try {
      const res = await fetch(`${API_SCHEDULE}/weekly-working-days/${day.day_index}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ is_working_day: !day.is_working_day })
      });
      if (res.ok) {
        const updated = await res.json();
        setWeeklyDays(prev => prev.map(d => d.day_index === day.day_index ? updated : d));
        showToast(`${day.day_name} set to ${!day.is_working_day ? 'WORKING DAY' : 'HOLIDAY'}`);
        if (onUpdated) onUpdated();
      }
    } catch (err) {
      showError('Failed to update working day');
    }
  };

  // 3. Create Period / Break
  const handleCreatePeriod = async (e) => {
    e.preventDefault();
    try {
      const res = await fetch(`${API_SCHEDULE}/periods`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(newPeriodForm)
      });
      if (res.ok) {
        showToast(`Slot '${newPeriodForm.name}' created successfully!`);
        setShowAddPeriod(false);
        setNewPeriodForm({
          class_id: 'CS101',
          period_id: '',
          name: '',
          slot_type: 'CLASS',
          start_time: '09:00',
          end_time: '09:50',
          subject: '',
          teacher_name: '',
          camera_id: 'CAM_01'
        });
        loadAllConfigs();
        if (onUpdated) onUpdated();
      } else {
        const err = await res.json();
        showError(err.detail || 'Failed to create period slot');
      }
    } catch (err) {
      showError('Error creating slot');
    }
  };

  // 4. Delete Period
  const handleDeletePeriod = async (slotId) => {
    if (!confirm('Are you sure you want to delete this timetable slot?')) return;
    try {
      const res = await fetch(`${API_SCHEDULE}/periods/${slotId}`, { method: 'DELETE' });
      if (res.ok) {
        showToast('Timetable slot deleted');
        loadAllConfigs();
        if (onUpdated) onUpdated();
      }
    } catch (err) {
      showError('Failed to delete slot');
    }
  };

  // 5. Create Holiday
  const handleCreateHoliday = async (e) => {
    e.preventDefault();
    try {
      const res = await fetch(`${API_SCHEDULE}/holidays`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(newHolidayForm)
      });
      if (res.ok) {
        showToast(`Holiday '${newHolidayForm.name}' added to calendar!`);
        setNewHolidayForm({
          name: '',
          start_date: '2026-08-15',
          end_date: '2026-08-15',
          holiday_type: 'NATIONAL',
          description: ''
        });
        loadAllConfigs();
        if (onUpdated) onUpdated();
      } else {
        const err = await res.json();
        showError(err.detail || 'Failed to add holiday');
      }
    } catch (err) {
      showError('Error adding holiday');
    }
  };

  // 6. Delete Holiday
  const handleDeleteHoliday = async (holId) => {
    try {
      const res = await fetch(`${API_SCHEDULE}/holidays/${holId}`, { method: 'DELETE' });
      if (res.ok) {
        showToast('Holiday removed');
        loadAllConfigs();
        if (onUpdated) onUpdated();
      }
    } catch (err) {
      showError('Failed to delete holiday');
    }
  };

  // 7. Create Date Override
  const handleCreateOverride = async (e) => {
    e.preventDefault();
    try {
      const res = await fetch(`${API_SCHEDULE}/special-dates`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(newOverrideForm)
      });
      if (res.ok) {
        showToast(`Special date override added for ${newOverrideForm.date}!`);
        loadAllConfigs();
        if (onUpdated) onUpdated();
      }
    } catch (err) {
      showError('Failed to add override');
    }
  };

  // 8. Delete Date Override
  const handleDeleteOverride = async (overrideId) => {
    try {
      const res = await fetch(`${API_SCHEDULE}/special-dates/${overrideId}`, { method: 'DELETE' });
      if (res.ok) {
        showToast('Special date override deleted');
        loadAllConfigs();
        if (onUpdated) onUpdated();
      }
    } catch (err) {
      showError('Failed to delete override');
    }
  };

  const getSlotTypeBadge = (type) => {
    switch (type) {
      case 'CLASS':
        return <span className="px-2 py-0.5 rounded text-xs font-semibold bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 flex items-center gap-1"><BookOpen className="w-3 h-3" /> Class</span>;
      case 'BREAK':
        return <span className="px-2 py-0.5 rounded text-xs font-semibold bg-amber-500/20 text-amber-300 border border-amber-500/30 flex items-center gap-1"><Coffee className="w-3 h-3" /> Break</span>;
      case 'LUNCH':
        return <span className="px-2 py-0.5 rounded text-xs font-semibold bg-purple-500/20 text-purple-300 border border-purple-500/30 flex items-center gap-1"><Utensils className="w-3 h-3" /> Lunch</span>;
      default:
        return <span className="px-2 py-0.5 rounded text-xs font-semibold bg-slate-500/20 text-slate-300 border border-slate-500/30">{type}</span>;
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-5 bg-black/80 backdrop-blur-md animate-fadeIn">
      <div className="bg-[#0b101c]/95 border border-white/10 rounded-3xl w-full max-w-6xl max-h-[92vh] shadow-2xl flex flex-col overflow-hidden text-slate-100 animate-scaleIn">
        
        {/* Modal Header */}
        <div className="p-6 border-b border-white/[0.07] flex items-center justify-between gap-4 bg-gradient-to-r from-indigo-600/15 via-transparent to-cyan-500/10">
          <div className="flex items-center gap-4 min-w-0">
            <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-indigo-500 to-cyan-500 flex items-center justify-center shadow-lg shadow-indigo-500/25 shrink-0">
              <Calendar className="w-5 h-5 text-white" />
            </div>
            <div className="min-w-0">
              <h2 className="text-lg sm:text-xl font-extrabold text-white flex flex-wrap items-center gap-2">
                Academic Schedule &amp; Timetable Admin
                <span className="badge badge-info" style={{ fontSize: '0.58rem' }}>
                  Asia/Kolkata (IST)
                </span>
              </h2>
              <p className="text-xs text-slate-400 mt-0.5">
                Configure college hours, period schedules, breaks, lunch, weekly working days, and holiday calendars.
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="btn-icon !w-9 !h-9 !rounded-full shrink-0"
            title="Close schedule admin"
          >
            <X className="w-4.5 h-4.5" />
          </button>
        </div>

        {/* Navigation Sub-Tabs */}
        <div className="flex border-b border-slate-800 bg-slate-950/50 px-6 gap-2 overflow-x-auto">
          {[
            { id: 'timings', label: 'College Timings', icon: Clock },
            { id: 'periods', label: 'Periods & Breaks', icon: BookOpen, count: periods.length },
            { id: 'weekly', label: 'Weekly Working Days', icon: Sun },
            { id: 'holidays', label: 'Holiday Calendar', icon: Flag, count: holidays.length },
            { id: 'overrides', label: 'Date Overrides', icon: Calendar, count: specialDates.length },
          ].map(tab => {
            const Icon = tab.icon;
            const active = activeSubTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveSubTab(tab.id)}
                className={`py-3.5 px-4 font-semibold text-[13px] flex items-center gap-2 border-b-2 transition relative whitespace-nowrap ${
                  active
                    ? 'border-indigo-400 text-indigo-300 bg-indigo-500/10'
                    : 'border-transparent text-slate-400 hover:text-slate-200 hover:bg-white/[0.04]'
                }`}
              >
                <Icon className="w-4 h-4" />
                {tab.label}
                {tab.count !== undefined && (
                  <span className="text-[10px] px-1.5 py-0.5 rounded-full bg-slate-800 text-slate-300 border border-slate-700 font-mono">
                    {tab.count}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        {/* Notifications */}
        {toastMessage && (
          <div className="toast-success">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            {toastMessage}
          </div>
        )}
        {errorMessage && (
          <div className="toast-error">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            {errorMessage}
          </div>
        )}

        {/* Modal Body */}
        <div className="p-6 overflow-y-auto flex-1 space-y-6">

          {/* TAB 1: COLLEGE TIMINGS */}
          {activeSubTab === 'timings' && calendarConfig && (
            <form onSubmit={handleSaveCalendar} className="space-y-6 max-w-2xl">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">Academic Year</label>
                  <input
                    type="text"
                    value={calendarConfig.academic_year}
                    onChange={e => setCalendarConfig({ ...calendarConfig, academic_year: e.target.value })}
                    className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-cyan-500"
                    required
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">Semester</label>
                  <input
                    type="text"
                    value={calendarConfig.semester}
                    onChange={e => setCalendarConfig({ ...calendarConfig, semester: e.target.value })}
                    className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-cyan-500"
                    required
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">Semester Start Date</label>
                  <input
                    type="date"
                    value={calendarConfig.start_date}
                    onChange={e => setCalendarConfig({ ...calendarConfig, start_date: e.target.value })}
                    className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-cyan-500"
                    required
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">Semester End Date</label>
                  <input
                    type="date"
                    value={calendarConfig.end_date}
                    onChange={e => setCalendarConfig({ ...calendarConfig, end_date: e.target.value })}
                    className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-cyan-500"
                    required
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">College Opening Time</label>
                  <input
                    type="time"
                    step="1"
                    value={calendarConfig.college_open_time.slice(0, 5)}
                    onChange={e => setCalendarConfig({ ...calendarConfig, college_open_time: `${e.target.value}:00` })}
                    className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-cyan-500"
                    required
                  />
                  <span className="text-[11px] text-slate-400">Classes start after this hour</span>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">College Closing Time</label>
                  <input
                    type="time"
                    step="1"
                    value={calendarConfig.college_close_time.slice(0, 5)}
                    onChange={e => setCalendarConfig({ ...calendarConfig, college_close_time: `${e.target.value}:00` })}
                    className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-cyan-500"
                    required
                  />
                  <span className="text-[11px] text-slate-400">Campus closes after this hour</span>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">Timezone</label>
                  <input
                    type="text"
                    value={calendarConfig.timezone}
                    disabled
                    className="w-full bg-slate-900 border border-slate-700/50 rounded-lg px-3 py-2 text-sm text-slate-400 cursor-not-allowed"
                  />
                </div>
              </div>

              <div className="pt-2">
                <button
                  type="submit"
                  className="px-5 py-2.5 rounded-lg bg-gradient-to-r from-cyan-500 to-indigo-600 hover:from-cyan-400 hover:to-indigo-500 text-white font-semibold text-sm shadow-lg shadow-cyan-500/20 flex items-center gap-2 transition"
                >
                  <Save className="w-4 h-4" /> Save College Timings
                </button>
              </div>
            </form>
          )}

          {/* TAB 2: PERIODS & BREAKS MANAGEMENT */}
          {activeSubTab === 'periods' && (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="font-bold text-white text-base">Class Periods & Breaks Timetable</h3>
                  <p className="text-xs text-slate-400">Attendance is ACTIVE during CLASS and PAUSED during BREAK & LUNCH.</p>
                </div>
                <button
                  onClick={() => setShowAddPeriod(!showAddPeriod)}
                  className="px-3.5 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold flex items-center gap-1.5 transition"
                >
                  <Plus className="w-4 h-4" /> Add Period / Break
                </button>
              </div>

              {/* Add Period Form */}
              {showAddPeriod && (
                <form onSubmit={handleCreatePeriod} className="p-4 rounded-xl bg-slate-800/80 border border-indigo-500/30 space-y-4">
                  <h4 className="text-sm font-bold text-indigo-300">New Timetable Slot</h4>
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                    <div>
                      <label className="block text-xs text-slate-300 mb-1">Period ID (e.g. P1, BREAK_1, LUNCH)</label>
                      <input
                        type="text"
                        placeholder="P1 or LUNCH"
                        value={newPeriodForm.period_id}
                        onChange={e => setNewPeriodForm({ ...newPeriodForm, period_id: e.target.value })}
                        className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-white"
                        required
                      />
                    </div>
                    <div>
                      <label className="block text-xs text-slate-300 mb-1">Name (e.g. Period 1, Lunch Break)</label>
                      <input
                        type="text"
                        placeholder="Period 1"
                        value={newPeriodForm.name}
                        onChange={e => setNewPeriodForm({ ...newPeriodForm, name: e.target.value })}
                        className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-white"
                        required
                      />
                    </div>
                    <div>
                      <label className="block text-xs text-slate-300 mb-1">Slot Type</label>
                      <select
                        value={newPeriodForm.slot_type}
                        onChange={e => setNewPeriodForm({ ...newPeriodForm, slot_type: e.target.value })}
                        className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-white"
                      >
                        <option value="CLASS">CLASS (Attendance Active)</option>
                        <option value="BREAK">BREAK (Attendance Paused)</option>
                        <option value="LUNCH">LUNCH (Attendance Paused)</option>
                        <option value="COLLEGE_START">COLLEGE_START</option>
                        <option value="COLLEGE_END">COLLEGE_END</option>
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs text-slate-300 mb-1">Start Time</label>
                      <input
                        type="time"
                        value={newPeriodForm.start_time}
                        onChange={e => setNewPeriodForm({ ...newPeriodForm, start_time: e.target.value })}
                        className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-white"
                        required
                      />
                    </div>
                    <div>
                      <label className="block text-xs text-slate-300 mb-1">End Time</label>
                      <input
                        type="time"
                        value={newPeriodForm.end_time}
                        onChange={e => setNewPeriodForm({ ...newPeriodForm, end_time: e.target.value })}
                        className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-white"
                        required
                      />
                    </div>
                    <div>
                      <label className="block text-xs text-slate-300 mb-1">Subject (if class)</label>
                      <input
                        type="text"
                        placeholder="Artificial Intelligence"
                        value={newPeriodForm.subject}
                        onChange={e => setNewPeriodForm({ ...newPeriodForm, subject: e.target.value })}
                        className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-white"
                      />
                    </div>
                  </div>
                  <div className="flex gap-2 justify-end">
                    <button
                      type="button"
                      onClick={() => setShowAddPeriod(false)}
                      className="px-3 py-1.5 rounded-lg bg-slate-700 hover:bg-slate-600 text-xs text-slate-300"
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      className="px-4 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold text-white"
                    >
                      Save Slot
                    </button>
                  </div>
                </form>
              )}

              {/* Periods Table */}
              <div className="border border-slate-800 rounded-xl overflow-hidden bg-slate-950/60">
                <table className="w-full text-left text-sm">
                  <thead className="bg-slate-900/80 text-xs font-semibold text-slate-400 uppercase tracking-wider border-b border-slate-800">
                    <tr>
                      <th className="py-3 px-4">Order</th>
                      <th className="py-3 px-4">Slot Name</th>
                      <th className="py-3 px-4">Type</th>
                      <th className="py-3 px-4">Start Time</th>
                      <th className="py-3 px-4">End Time</th>
                      <th className="py-3 px-4">Subject / Info</th>
                      <th className="py-3 px-4 text-right">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60">
                    {periods.map((slot, index) => (
                      <tr key={slot.id} className="hover:bg-slate-800/40 transition">
                        <td className="py-3 px-4 font-mono text-xs text-slate-400">#{index + 1}</td>
                        <td className="py-3 px-4 font-semibold text-white flex items-center gap-2">
                          {slot.name}
                          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-400">
                            {slot.period_id}
                          </span>
                        </td>
                        <td className="py-3 px-4">{getSlotTypeBadge(slot.slot_type)}</td>
                        <td className="py-3 px-4 font-mono text-xs text-slate-300">{slot.start_time.slice(0, 5)}</td>
                        <td className="py-3 px-4 font-mono text-xs text-slate-300">{slot.end_time.slice(0, 5)}</td>
                        <td className="py-3 px-4 text-xs text-slate-400">
                          {slot.subject ? `${slot.subject}${slot.teacher_name ? ` (${slot.teacher_name})` : ''}` : '—'}
                        </td>
                        <td className="py-3 px-4 text-right">
                          <button
                            onClick={() => handleDeletePeriod(slot.id)}
                            className="p-1.5 rounded bg-rose-500/10 hover:bg-rose-500/20 text-rose-400 hover:text-rose-300 transition"
                            title="Delete Slot"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* TAB 3: WEEKLY WORKING DAYS */}
          {activeSubTab === 'weekly' && (
            <div className="space-y-4">
              <div>
                <h3 className="font-bold text-white text-base">Weekly Working Days Configuration</h3>
                <p className="text-xs text-slate-400">Click any day to toggle between Working Day and Holiday (e.g. Saturday working).</p>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
                {weeklyDays.map(day => {
                  const isWorking = day.is_working_day;
                  return (
                    <div
                      key={day.day_index}
                      onClick={() => handleToggleDay(day)}
                      role="button"
                      tabIndex={0}
                      onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') handleToggleDay(day); }}
                      className={`p-4 rounded-2xl border cursor-pointer transition-all duration-200 flex flex-col justify-between min-h-[118px] hover:-translate-y-1 ${
                        isWorking
                          ? 'bg-emerald-950/30 border-emerald-500/40 hover:border-emerald-400 shadow-lg shadow-emerald-950/20'
                          : 'bg-slate-900/60 border-slate-800 hover:border-slate-600 text-slate-400'
                      }`}
                    >
                      <div className="flex items-center justify-between mb-2.5">
                        <span className="font-extrabold text-sm text-white tracking-wide">{day.day_name}</span>
                        {isWorking && (
                          <span className="p-1 rounded-full bg-emerald-500/20 text-emerald-400">
                            <Check className="w-3.5 h-3.5" />
                          </span>
                        )}
                      </div>
                      <div className="space-y-1.5">
                        {isWorking ? (
                          <>
                            <span className="inline-block w-full text-center px-2 py-1 rounded-lg text-[10px] font-extrabold tracking-widest bg-emerald-500/20 text-emerald-300 border border-emerald-500/40">
                              WORKING
                            </span>
                            <span className="block text-[10px] text-emerald-400/70 text-center">Timetable Active</span>
                          </>
                        ) : (
                          <>
                            <span className="inline-block w-full text-center px-2 py-1 rounded-lg text-[10px] font-extrabold tracking-widest bg-slate-800 text-slate-400 border border-slate-700">
                              NON-WORKING
                            </span>
                            <span className="block text-[10px] text-slate-600 text-center">Monitoring Off</span>
                          </>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* TAB 4: HOLIDAY CALENDAR */}
          {activeSubTab === 'holidays' && (
            <div className="space-y-4">
              <div>
                <h3 className="font-bold text-white text-base">Holiday Calendar Management</h3>
                <p className="text-xs text-slate-400">Holidays automatically pause attendance and presence monitoring without student penalty.</p>
              </div>

              {/* Add Holiday Form */}
              <form onSubmit={handleCreateHoliday} className="p-4 rounded-xl bg-slate-800/80 border border-slate-700 space-y-3">
                <h4 className="text-xs font-bold text-cyan-300">Add Single-Day or Multi-Day Holiday</h4>
                <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
                  <div>
                    <label className="block text-xs text-slate-300 mb-1">Holiday Name</label>
                    <input
                      type="text"
                      placeholder="e.g. Pongal Holidays"
                      value={newHolidayForm.name}
                      onChange={e => setNewHolidayForm({ ...newHolidayForm, name: e.target.value })}
                      className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-white"
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-slate-300 mb-1">Start Date</label>
                    <input
                      type="date"
                      value={newHolidayForm.start_date}
                      onChange={e => setNewHolidayForm({ ...newHolidayForm, start_date: e.target.value })}
                      className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-white"
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-slate-300 mb-1">End Date (Range)</label>
                    <input
                      type="date"
                      value={newHolidayForm.end_date}
                      onChange={e => setNewHolidayForm({ ...newHolidayForm, end_date: e.target.value })}
                      className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-white"
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-slate-300 mb-1">Holiday Type</label>
                    <select
                      value={newHolidayForm.holiday_type}
                      onChange={e => setNewHolidayForm({ ...newHolidayForm, holiday_type: e.target.value })}
                      className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-white"
                    >
                      <option value="NATIONAL">NATIONAL</option>
                      <option value="COLLEGE">COLLEGE</option>
                      <option value="FESTIVAL">FESTIVAL</option>
                      <option value="EXAM_BREAK">EXAM_BREAK</option>
                      <option value="OTHER">OTHER</option>
                    </select>
                  </div>
                </div>
                <div className="flex justify-end">
                  <button
                    type="submit"
                    className="px-4 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white font-semibold text-xs transition"
                  >
                    + Add Holiday
                  </button>
                </div>
              </form>

              {/* Holiday List — Card Grid */}
              {holidays.length === 0 ? (
                <div className="empty-state !py-8 rounded-2xl border border-dashed border-white/10 bg-black/20">
                  <Flag size={26} />
                  No holidays configured yet.
                  <span className="block mt-1 text-xs text-slate-600">Add one using the form above — holidays pause monitoring automatically.</span>
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3.5">
                  {holidays.map(h => {
                    const parts = (h.start_date || '').split('-');
                    const dd = parts[2] || '--';
                    const mm = ['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'][(parseInt(parts[1], 10) || 1) - 1];
                    const yy = (parts[0] || '').slice(2);
                    return (
                      <div
                        key={h.id}
                        className="group relative rounded-2xl border border-white/[0.08] bg-white/[0.02] hover:border-cyan-500/40 hover:bg-cyan-500/[0.04] transition-all duration-200 hover:-translate-y-0.5 p-4 flex items-center gap-4"
                      >
                        <div className="w-[62px] shrink-0 rounded-xl bg-gradient-to-br from-indigo-500/20 to-cyan-500/15 border border-white/10 py-2.5 text-center">
                          <div className="text-xl font-extrabold font-mono text-white leading-none">{dd}</div>
                          <div className="text-[9px] font-bold tracking-widest text-cyan-300 mt-1">{mm} {yy}</div>
                        </div>

                        <div className="min-w-0 flex-1">
                          <div className="font-bold text-sm text-white truncate">{h.name}</div>
                          <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                            <span className="badge badge-holiday !text-[9px] !px-2 !py-0.5">{h.holiday_type}</span>
                            {h.end_date !== h.start_date && (
                              <span className="font-mono text-[10px] text-slate-500">through {h.end_date}</span>
                            )}
                          </div>
                          {h.description && (
                            <p className="text-[11px] text-slate-400 mt-1 truncate" title={h.description}>{h.description}</p>
                          )}
                        </div>

                        <button
                          onClick={() => handleDeleteHoliday(h.id)}
                          className="btn-icon !w-8 !h-8 !rounded-lg opacity-60 group-hover:opacity-100 shrink-0"
                          title="Delete holiday"
                          style={{ color: '#fb7185', borderColor: 'rgba(244, 63, 94, 0.3)' }}
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {/* TAB 5: SPECIAL DATE OVERRIDES */}
          {activeSubTab === 'overrides' && (
            <div className="space-y-4">
              <div>
                <h3 className="font-bold text-white text-base">Special Date Overrides</h3>
                <p className="text-xs text-slate-400">Override regular weekly rules for a specific date (e.g., make Saturday a working day).</p>
              </div>

              {/* Add Override Form */}
              <form onSubmit={handleCreateOverride} className="p-4 rounded-xl bg-slate-800/80 border border-slate-700 space-y-3">
                <h4 className="text-xs font-bold text-amber-300">Add Date Override</h4>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                  <div>
                    <label className="block text-xs text-slate-300 mb-1">Target Date</label>
                    <input
                      type="date"
                      value={newOverrideForm.date}
                      onChange={e => setNewOverrideForm({ ...newOverrideForm, date: e.target.value })}
                      className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-white"
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-slate-300 mb-1">Reason / Description</label>
                    <input
                      type="text"
                      placeholder="e.g. Compensatory working day for festival"
                      value={newOverrideForm.reason}
                      onChange={e => setNewOverrideForm({ ...newOverrideForm, reason: e.target.value })}
                      className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-white"
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-slate-300 mb-1">Working Status</label>
                    <select
                      value={newOverrideForm.is_working_day ? 'true' : 'false'}
                      onChange={e => setNewOverrideForm({ ...newOverrideForm, is_working_day: e.target.value === 'true' })}
                      className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-white"
                    >
                      <option value="true">WORKING DAY (Apply Timetable)</option>
                      <option value="false">HOLIDAY (Pause Monitoring)</option>
                    </select>
                  </div>
                </div>
                <div className="flex justify-end">
                  <button
                    type="submit"
                    className="px-4 py-1.5 rounded-lg bg-amber-600 hover:bg-amber-500 text-white font-semibold text-xs transition"
                  >
                    + Save Date Override
                  </button>
                </div>
              </form>

              {/* Overrides List — Card Grid */}
              {specialDates.length === 0 ? (
                <div className="empty-state !py-8 rounded-2xl border border-dashed border-white/10 bg-black/20">
                  <Calendar size={26} />
                  No date overrides configured.
                  <span className="block mt-1 text-xs text-slate-600">Override any specific date to a Special Working Day or Special Holiday.</span>
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3.5">
                  {specialDates.map(o => {
                    const parts = (o.date || '').split('-');
                    const dd = parts[2] || '--';
                    const mm = ['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'][(parseInt(parts[1], 10) || 1) - 1];
                    const yy = (parts[0] || '').slice(2);
                    return (
                      <div
                        key={o.id}
                        className={`group relative rounded-2xl border p-4 flex items-center gap-4 transition-all duration-200 hover:-translate-y-0.5 ${
                          o.is_working_day
                            ? 'border-orange-500/40 bg-orange-500/[0.05] hover:border-orange-400'
                            : 'border-rose-500/35 bg-rose-500/[0.05] hover:border-rose-400'
                        }`}
                      >
                        <div className={`w-[62px] shrink-0 rounded-xl border py-2.5 text-center ${o.is_working_day ? 'bg-orange-500/15 border-orange-500/30' : 'bg-rose-500/15 border-rose-500/30'}`}>
                          <div className="text-xl font-extrabold font-mono text-white leading-none">{dd}</div>
                          <div className={`text-[9px] font-bold tracking-widest mt-1 ${o.is_working_day ? 'text-orange-300' : 'text-rose-300'}`}>{mm} {yy}</div>
                        </div>

                        <div className="min-w-0 flex-1">
                          {o.is_working_day ? (
                            <span className="badge badge-special !text-[9px] !px-2 !py-0.5">Special Working Day</span>
                          ) : (
                            <span className="badge badge-exit !text-[9px] !px-2 !py-0.5">Special Holiday</span>
                          )}
                          <p className="text-[11px] text-slate-300 mt-1.5 truncate" title={o.reason}>{o.reason || 'Date override'}</p>
                        </div>

                        <button
                          onClick={() => handleDeleteOverride(o.id)}
                          className="btn-icon !w-8 !h-8 !rounded-lg opacity-60 group-hover:opacity-100 shrink-0"
                          title="Delete override"
                          style={{ color: '#fb7185', borderColor: 'rgba(244, 63, 94, 0.3)' }}
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

        </div>

        {/* Modal Footer */}
        <div className="p-4 border-t border-slate-800 bg-slate-950/80 flex items-center justify-between text-xs text-slate-400">
          <div>All timetable changes take effect immediately in the Stage 4 monitoring engine.</div>
          <button
            onClick={onClose}
            className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-white font-medium transition"
          >
            Close Admin
          </button>
        </div>

      </div>
    </div>
  );
}
