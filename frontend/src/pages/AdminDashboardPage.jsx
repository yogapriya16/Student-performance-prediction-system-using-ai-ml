import { useEffect, useState } from 'react';
import {
  AlertTriangle,
  Award,
  BrainCircuit,
  Building2,
  CalendarCheck,
  Download,
  FileSpreadsheet,
  GraduationCap,
  Plus,
  Settings,
  ShieldAlert,
  Trash2,
  Users,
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

export default function AdminDashboardPage() {
  const [analytics, setAnalytics] = useState(null);
  const [students, setStudents] = useState([]);
  const [faculty, setFaculty] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [rules, setRules] = useState([]);
  const [tab, setTab] = useState('overview');
  const [feedback, setFeedback] = useState('');

  // Forms
  const [studentForm, setStudentForm] = useState({
    username: '',
    email: '',
    password: 'Student@123',
    full_name: '',
    register_no: '',
    department_id: '',
    current_year: 1,
    current_semester: 1,
    section: 'A',
  });
  const [facultyForm, setFacultyForm] = useState({
    username: '',
    email: '',
    password: 'Faculty@123',
    full_name: '',
    employee_id: '',
    department_id: '',
    designation: 'Assistant Professor',
    specialization: '',
  });
  const [deptForm, setDeptForm] = useState({
    code: '',
    name: '',
    hod_name: '',
    description: '',
  });
  const [minAttendanceInput, setMinAttendanceInput] = useState('75');

  const loadAll = async () => {
    const [ovR, stR, facR, deptR, rulesR] = await Promise.all([
      api.get('/admin/overview'),
      api.get('/academics/students'),
      api.get('/admin/faculty'),
      api.get('/academics/departments'),
      api.get('/academics/rules'),
    ]);
    setAnalytics(ovR.data);
    setStudents(stR.data || []);
    setFaculty(facR.data || []);
    setDepartments(deptR.data || []);
    setRules(rulesR.data || []);

    const attRule = (rulesR.data || []).find((r) => r.rule_key === 'attendance_rule');
    if (attRule?.rule_value?.minimum_percentage) {
      setMinAttendanceInput(String(attRule.rule_value.minimum_percentage));
    }
    if (deptR.data?.length) {
      setStudentForm((p) => ({ ...p, department_id: p.department_id || deptR.data[0].id }));
      setFacultyForm((p) => ({ ...p, department_id: p.department_id || deptR.data[0].id }));
    }
  };

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  const handleAddStudent = async (e) => {
    e.preventDefault();
    setFeedback('');
    try {
      await api.post('/academics/students', {
        ...studentForm,
        department_id: Number(studentForm.department_id),
        current_year: Number(studentForm.current_year),
        current_semester: Number(studentForm.current_semester),
      });
      setFeedback(`Student ${studentForm.register_no} created.`);
      setStudentForm({ ...studentForm, username: '', email: '', full_name: '', register_no: '' });
      await loadAll();
    } catch (err) {
      setFeedback(err.response?.data?.detail || 'Failed to add student.');
    }
  };

  const handleDeleteStudent = async (id) => {
    await api.delete(`/academics/students/${id}`);
    setFeedback('Student deleted.');
    await loadAll();
  };

  const handleAddFaculty = async (e) => {
    e.preventDefault();
    setFeedback('');
    try {
      await api.post('/admin/faculty', {
        ...facultyForm,
        department_id: Number(facultyForm.department_id),
      });
      setFeedback(`Faculty ${facultyForm.employee_id} created.`);
      setFacultyForm({ ...facultyForm, username: '', email: '', full_name: '', employee_id: '' });
      await loadAll();
    } catch (err) {
      setFeedback(err.response?.data?.detail || 'Failed to add faculty.');
    }
  };

  const handleDeleteFaculty = async (id) => {
    await api.delete(`/admin/faculty/${id}`);
    setFeedback('Faculty deleted.');
    await loadAll();
  };

  const handleAddDept = async (e) => {
    e.preventDefault();
    setFeedback('');
    try {
      await api.post('/academics/departments', deptForm);
      setFeedback(`Department ${deptForm.code} added.`);
      setDeptForm({ code: '', name: '', hod_name: '', description: '' });
      await loadAll();
    } catch (err) {
      setFeedback(err.response?.data?.detail || 'Failed to add department.');
    }
  };

  const handleDeleteDept = async (id) => {
    try {
      await api.delete(`/academics/departments/${id}`);
      setFeedback('Department deleted.');
      await loadAll();
    } catch (err) {
      setFeedback(err.response?.data?.detail || 'Cannot delete department.');
    }
  };

  const handleSaveMinAttendance = async (e) => {
    e.preventDefault();
    await api.put('/academics/rules/attendance_rule', {
      rule_value: {
        minimum_percentage: Number(minAttendanceInput),
        warning_percentage: Number(minAttendanceInput) + 5,
      },
    });
    setFeedback(`Minimum attendance policy updated to ${minAttendanceInput}%.`);
    await loadAll();
  };

  if (!analytics) {
    return <div className="p-8 text-center text-sm text-slate-500">Loading Admin Command Center...</div>;
  }

  const ov = analytics.overview;
  const riskPieData = [
    { name: 'Low Risk', value: analytics.risk_distribution['Low Risk'] || 0, color: '#0D9488' },
    { name: 'Medium Risk', value: analytics.risk_distribution['Medium Risk'] || 0, color: '#EA580C' },
    { name: 'High Risk', value: analytics.risk_distribution['High Risk'] || 0, color: '#DC2626' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-[#0F274A]">Administrator Command Center</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Institutional analytics, user & department management, configurable academic rules, and exports
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => downloadAuthorizedFile('/admin/export/students-csv', 'students_academic_export.csv')}
            className="btn-secondary"
          >
            <FileSpreadsheet className="w-4 h-4" /> Export CSV
          </button>
          <button
            onClick={() => downloadAuthorizedFile('/admin/report/pdf', 'institutional_analytics_report.pdf')}
            className="btn-primary"
          >
            <Download className="w-4 h-4" /> Export Institutional PDF
          </button>
        </div>
      </div>

      {/* KPI Grid (10 Admin Metrics) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <StatCard title="Total Students" value={ov.total_students} subtitle={`${ov.total_departments} departments`} icon={GraduationCap} accent="navy" />
        <StatCard title="Total Faculty" value={ov.total_faculty} subtitle="Active teaching staff" icon={Users} accent="blue" />
        <StatCard title="Average CGPA" value={ov.average_cgpa.toFixed(2)} subtitle={`Avg Attendance: ${ov.average_attendance}%`} icon={CalendarCheck} accent="teal" />
        <StatCard title="High-Risk Students" value={ov.high_risk_students} subtitle={`${ov.pending_certificates}/${ov.total_certificates} certs pending`} icon={AlertTriangle} accent="red" />
        <StatCard
          title="ML & Security"
          value={`R² ${ov.ml_best_r2}`}
          subtitle={`${ov.suspicious_logins} suspicious login(s)`}
          icon={ShieldAlert}
          accent="amber"
        />
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2 bg-white p-1.5 rounded-xl border border-slate-200">
        {[
          { id: 'overview', label: 'Visual Analytics', icon: BrainCircuit },
          { id: 'students', label: 'Manage Students', icon: GraduationCap },
          { id: 'faculty', label: 'Manage Faculty', icon: Users },
          { id: 'departments', label: 'Departments', icon: Building2 },
          { id: 'rules', label: 'Academic Rules', icon: Settings },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              onClick={() => {
                setTab(t.id);
                setFeedback('');
              }}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold cursor-pointer ${
                tab === t.id ? 'bg-[#0F274A] text-white' : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              <Icon className="w-4 h-4" /> {t.label}
            </button>
          );
        })}
      </div>

      {feedback && (
        <div className="p-3 rounded-xl bg-teal-50 border border-teal-200 text-xs text-teal-800 font-medium">
          {feedback}
        </div>
      )}

      {tab === 'overview' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="card-surface p-5">
            <h3 className="text-sm font-bold text-[#0F274A] mb-3">Department-Wise Performance</h3>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analytics.department_stats}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="code" tick={{ fontSize: 12 }} />
                  <YAxis yAxisId="left" domain={[0, 10]} tick={{ fontSize: 11 }} />
                  <YAxis yAxisId="right" orientation="right" domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar yAxisId="left" dataKey="avg_cgpa" name="Avg CGPA" fill="#1D4ED8" radius={[6, 6, 0, 0]} />
                  <Bar yAxisId="right" dataKey="avg_attendance" name="Avg Att %" fill="#0D9488" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="card-surface p-5">
            <h3 className="text-sm font-bold text-[#0F274A] mb-3">Student Risk Distribution</h3>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={riskPieData} dataKey="value" nameKey="name" innerRadius={48} outerRadius={78} paddingAngle={3}>
                    {riskPieData.map((d) => (
                      <Cell key={d.name} fill={d.color} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="card-surface p-5">
            <h3 className="text-sm font-bold text-[#0F274A] mb-3">Institution Semester GPA Trend</h3>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={analytics.semester_trend}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="semester" tick={{ fontSize: 12 }} />
                  <YAxis domain={[0, 10]} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Line type="monotone" dataKey="avg_gpa" name="Avg GPA" stroke="#0F274A" strokeWidth={2.5} dot={{ r: 4 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {tab === 'students' && (
        <div className="space-y-6">
          <form onSubmit={handleAddStudent} className="card-surface p-5 grid grid-cols-2 sm:grid-cols-4 gap-3 items-end">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
              <input required className="input-field" value={studentForm.full_name} onChange={(e) => setStudentForm({ ...studentForm, full_name: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Register No</label>
              <input required className="input-field" placeholder="26CS201" value={studentForm.register_no} onChange={(e) => setStudentForm({ ...studentForm, register_no: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Username</label>
              <input required className="input-field" value={studentForm.username} onChange={(e) => setStudentForm({ ...studentForm, username: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Email</label>
              <input type="email" required className="input-field" value={studentForm.email} onChange={(e) => setStudentForm({ ...studentForm, email: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Department</label>
              <select className="input-field" value={studentForm.department_id} onChange={(e) => setStudentForm({ ...studentForm, department_id: e.target.value })}>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>{d.code} — {d.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Year</label>
              <input type="number" min={1} max={4} className="input-field" value={studentForm.current_year} onChange={(e) => setStudentForm({ ...studentForm, current_year: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Semester</label>
              <input type="number" min={1} max={8} className="input-field" value={studentForm.current_semester} onChange={(e) => setStudentForm({ ...studentForm, current_semester: e.target.value })} />
            </div>
            <button type="submit" className="btn-primary">
              <Plus className="w-4 h-4" /> Add Student
            </button>
          </form>

          <div className="card-surface overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Reg No</th>
                  <th className="px-4 py-3">Name</th>
                  <th className="px-4 py-3">Dept</th>
                  <th className="px-4 py-3">Sem</th>
                  <th className="px-4 py-3 text-right">CGPA</th>
                  <th className="px-4 py-3 text-right">Attendance</th>
                  <th className="px-4 py-3 text-center">Risk Status</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {students.map((s) => (
                  <tr key={s.id}>
                    <td className="px-4 py-3 font-mono font-semibold text-[#1D4ED8]">{s.register_no}</td>
                    <td className="px-4 py-3 font-medium">{s.full_name}</td>
                    <td className="px-4 py-3">{s.department_code}</td>
                    <td className="px-4 py-3">Sem {s.current_semester}</td>
                    <td className="px-4 py-3 text-right font-bold">{s.current_cgpa.toFixed(2)}</td>
                    <td className="px-4 py-3 text-right">{s.attendance_pct}%</td>
                    <td className="px-4 py-3 text-center"><StatusBadge label={s.risk_level} /></td>
                    <td className="px-4 py-3 text-right">
                      <button onClick={() => handleDeleteStudent(s.id)} className="text-red-600 hover:text-red-800 cursor-pointer">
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

      {tab === 'faculty' && (
        <div className="space-y-6">
          <form onSubmit={handleAddFaculty} className="card-surface p-5 grid grid-cols-2 sm:grid-cols-4 gap-3 items-end">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
              <input required className="input-field" value={facultyForm.full_name} onChange={(e) => setFacultyForm({ ...facultyForm, full_name: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Employee ID</label>
              <input required className="input-field" placeholder="FAC105" value={facultyForm.employee_id} onChange={(e) => setFacultyForm({ ...facultyForm, employee_id: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Username</label>
              <input required className="input-field" value={facultyForm.username} onChange={(e) => setFacultyForm({ ...facultyForm, username: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Email</label>
              <input type="email" required className="input-field" value={facultyForm.email} onChange={(e) => setFacultyForm({ ...facultyForm, email: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Department</label>
              <select className="input-field" value={facultyForm.department_id} onChange={(e) => setFacultyForm({ ...facultyForm, department_id: e.target.value })}>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>{d.code} — {d.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Designation</label>
              <input className="input-field" value={facultyForm.designation} onChange={(e) => setFacultyForm({ ...facultyForm, designation: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Specialization</label>
              <input className="input-field" value={facultyForm.specialization} onChange={(e) => setFacultyForm({ ...facultyForm, specialization: e.target.value })} />
            </div>
            <button type="submit" className="btn-primary">
              <Plus className="w-4 h-4" /> Add Faculty
            </button>
          </form>

          <div className="card-surface overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Employee ID</th>
                  <th className="px-4 py-3">Name</th>
                  <th className="px-4 py-3">Department</th>
                  <th className="px-4 py-3">Designation</th>
                  <th className="px-4 py-3">Email</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {faculty.map((f) => (
                  <tr key={f.id}>
                    <td className="px-4 py-3 font-mono font-semibold text-[#1D4ED8]">{f.employee_id}</td>
                    <td className="px-4 py-3 font-medium">{f.full_name}</td>
                    <td className="px-4 py-3">{f.department_code}</td>
                    <td className="px-4 py-3">{f.designation}</td>
                    <td className="px-4 py-3 text-slate-500">{f.email}</td>
                    <td className="px-4 py-3 text-right">
                      <button onClick={() => handleDeleteFaculty(f.id)} className="text-red-600 hover:text-red-800 cursor-pointer">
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

      {tab === 'departments' && (
        <div className="space-y-6">
          <form onSubmit={handleAddDept} className="card-surface p-5 grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Dept Code</label>
              <input required className="input-field" placeholder="IT" value={deptForm.code} onChange={(e) => setDeptForm({ ...deptForm, code: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Department Name</label>
              <input required className="input-field" value={deptForm.name} onChange={(e) => setDeptForm({ ...deptForm, name: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">HOD Name</label>
              <input className="input-field" value={deptForm.hod_name} onChange={(e) => setDeptForm({ ...deptForm, hod_name: e.target.value })} />
            </div>
            <button type="submit" className="btn-primary">
              <Plus className="w-4 h-4" /> Add Department
            </button>
          </form>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {departments.map((d) => (
              <div key={d.id} className="card-surface p-5 flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between">
                    <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-blue-50 text-blue-700">{d.code}</span>
                    <button onClick={() => handleDeleteDept(d.id)} className="text-red-500 hover:text-red-700 cursor-pointer">
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                  <h4 className="font-bold text-sm text-[#0F274A] mt-3">{d.name}</h4>
                  <p className="text-xs text-slate-500 mt-1">HOD: {d.hod_name || 'TBD'}</p>
                </div>
                <p className="text-xs font-semibold text-[#0D9488] mt-4">{d.student_count} enrolled student(s)</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === 'rules' && (
        <div className="space-y-6">
          <form onSubmit={handleSaveMinAttendance} className="card-surface p-5 flex flex-col sm:flex-row sm:items-end gap-4">
            <div className="flex-1">
              <label className="block text-xs font-bold text-[#0F274A] mb-1">
                Configurable Minimum Attendance Percentage (%)
              </label>
              <p className="text-xs text-slate-500 mb-2">
                Updates attendance alerts across student dashboards, risk detection, and chatbot insights.
              </p>
              <input
                type="number"
                min={50}
                max={95}
                className="input-field max-w-xs"
                value={minAttendanceInput}
                onChange={(e) => setMinAttendanceInput(e.target.value)}
              />
            </div>
            <button type="submit" className="btn-primary">
              <Award className="w-4 h-4" /> Save Attendance Policy
            </button>
          </form>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {rules.map((r) => (
              <div key={r.rule_key} className="card-surface p-5">
                <h4 className="text-sm font-bold text-[#0F274A]">{r.rule_name}</h4>
                <p className="text-xs text-slate-500 mb-3">{r.description}</p>
                <pre className="text-[11px] bg-slate-50 border border-slate-200 rounded-xl p-3 overflow-x-auto text-slate-700">
                  {JSON.stringify(r.rule_value, null, 2)}
                </pre>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
