import { useEffect, useState } from 'react';
import {
  BookOpen,
  Calculator,
  CalendarCheck,
  ClipboardCheck,
  Plus,
  Trash2,
  Upload,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import api from '../api/client';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';

export default function AcademicsManagementPage() {
  const { user } = useAuth();
  const isStaff = user?.role === 'faculty' || user?.role === 'admin';

  const [activeTab, setActiveTab] = useState('results');
  const [students, setStudents] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [selectedStudentId, setSelectedStudentId] = useState('');
  const [semFilter, setSemFilter] = useState('all');

  const [results, setResults] = useState([]);
  const [internals, setInternals] = useState([]);
  const [attendance, setAttendance] = useState({ records: [], overall_attendance_pct: 0, minimum_threshold: 75 });
  const [gpaData, setGpaData] = useState({ current_cgpa: 0, semesters: [] });
  const [gradeBoundaries, setGradeBoundaries] = useState([]);
  const [feedback, setFeedback] = useState({ type: '', text: '' });

  // Forms for Faculty/Admin
  const [resultForm, setResultForm] = useState({
    semester_number: 5,
    subject_id: '',
    internal_marks: 20,
    external_marks: 55,
    academic_year: '2025-2026',
  });
  const [internalForm, setInternalForm] = useState({
    semester_number: 5,
    subject_id: '',
    test1: 20,
    test2: 21,
    test3: 22,
    assignment_marks: 4.5,
    attendance_marks: 2.8,
    practical_marks: 1.8,
  });
  const [attForm, setAttForm] = useState({
    semester_number: 5,
    subject_id: '',
    month_label: 'Semester Cumulative',
    working_days: 45,
    present_days: 40,
  });
  const [csvFile, setCsvFile] = useState(null);

  const loadStudentScopedData = async (sid) => {
    const queryParam = sid ? `?student_id=${sid}` : '';
    const [resR, intR, attR, rulesR] = await Promise.all([
      api.get(`/academics/results${queryParam}`),
      api.get(`/academics/internal-marks${queryParam}`),
      api.get(`/academics/attendance${queryParam}`),
      api.get('/academics/rules'),
    ]);
    setResults(resR.data || []);
    setInternals(intR.data || []);
    setAttendance(attR.data || { records: [], overall_attendance_pct: 0, minimum_threshold: 75 });
    const gbRule = (rulesR.data || []).find((r) => r.rule_key === 'grade_boundaries');
    if (gbRule) setGradeBoundaries(gbRule.rule_value || []);

    const targetId = sid || user?.student?.id;
    if (targetId) {
      const gpaR = await api.get(`/academics/gpa/${targetId}?recalculate=false`);
      setGpaData(gpaR.data);
    }
  };

  useEffect(() => {
    const init = async () => {
      const subjR = await api.get('/academics/subjects');
      setSubjects(subjR.data || []);
      if (subjR.data?.length) {
        const firstSubj = String(subjR.data[0].id);
        setResultForm((p) => ({ ...p, subject_id: firstSubj }));
        setInternalForm((p) => ({ ...p, subject_id: firstSubj }));
        setAttForm((p) => ({ ...p, subject_id: firstSubj }));
      }
      if (isStaff) {
        const stR = await api.get('/academics/students');
        setStudents(stR.data || []);
        if (stR.data?.length) {
          setSelectedStudentId(String(stR.data[0].id));
        }
      } else {
        await loadStudentScopedData('');
      }
    };
    init().catch(() => {});
  }, [isStaff]);

  useEffect(() => {
    if (isStaff && selectedStudentId) {
      loadStudentScopedData(selectedStudentId).catch(() => {});
    }
  }, [selectedStudentId, isStaff]);

  const targetSid = isStaff ? Number(selectedStudentId) : user?.student?.id;

  const handleSaveResult = async (e) => {
    e.preventDefault();
    setFeedback({ type: '', text: '' });
    try {
      const { data } = await api.post('/academics/results', {
        student_id: targetSid,
        subject_id: Number(resultForm.subject_id),
        semester_number: Number(resultForm.semester_number),
        internal_marks: Number(resultForm.internal_marks),
        external_marks: Number(resultForm.external_marks),
        academic_year: resultForm.academic_year,
      });
      setFeedback({ type: 'success', text: `${data.message} Grade: ${data.grade} (${data.pass_status})` });
      await loadStudentScopedData(selectedStudentId);
    } catch (err) {
      setFeedback({ type: 'error', text: err.response?.data?.detail || 'Failed to save result.' });
    }
  };

  const handleDeleteResult = async (id) => {
    try {
      await api.delete(`/academics/results/${id}`);
      setFeedback({ type: 'success', text: 'Result deleted and GPA/CGPA updated.' });
      await loadStudentScopedData(selectedStudentId);
    } catch (err) {
      setFeedback({ type: 'error', text: err.response?.data?.detail || 'Delete failed.' });
    }
  };

  const handleUploadCsv = async (e) => {
    e.preventDefault();
    if (!csvFile) return;
    const fd = new FormData();
    fd.append('file', csvFile);
    try {
      const { data } = await api.post('/academics/results/upload-csv', fd);
      setFeedback({
        type: 'success',
        text: `Imported ${data.imported} row(s). ${data.errors?.length ? `Errors: ${data.errors.join(' | ')}` : ''}`,
      });
      setCsvFile(null);
      await loadStudentScopedData(selectedStudentId);
    } catch (err) {
      setFeedback({ type: 'error', text: err.response?.data?.detail || 'CSV upload failed.' });
    }
  };

  const handleSaveInternal = async (e) => {
    e.preventDefault();
    try {
      const { data } = await api.post('/academics/internal-marks', {
        student_id: targetSid,
        subject_id: Number(internalForm.subject_id),
        semester_number: Number(internalForm.semester_number),
        test1: Number(internalForm.test1),
        test2: Number(internalForm.test2),
        test3: Number(internalForm.test3),
        assignment_marks: Number(internalForm.assignment_marks),
        attendance_marks: Number(internalForm.attendance_marks),
        practical_marks: Number(internalForm.practical_marks),
      });
      setFeedback({ type: 'success', text: `Internal marks saved. Auto-calculated Total: ${data.total_internal}/25` });
      await loadStudentScopedData(selectedStudentId);
    } catch (err) {
      setFeedback({ type: 'error', text: err.response?.data?.detail || 'Failed to save internal marks.' });
    }
  };

  const handleSaveAttendance = async (e) => {
    e.preventDefault();
    try {
      const { data } = await api.post('/academics/attendance', {
        student_id: targetSid,
        subject_id: Number(attForm.subject_id),
        semester_number: Number(attForm.semester_number),
        month_label: attForm.month_label,
        working_days: Number(attForm.working_days),
        present_days: Number(attForm.present_days),
      });
      setFeedback({
        type: 'success',
        text: `Attendance saved (${data.attendance_pct}%). ${data.below_threshold ? 'Alert: Below minimum threshold!' : ''}`,
      });
      await loadStudentScopedData(selectedStudentId);
    } catch (err) {
      setFeedback({ type: 'error', text: err.response?.data?.detail || 'Failed to save attendance.' });
    }
  };

  const filterBySem = (arr) =>
    semFilter === 'all' ? arr : arr.filter((x) => String(x.semester_number) === String(semFilter));

  const filteredResults = filterBySem(results);
  const filteredInternals = filterBySem(internals);
  const filteredAttendance = filterBySem(attendance.records || []);

  const tabs = [
    { id: 'results', label: 'Semester Results', icon: BookOpen },
    { id: 'internals', label: 'Internal Marks', icon: ClipboardCheck },
    { id: 'attendance', label: 'Attendance Tracker', icon: CalendarCheck },
    { id: 'gpa', label: 'GPA & CGPA Rules', icon: Calculator },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-[#0F274A]">Academic Records, Marks & Attendance</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Validated internal assessment totals, semester results, attendance tracking, and credit-weighted GPA/CGPA
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          {isStaff && students.length > 0 && (
            <select
              className="input-field w-64"
              value={selectedStudentId}
              onChange={(e) => setSelectedStudentId(e.target.value)}
            >
              {students.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.register_no} — {s.full_name}
                </option>
              ))}
            </select>
          )}
          <select
            className="input-field w-40"
            value={semFilter}
            onChange={(e) => setSemFilter(e.target.value)}
          >
            <option value="all">All Semesters</option>
            {[1, 2, 3, 4, 5, 6, 7, 8].map((s) => (
              <option key={s} value={s}>
                Semester {s}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 bg-white p-1.5 rounded-xl border border-slate-200">
        {tabs.map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              onClick={() => {
                setActiveTab(t.id);
                setFeedback({ type: '', text: '' });
              }}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
                activeTab === t.id ? 'bg-[#0F274A] text-white' : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              <Icon className="w-4 h-4" />
              {t.label}
            </button>
          );
        })}
      </div>

      {feedback.text && (
        <div
          className={`p-3.5 rounded-xl text-xs font-medium border ${
            feedback.type === 'success'
              ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
              : 'bg-red-50 border-red-200 text-red-700'
          }`}
        >
          {feedback.text}
        </div>
      )}

      {/* TAB 1: SEMESTER RESULTS */}
      {activeTab === 'results' && (
        <div className="space-y-6">
          {isStaff && (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <form onSubmit={handleSaveResult} className="card-surface p-5 lg:col-span-2 grid grid-cols-2 sm:grid-cols-5 gap-3 items-end">
                <div className="col-span-2 sm:col-span-2">
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Subject</label>
                  <select
                    className="input-field"
                    value={resultForm.subject_id}
                    onChange={(e) => setResultForm({ ...resultForm, subject_id: e.target.value })}
                  >
                    {subjects.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.code} — {s.name} (Sem {s.semester_number})
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Semester</label>
                  <input
                    type="number"
                    min={1}
                    max={8}
                    className="input-field"
                    value={resultForm.semester_number}
                    onChange={(e) => setResultForm({ ...resultForm, semester_number: e.target.value })}
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Internal (/25)</label>
                  <input
                    type="number"
                    step="0.1"
                    min={0}
                    max={25}
                    className="input-field"
                    value={resultForm.internal_marks}
                    onChange={(e) => setResultForm({ ...resultForm, internal_marks: e.target.value })}
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">External (/75)</label>
                  <input
                    type="number"
                    step="0.1"
                    min={0}
                    max={75}
                    className="input-field"
                    value={resultForm.external_marks}
                    onChange={(e) => setResultForm({ ...resultForm, external_marks: e.target.value })}
                  />
                </div>
                <div className="col-span-2 sm:col-span-5 flex justify-end">
                  <button type="submit" className="btn-primary">
                    <Plus className="w-4 h-4" /> Save / Update Result
                  </button>
                </div>
              </form>

              <form onSubmit={handleUploadCsv} className="card-surface p-5 flex flex-col justify-between">
                <div>
                  <h4 className="text-xs font-bold text-[#0F274A] uppercase tracking-wider mb-1">Bulk Upload Results (CSV)</h4>
                  <p className="text-[11px] text-slate-500 mb-3">
                    Columns: <code>register_no,semester_number,subject_code,internal_marks,external_marks</code>
                  </p>
                  <input
                    type="file"
                    accept=".csv"
                    onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
                    className="text-xs w-full text-slate-600"
                  />
                </div>
                <button type="submit" disabled={!csvFile} className="btn-secondary mt-3 w-full">
                  <Upload className="w-4 h-4" /> Upload & Recalculate GPA
                </button>
              </form>
            </div>
          )}

          <div className="card-surface overflow-hidden">
            <div className="p-4 border-b border-slate-200 flex items-center justify-between">
              <h3 className="text-sm font-bold text-[#0F274A]">Subject-Wise Semester Results</h3>
              <span className="text-xs text-slate-500">{filteredResults.length} record(s)</span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                  <tr>
                    <th className="px-4 py-3">Sem</th>
                    <th className="px-4 py-3">Code</th>
                    <th className="px-4 py-3">Subject Name</th>
                    <th className="px-4 py-3 text-right">Internal</th>
                    <th className="px-4 py-3 text-right">External</th>
                    <th className="px-4 py-3 text-right">Total</th>
                    <th className="px-4 py-3 text-center">Credits</th>
                    <th className="px-4 py-3 text-center">Grade</th>
                    <th className="px-4 py-3 text-center">Status</th>
                    {isStaff && <th className="px-4 py-3 text-right">Action</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filteredResults.map((r) => (
                    <tr key={r.id} className="hover:bg-slate-50/80">
                      <td className="px-4 py-3 font-semibold">Sem {r.semester_number}</td>
                      <td className="px-4 py-3 font-mono text-[#1D4ED8]">{r.subject_code}</td>
                      <td className="px-4 py-3 font-medium text-slate-800">{r.subject_name}</td>
                      <td className="px-4 py-3 text-right">{r.internal_marks.toFixed(1)}</td>
                      <td className="px-4 py-3 text-right">{r.external_marks.toFixed(1)}</td>
                      <td className="px-4 py-3 text-right font-bold">{r.total_marks.toFixed(1)}</td>
                      <td className="px-4 py-3 text-center">{r.credits}</td>
                      <td className="px-4 py-3 text-center font-bold text-[#0F274A]">{r.grade}</td>
                      <td className="px-4 py-3 text-center">
                        <StatusBadge label={r.pass_status} />
                      </td>
                      {isStaff && (
                        <td className="px-4 py-3 text-right">
                          <button
                            onClick={() => handleDeleteResult(r.id)}
                            className="text-red-600 hover:text-red-800 p-1 cursor-pointer"
                            title="Delete record"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </td>
                      )}
                    </tr>
                  ))}
                  {filteredResults.length === 0 && (
                    <tr>
                      <td colSpan={isStaff ? 10 : 9} className="px-4 py-8 text-center text-slate-400">
                        No semester results recorded for this filter.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: INTERNAL MARKS */}
      {activeTab === 'internals' && (
        <div className="space-y-6">
          {isStaff && (
            <form onSubmit={handleSaveInternal} className="card-surface p-5 grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-3 items-end">
              <div className="col-span-2">
                <label className="block text-xs font-semibold text-slate-700 mb-1">Subject</label>
                <select
                  className="input-field"
                  value={internalForm.subject_id}
                  onChange={(e) => setInternalForm({ ...internalForm, subject_id: e.target.value })}
                >
                  {subjects.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.code} — {s.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Sem</label>
                <input type="number" min={1} max={8} className="input-field" value={internalForm.semester_number} onChange={(e) => setInternalForm({ ...internalForm, semester_number: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Test 1 (/25)</label>
                <input type="number" step="0.5" min={0} max={25} className="input-field" value={internalForm.test1} onChange={(e) => setInternalForm({ ...internalForm, test1: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Test 2 (/25)</label>
                <input type="number" step="0.5" min={0} max={25} className="input-field" value={internalForm.test2} onChange={(e) => setInternalForm({ ...internalForm, test2: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Test 3 (/25)</label>
                <input type="number" step="0.5" min={0} max={25} className="input-field" value={internalForm.test3} onChange={(e) => setInternalForm({ ...internalForm, test3: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Assign (/5)</label>
                <input type="number" step="0.1" min={0} max={5} className="input-field" value={internalForm.assignment_marks} onChange={(e) => setInternalForm({ ...internalForm, assignment_marks: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Att (/3) + Prac (/2)</label>
                <div className="flex gap-1">
                  <input type="number" step="0.1" min={0} max={3} className="input-field" value={internalForm.attendance_marks} onChange={(e) => setInternalForm({ ...internalForm, attendance_marks: e.target.value })} />
                  <input type="number" step="0.1" min={0} max={2} className="input-field" value={internalForm.practical_marks} onChange={(e) => setInternalForm({ ...internalForm, practical_marks: e.target.value })} />
                </div>
              </div>
              <div className="col-span-2 sm:col-span-4 lg:col-span-8 flex justify-end">
                <button type="submit" className="btn-primary">
                  <Plus className="w-4 h-4" /> Save & Auto-Calculate Internal Total
                </button>
              </div>
            </form>
          )}

          <div className="card-surface p-5">
            <h3 className="text-sm font-bold text-[#0F274A] mb-4">Internal Tests & Assessment Breakdown</h3>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={filteredInternals.slice(0, 10)}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="subject_code" tick={{ fontSize: 12 }} />
                  <YAxis domain={[0, 25]} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="test1" name="Test 1" fill="#94A3B8" />
                  <Bar dataKey="test2" name="Test 2" fill="#1D4ED8" />
                  <Bar dataKey="test3" name="Test 3" fill="#0D9488" />
                  <Bar dataKey="total_internal" name="Weighted Total (/25)" fill="#0F274A" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="card-surface overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Sem</th>
                  <th className="px-4 py-3">Subject</th>
                  <th className="px-4 py-3 text-right">Test 1 (/25)</th>
                  <th className="px-4 py-3 text-right">Test 2 (/25)</th>
                  <th className="px-4 py-3 text-right">Test 3 (/25)</th>
                  <th className="px-4 py-3 text-right">Assign (/5)</th>
                  <th className="px-4 py-3 text-right">Att (/3)</th>
                  <th className="px-4 py-3 text-right">Prac (/2)</th>
                  <th className="px-4 py-3 text-right">Internal Total (/25)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredInternals.map((im) => (
                  <tr key={im.id} className="hover:bg-slate-50/80">
                    <td className="px-4 py-3 font-semibold">Sem {im.semester_number}</td>
                    <td className="px-4 py-3">
                      <span className="font-mono text-[#1D4ED8] mr-2">{im.subject_code}</span>
                      {im.subject_name}
                    </td>
                    <td className="px-4 py-3 text-right">{im.test1}</td>
                    <td className="px-4 py-3 text-right">{im.test2}</td>
                    <td className="px-4 py-3 text-right">{im.test3}</td>
                    <td className="px-4 py-3 text-right">{im.assignment_marks}</td>
                    <td className="px-4 py-3 text-right">{im.attendance_marks}</td>
                    <td className="px-4 py-3 text-right">{im.practical_marks}</td>
                    <td className="px-4 py-3 text-right font-bold text-[#0F274A]">{im.total_internal.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 3: ATTENDANCE */}
      {activeTab === 'attendance' && (
        <div className="space-y-6">
          {isStaff && (
            <form onSubmit={handleSaveAttendance} className="card-surface p-5 grid grid-cols-2 sm:grid-cols-5 gap-3 items-end">
              <div className="col-span-2">
                <label className="block text-xs font-semibold text-slate-700 mb-1">Subject</label>
                <select className="input-field" value={attForm.subject_id} onChange={(e) => setAttForm({ ...attForm, subject_id: e.target.value })}>
                  {subjects.map((s) => (
                    <option key={s.id} value={s.id}>{s.code} — {s.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Month / Period</label>
                <input className="input-field" value={attForm.month_label} onChange={(e) => setAttForm({ ...attForm, month_label: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Working Days</label>
                <input type="number" min={1} className="input-field" value={attForm.working_days} onChange={(e) => setAttForm({ ...attForm, working_days: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Present Days</label>
                <input type="number" min={0} className="input-field" value={attForm.present_days} onChange={(e) => setAttForm({ ...attForm, present_days: e.target.value })} />
              </div>
              <div className="col-span-2 sm:col-span-5 flex justify-end">
                <button type="submit" className="btn-primary">
                  <Plus className="w-4 h-4" /> Save Attendance Record
                </button>
              </div>
            </form>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="card-surface p-4">
              <p className="text-xs text-slate-500 font-semibold">Overall Attendance</p>
              <p className="text-2xl font-bold text-[#0F274A] mt-1">{attendance.overall_attendance_pct}%</p>
            </div>
            <div className="card-surface p-4">
              <p className="text-xs text-slate-500 font-semibold">Present / Working Days</p>
              <p className="text-2xl font-bold text-[#0D9488] mt-1">
                {attendance.total_present_days || 0} / {attendance.total_working_days || 0}
              </p>
            </div>
            <div className="card-surface p-4">
              <p className="text-xs text-slate-500 font-semibold">Absent Days (Min Policy: {attendance.minimum_threshold}%)</p>
              <p className="text-2xl font-bold text-red-600 mt-1">{attendance.total_absent_days || 0}</p>
            </div>
          </div>

          <div className="card-surface overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Sem</th>
                  <th className="px-4 py-3">Subject</th>
                  <th className="px-4 py-3">Period</th>
                  <th className="px-4 py-3 text-right">Working</th>
                  <th className="px-4 py-3 text-right">Present</th>
                  <th className="px-4 py-3 text-right">Absent</th>
                  <th className="px-4 py-3 w-48">Attendance %</th>
                  <th className="px-4 py-3 text-center">Policy Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredAttendance.map((a) => (
                  <tr key={a.id} className="hover:bg-slate-50/80">
                    <td className="px-4 py-3 font-semibold">Sem {a.semester_number}</td>
                    <td className="px-4 py-3">
                      <span className="font-mono text-[#1D4ED8] mr-2">{a.subject_code}</span>
                      {a.subject_name}
                    </td>
                    <td className="px-4 py-3 text-slate-500">{a.month_label}</td>
                    <td className="px-4 py-3 text-right">{a.working_days}</td>
                    <td className="px-4 py-3 text-right">{a.present_days}</td>
                    <td className="px-4 py-3 text-right">{a.absent_days}</td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <div className="flex-1 h-2 bg-slate-100 rounded-full overflow-hidden">
                          <div
                            className={`h-full rounded-full ${a.below_threshold ? 'bg-red-600' : 'bg-[#0D9488]'}`}
                            style={{ width: `${Math.min(100, a.attendance_pct)}%` }}
                          />
                        </div>
                        <span className="font-semibold w-12 text-right">{a.attendance_pct}%</span>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-center">
                      <StatusBadge label={a.below_threshold ? 'Below Threshold' : 'Satisfactory'} variant={a.below_threshold ? 'danger' : 'success'} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 4: GPA & CGPA */}
      {activeTab === 'gpa' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="card-surface p-5">
              <h3 className="text-sm font-bold text-[#0F274A] mb-1">Credit-Weighted GPA & Cumulative CGPA</h3>
              <p className="text-xs text-slate-500 mb-4">
                Formula: GPA = Sum(Credit &times; Grade Point) / Total Credits &bull; Current CGPA: <strong>{gpaData.current_cgpa?.toFixed(2)}</strong>
              </p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={gpaData.semesters || []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="semester_number" tickFormatter={(v) => `Sem ${v}`} tick={{ fontSize: 12 }} />
                    <YAxis domain={[0, 10]} tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Legend />
                    <Line type="monotone" dataKey="gpa" name="GPA" stroke="#1D4ED8" strokeWidth={2.5} />
                    <Line type="monotone" dataKey="cgpa" name="CGPA" stroke="#0D9488" strokeWidth={2.5} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card-surface p-5">
              <h3 className="text-sm font-bold text-[#0F274A] mb-1">Configurable Institutional Grade Boundaries</h3>
              <p className="text-xs text-slate-500 mb-4">Used to validate all GPA & CGPA calculations</p>
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                  <tr>
                    <th className="px-3 py-2">Grade</th>
                    <th className="px-3 py-2">Marks Range</th>
                    <th className="px-3 py-2">Grade Point</th>
                    <th className="px-3 py-2">Description</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {gradeBoundaries.map((g) => (
                    <tr key={g.grade}>
                      <td className="px-3 py-2 font-bold text-[#0F274A]">{g.grade}</td>
                      <td className="px-3 py-2">{g.min_marks} – {g.max_marks}</td>
                      <td className="px-3 py-2 font-semibold">{g.grade_point}</td>
                      <td className="px-3 py-2 text-slate-600">{g.label}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="card-surface overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Semester</th>
                  <th className="px-4 py-3 text-right">Total Credits</th>
                  <th className="px-4 py-3 text-right">Earned Credits</th>
                  <th className="px-4 py-3 text-right">Semester GPA</th>
                  <th className="px-4 py-3 text-right">Cumulative CGPA</th>
                  <th className="px-4 py-3 text-right">Percentage</th>
                  <th className="px-4 py-3 text-right">Backlogs</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(gpaData.semesters || []).map((s) => (
                  <tr key={s.semester_number}>
                    <td className="px-4 py-3 font-semibold">Semester {s.semester_number}</td>
                    <td className="px-4 py-3 text-right">{s.total_credits}</td>
                    <td className="px-4 py-3 text-right">{s.earned_credits}</td>
                    <td className="px-4 py-3 text-right font-bold text-[#1D4ED8]">{s.gpa.toFixed(2)}</td>
                    <td className="px-4 py-3 text-right font-bold text-[#0D9488]">{s.cgpa.toFixed(2)}</td>
                    <td className="px-4 py-3 text-right">{s.percentage.toFixed(1)}%</td>
                    <td className="px-4 py-3 text-right">{s.backlogs_in_sem}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
