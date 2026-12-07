import { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  Award,
  BookOpen,
  BrainCircuit,
  CalendarCheck,
  Download,
  Lightbulb,
  TrendingUp,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import api, { downloadAuthorizedFile } from '../api/client';
import StatCard from '../components/StatCard';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';

export default function StudentDashboardPage() {
  const { user } = useAuth();
  const [students, setStudents] = useState([]);
  const [selectedStudentId, setSelectedStudentId] = useState('');
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const init = async () => {
      try {
        if (user?.role === 'faculty' || user?.role === 'admin') {
          const stRes = await api.get('/academics/students');
          setStudents(stRes.data || []);
          if (stRes.data?.length) {
            setSelectedStudentId(String(stRes.data[0].id));
          } else {
            setLoading(false);
          }
        } else {
          const dashRes = await api.get('/academics/student-dashboard');
          setData(dashRes.data);
          setLoading(false);
        }
      } catch (err) {
        setError(err.response?.data?.detail || 'Failed to load dashboard.');
        setLoading(false);
      }
    };
    init();
  }, [user]);

  useEffect(() => {
    if ((user?.role === 'faculty' || user?.role === 'admin') && selectedStudentId) {
      setLoading(true);
      api
        .get(`/academics/student-dashboard?student_id=${selectedStudentId}`)
        .then((res) => {
          setData(res.data);
          setError('');
        })
        .catch((err) => setError(err.response?.data?.detail || 'Failed to load student data.'))
        .finally(() => setLoading(false));
    }
  }, [selectedStudentId, user]);

  const currentSemSubjects = useMemo(() => {
    if (!data) return [];
    const sem = data.profile.current_semester;
    const rows = data.semester_results.filter((r) => r.semester_number === sem);
    return rows.length ? rows : data.semester_results.slice(-6);
  }, [data]);

  const attendanceSummaryPie = useMemo(() => {
    if (!data) return [];
    const totalW = data.attendance.reduce((s, a) => s + a.working_days, 0);
    const totalP = data.attendance.reduce((s, a) => s + a.present_days, 0);
    const totalA = Math.max(0, totalW - totalP);
    return [
      { name: 'Present Days', value: totalP, color: '#0D9488' },
      { name: 'Absent Days', value: totalA, color: '#DC2626' },
    ];
  }, [data]);

  if (loading) {
    return <div className="p-8 text-center text-sm text-slate-500">Loading academic dashboard...</div>;
  }

  if (error || !data) {
    return (
      <div className="card-surface p-6 text-sm text-red-700 bg-red-50 border-red-200">
        {error || 'No student record available.'}
      </div>
    );
  }

  const { profile, kpis, gpa_progression, risk_analysis, ml_prediction } = data;

  return (
    <div className="space-y-6">
      {/* Header & Student Selector */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-[#0F274A]">Student Academic Dashboard</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Live database analytics, GPA progression, attendance health, and ML performance forecast
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          {(user?.role === 'faculty' || user?.role === 'admin') && students.length > 0 && (
            <select
              className="input-field w-64"
              value={selectedStudentId}
              onChange={(e) => setSelectedStudentId(e.target.value)}
            >
              {students.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.register_no} — {s.full_name} ({s.department_code})
                </option>
              ))}
            </select>
          )}
          <button
            onClick={() => downloadAuthorizedFile(`/academics/report/${profile.id}/pdf`, `${profile.register_no}_report.pdf`)}
            className="btn-primary"
          >
            <Download className="w-4 h-4" />
            Export PDF Report
          </button>
        </div>
      </div>

      {/* Student Profile Banner */}
      <div className="card-surface p-5 bg-gradient-to-r from-[#0F274A] to-[#1D4ED8] text-white border-0">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className="w-14 h-14 rounded-2xl bg-white/15 border border-white/25 flex items-center justify-center text-lg font-extrabold shrink-0">
              {profile.avatar_url ? (
                <img src={profile.avatar_url} alt={profile.full_name} className="w-14 h-14 rounded-2xl object-cover" />
              ) : (
                profile.full_name.split(' ').map((n) => n[0]).join('').slice(0, 2).toUpperCase()
              )}
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2.5">
                <h2 className="text-lg font-bold">{profile.full_name}</h2>
                <span className="px-2.5 py-0.5 rounded-full text-xs font-mono bg-white/15 border border-white/20">
                  {profile.register_no}
                </span>
              </div>
              <p className="text-xs text-blue-100 mt-1">
                {profile.department_name} &bull; Year {profile.current_year} &bull; Semester {profile.current_semester} &bull; Section {profile.section}
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge label={kpis.performance_category} />
            <StatusBadge label={kpis.academic_risk_status} />
          </div>
        </div>
      </div>

      {/* KPI Cards Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        <StatCard
          title="Overall Attendance"
          value={`${kpis.overall_attendance_pct}%`}
          subtitle={`Min required: ${kpis.attendance_threshold}%`}
          icon={CalendarCheck}
          accent={kpis.overall_attendance_pct < kpis.attendance_threshold ? 'red' : 'teal'}
        />
        <StatCard
          title="Current Sem GPA"
          value={kpis.current_semester_gpa.toFixed(2)}
          subtitle={`Sem ${profile.current_semester} credit-weighted`}
          icon={TrendingUp}
          accent="blue"
        />
        <StatCard
          title="Overall CGPA"
          value={`${kpis.overall_cgpa.toFixed(2)}`}
          subtitle={`Backlogs: ${kpis.total_backlogs}`}
          icon={BookOpen}
          accent="navy"
        />
        <StatCard
          title="Internal Marks"
          value={`${kpis.avg_internal_marks.toFixed(1)} / 25`}
          subtitle="Current sem average"
          icon={Award}
          accent="teal"
        />
        <StatCard
          title="ML Predicted GPA"
          value={kpis.predicted_gpa.toFixed(2)}
          subtitle={kpis.performance_category}
          icon={BrainCircuit}
          accent="blue"
        />
        <StatCard
          title="Certificates"
          value={kpis.certificates_count}
          subtitle={`${kpis.approved_certificates_count} approved`}
          icon={Award}
          accent="green"
        />
      </div>

      {/* Attendance Progress Bar & Risk Banner */}
      {kpis.overall_attendance_pct < kpis.attendance_threshold && (
        <div className="p-4 rounded-xl bg-red-50 border border-red-200 flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 text-red-600 shrink-0 mt-0.5" />
          <div className="text-xs text-red-800">
            <p className="font-bold">Attendance Alert: Below {kpis.attendance_threshold}% Requirement</p>
            <p className="mt-0.5">
              Overall attendance is {kpis.overall_attendance_pct}%. {risk_analysis.summary_message}
            </p>
          </div>
        </div>
      )}

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card-surface p-5">
          <h3 className="text-sm font-bold text-[#0F274A] mb-1">GPA & CGPA Progression Across Semesters</h3>
          <p className="text-xs text-slate-500 mb-4">Credit-weighted GPA and cumulative CGPA from semester records</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={gpa_progression}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="semester_number" tickFormatter={(v) => `Sem ${v}`} tick={{ fontSize: 12 }} />
                <YAxis domain={[0, 10]} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="gpa" name="Semester GPA" stroke="#1D4ED8" strokeWidth={2.5} dot={{ r: 4 }} />
                <Line type="monotone" dataKey="cgpa" name="Cumulative CGPA" stroke="#0D9488" strokeWidth={2.5} dot={{ r: 4 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-surface p-5">
          <h3 className="text-sm font-bold text-[#0F274A] mb-1">Semester-Wise Percentage Performance</h3>
          <p className="text-xs text-slate-500 mb-4">Overall semester percentage trend over completed semesters</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={gpa_progression}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="semester_number" tickFormatter={(v) => `Sem ${v}`} tick={{ fontSize: 12 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="percentage" name="Semester %" fill="#0F274A" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Charts Row 2 */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="card-surface p-5 lg:col-span-2">
          <h3 className="text-sm font-bold text-[#0F274A] mb-1">Subject-Wise Marks Breakdown</h3>
          <p className="text-xs text-slate-500 mb-4">Internal (25) + External (75) = Total (100)</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={currentSemSubjects}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="subject_code" tick={{ fontSize: 12 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="internal_marks" name="Internal (/25)" stackId="a" fill="#0D9488" />
                <Bar dataKey="external_marks" name="External (/75)" stackId="a" fill="#1D4ED8" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-surface p-5">
          <h3 className="text-sm font-bold text-[#0F274A] mb-1">Overall Attendance Ratio</h3>
          <p className="text-xs text-slate-500 mb-2">Present vs. Absent Days</p>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={attendanceSummaryPie} dataKey="value" nameKey="name" innerRadius={48} outerRadius={76} paddingAngle={3}>
                  {attendanceSummaryPie.map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2">
            <div className="flex justify-between text-xs font-semibold mb-1">
              <span>Attendance Health</span>
              <span>{kpis.overall_attendance_pct}%</span>
            </div>
            <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
              <div
                className={`h-full rounded-full ${
                  kpis.overall_attendance_pct >= kpis.attendance_threshold ? 'bg-[#0D9488]' : 'bg-red-600'
                }`}
                style={{ width: `${Math.min(100, kpis.overall_attendance_pct)}%` }}
              />
            </div>
          </div>
        </div>
      </div>

      {/* ML Prediction & Personalized Suggestions */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="card-surface p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-bold text-[#0F274A] flex items-center gap-2">
              <BrainCircuit className="w-4 h-4 text-[#1D4ED8]" />
              AI Academic Performance Prediction
            </h3>
            <StatusBadge label={ml_prediction.performance_category} />
          </div>
          <div className="grid grid-cols-3 gap-3 mb-4">
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
              <p className="text-[11px] text-slate-500 font-semibold">Predicted GPA</p>
              <p className="text-lg font-bold text-[#0F274A]">{ml_prediction.predicted_gpa.toFixed(2)}</p>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
              <p className="text-[11px] text-slate-500 font-semibold">Expected Range</p>
              <p className="text-lg font-bold text-[#1D4ED8]">
                {ml_prediction.expected_gpa_range[0]}–{ml_prediction.expected_gpa_range[1]}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
              <p className="text-[11px] text-slate-500 font-semibold">Model Confidence</p>
              <p className="text-lg font-bold text-[#0D9488]">{ml_prediction.confidence_score}%</p>
            </div>
          </div>
          <p className="text-[11px] text-slate-500 italic">{ml_prediction.dataset_notice}</p>
        </div>

        <div className="card-surface p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-bold text-[#0F274A] flex items-center gap-2">
              <Lightbulb className="w-4 h-4 text-amber-500" />
              Academic Risk & Improvement Suggestions
            </h3>
            <StatusBadge label={risk_analysis.risk_level} />
          </div>
          <p className="text-xs text-slate-700 font-medium mb-3 bg-slate-50 p-3 rounded-xl border border-slate-200">
            {risk_analysis.summary_message}
          </p>
          <ul className="space-y-2">
            {ml_prediction.improvement_recommendations.map((tip, idx) => (
              <li key={idx} className="text-xs text-slate-600 flex items-start gap-2">
                <span className="w-1.5 h-1.5 rounded-full bg-[#0D9488] mt-1.5 shrink-0" />
                <span>{tip}</span>
              </li>
            ))}
          </ul>
          <p className="text-[11px] text-slate-400 mt-3">{risk_analysis.disclaimer}</p>
        </div>
      </div>
    </div>
  );
}
