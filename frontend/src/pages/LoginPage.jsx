import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { GraduationCap, KeyRound, Lock, ShieldCheck, UserPlus } from 'lucide-react';
import api from '../api/client';
import { useAuth } from '../context/AuthContext';

export default function LoginPage() {
  const { login, user } = useAuth();
  const navigate = useNavigate();

  const [tab, setTab] = useState('login');
  const [departments, setDepartments] = useState([]);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');
  const [submitting, setSubmitting] = useState(false);

  // Login state
  const [username, setUsername] = useState('student1');
  const [password, setPassword] = useState('Student@123');
  const [simulateUnusual, setSimulateUnusual] = useState(false);

  // Register state
  const [regForm, setRegForm] = useState({
    username: '',
    email: '',
    password: '',
    full_name: '',
    role: 'student',
    register_no: '',
    employee_id: '',
    department_id: '',
    current_semester: 1,
    current_year: 1,
    phone: '',
  });

  // Forgot / Reset password state
  const [resetEmail, setResetEmail] = useState('');
  const [resetToken, setResetToken] = useState('');
  const [newPassword, setNewPassword] = useState('');

  useEffect(() => {
    if (user) {
      navigate(user.role === 'admin' ? '/admin' : '/dashboard');
    }
  }, [user, navigate]);

  useEffect(() => {
    api.get('/academics/departments').then((res) => {
      setDepartments(res.data || []);
      if (res.data?.length) {
        setRegForm((prev) => ({ ...prev, department_id: res.data[0].id }));
      }
    }).catch(() => {});
  }, []);

  const handleLogin = async (e) => {
    e.preventDefault();
    setError('');
    setSuccessMsg('');
    setSubmitting(true);
    try {
      const payload = { username, password };
      if (simulateUnusual) {
        payload.simulated_hour = 3;
        payload.simulated_location = 'External Unrecognized Geo (Demo)';
      }
      const data = await login(payload);
      navigate(data.user.role === 'admin' ? '/admin' : '/dashboard');
    } catch (err) {
      setError(err.response?.data?.detail || 'Login failed. Please check your credentials.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    setError('');
    setSuccessMsg('');
    setSubmitting(true);
    try {
      await api.post('/auth/register', {
        ...regForm,
        department_id: Number(regForm.department_id),
        current_semester: Number(regForm.current_semester),
        current_year: Number(regForm.current_year),
      });
      setSuccessMsg('Registration successful! You can now sign in with your credentials.');
      setUsername(regForm.username);
      setPassword(regForm.password);
      setTab('login');
    } catch (err) {
      setError(err.response?.data?.detail || 'Registration failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleForgot = async (e) => {
    e.preventDefault();
    setError('');
    setSuccessMsg('');
    setSubmitting(true);
    try {
      const { data } = await api.post('/auth/forgot-password', { email: resetEmail });
      setSuccessMsg(
        data.demo_reset_token
          ? `${data.message} Demo Token: ${data.demo_reset_token}`
          : data.message
      );
      if (data.demo_reset_token) {
        setResetToken(data.demo_reset_token);
      }
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not initiate password reset.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleReset = async (e) => {
    e.preventDefault();
    setError('');
    setSuccessMsg('');
    setSubmitting(true);
    try {
      const { data } = await api.post('/auth/reset-password', {
        token: resetToken,
        new_password: newPassword,
      });
      setSuccessMsg(data.message);
      setTab('login');
    } catch (err) {
      setError(err.response?.data?.detail || 'Password reset failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const demoAccounts = [
    { label: 'Student (Top)', u: 'student1', p: 'Student@123' },
    { label: 'Student (At-Risk)', u: 'student5', p: 'Student@123' },
    { label: 'Faculty', u: 'faculty1', p: 'Faculty@123' },
    { label: 'Administrator', u: 'admin', p: 'Admin@123' },
  ];

  return (
    <div className="min-h-screen bg-gradient-to-br from-[#0F274A] via-[#133668] to-[#0D9488] flex items-center justify-center p-4">
      <div className="w-full max-w-5xl grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
        {/* Left Hero Panel */}
        <div className="lg:col-span-5 bg-white/10 backdrop-blur-md border border-white/15 rounded-2xl p-7 text-white flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-3 mb-6">
              <div className="w-11 h-11 rounded-xl bg-white/15 flex items-center justify-center">
                <GraduationCap className="w-6 h-6 text-teal-300" />
              </div>
              <div>
                <h1 className="text-xl font-bold tracking-tight">Smart Academic AI</h1>
                <p className="text-xs text-slate-200">Performance Prediction & Analytics</p>
              </div>
            </div>
            <h2 className="text-2xl font-bold leading-snug mb-3">
              Intelligent Academic Monitoring, ML Forecasting & Campus Security
            </h2>
            <p className="text-sm text-slate-200 leading-relaxed mb-6">
              Real-time GPA/CGPA tracking, scikit-learn performance prediction, risk detection,
              certificate workflows, Smart Academic Assistant chatbot, and login anomaly detection.
            </p>
          </div>

          <div className="bg-black/20 rounded-xl p-4 border border-white/10">
            <p className="text-xs font-semibold uppercase tracking-wider text-teal-200 mb-2.5 flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4" /> Quick Demo Credentials
            </p>
            <div className="grid grid-cols-2 gap-2">
              {demoAccounts.map((acc) => (
                <button
                  key={acc.u}
                  type="button"
                  onClick={() => {
                    setTab('login');
                    setUsername(acc.u);
                    setPassword(acc.p);
                    setError('');
                  }}
                  className="text-left p-2 rounded-lg bg-white/10 hover:bg-white/20 transition-colors cursor-pointer"
                >
                  <p className="text-xs font-semibold text-white">{acc.label}</p>
                  <p className="text-[11px] text-slate-300 font-mono">{acc.u}</p>
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Right Form Card */}
        <div className="lg:col-span-7 bg-white rounded-2xl shadow-xl p-6 sm:p-8 flex flex-col justify-center">
          <div className="flex gap-2 mb-6 bg-slate-100 p-1 rounded-xl">
            {[
              { id: 'login', label: 'Sign In', icon: Lock },
              { id: 'register', label: 'Register', icon: UserPlus },
              { id: 'forgot', label: 'Reset Password', icon: KeyRound },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    setTab(item.id);
                    setError('');
                    setSuccessMsg('');
                  }}
                  className={`flex-1 flex items-center justify-center gap-1.5 py-2 rounded-lg text-xs font-semibold transition-all cursor-pointer ${
                    tab === item.id
                      ? 'bg-[#0F274A] text-white shadow-sm'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  {item.label}
                </button>
              );
            })}
          </div>

          {error && (
            <div className="mb-4 p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700 font-medium">
              {error}
            </div>
          )}
          {successMsg && (
            <div className="mb-4 p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 font-medium break-all">
              {successMsg}
            </div>
          )}

          {tab === 'login' && (
            <form onSubmit={handleLogin} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">Username or Email</label>
                <input
                  type="text"
                  required
                  className="input-field"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="Enter username or email"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1.5">Password</label>
                <input
                  type="password"
                  required
                  className="input-field"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter password"
                />
              </div>
              <label className="flex items-center gap-2 text-xs text-slate-600 cursor-pointer">
                <input
                  type="checkbox"
                  checked={simulateUnusual}
                  onChange={(e) => setSimulateUnusual(e.target.checked)}
                  className="rounded border-slate-300"
                />
                Simulate off-hours (03:00 UTC) / external IP login to test anomaly detection
              </label>
              <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
                {submitting ? 'Signing in...' : 'Sign In to Portal'}
              </button>
            </form>
          )}

          {tab === 'register' && (
            <form onSubmit={handleRegister} className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
                <input
                  required
                  className="input-field"
                  value={regForm.full_name}
                  onChange={(e) => setRegForm({ ...regForm, full_name: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Username</label>
                <input
                  required
                  className="input-field"
                  value={regForm.username}
                  onChange={(e) => setRegForm({ ...regForm, username: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Email</label>
                <input
                  type="email"
                  required
                  className="input-field"
                  value={regForm.email}
                  onChange={(e) => setRegForm({ ...regForm, email: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Password</label>
                <input
                  type="password"
                  required
                  minLength={6}
                  className="input-field"
                  value={regForm.password}
                  onChange={(e) => setRegForm({ ...regForm, password: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Role</label>
                <select
                  className="input-field"
                  value={regForm.role}
                  onChange={(e) => setRegForm({ ...regForm, role: e.target.value })}
                >
                  <option value="student">Student</option>
                  <option value="faculty">Faculty</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Department</label>
                <select
                  className="input-field"
                  value={regForm.department_id}
                  onChange={(e) => setRegForm({ ...regForm, department_id: e.target.value })}
                >
                  {departments.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.code} — {d.name}
                    </option>
                  ))}
                </select>
              </div>
              {regForm.role === 'student' ? (
                <>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">Register No</label>
                    <input
                      className="input-field"
                      placeholder="e.g., 26CS110"
                      value={regForm.register_no}
                      onChange={(e) => setRegForm({ ...regForm, register_no: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">Semester</label>
                    <input
                      type="number"
                      min={1}
                      max={8}
                      className="input-field"
                      value={regForm.current_semester}
                      onChange={(e) => setRegForm({ ...regForm, current_semester: e.target.value })}
                    />
                  </div>
                </>
              ) : (
                <div className="sm:col-span-2">
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Employee ID</label>
                  <input
                    className="input-field"
                    placeholder="e.g., FAC205"
                    value={regForm.employee_id}
                    onChange={(e) => setRegForm({ ...regForm, employee_id: e.target.value })}
                  />
                </div>
              )}
              <div className="sm:col-span-2 pt-1">
                <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
                  {submitting ? 'Creating Account...' : 'Create Account'}
                </button>
              </div>
            </form>
          )}

          {tab === 'forgot' && (
            <div className="space-y-5">
              <form onSubmit={handleForgot} className="space-y-3">
                <label className="block text-xs font-semibold text-slate-700">Step 1: Request Reset Token</label>
                <div className="flex gap-2">
                  <input
                    type="email"
                    required
                    className="input-field"
                    placeholder="Registered email address"
                    value={resetEmail}
                    onChange={(e) => setResetEmail(e.target.value)}
                  />
                  <button type="submit" disabled={submitting} className="btn-secondary shrink-0">
                    Get Token
                  </button>
                </div>
              </form>
              <form onSubmit={handleReset} className="space-y-3 pt-3 border-t border-slate-200">
                <label className="block text-xs font-semibold text-slate-700">Step 2: Apply New Password</label>
                <input
                  required
                  className="input-field"
                  placeholder="Paste reset token"
                  value={resetToken}
                  onChange={(e) => setResetToken(e.target.value)}
                />
                <input
                  type="password"
                  required
                  minLength={6}
                  className="input-field"
                  placeholder="New password (min 6 characters)"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                />
                <button type="submit" disabled={submitting} className="btn-primary w-full">
                  Reset Password
                </button>
              </form>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
