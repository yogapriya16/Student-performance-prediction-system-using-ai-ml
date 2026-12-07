import { useEffect, useState } from 'react';
import { Save, Shield, UserCircle } from 'lucide-react';
import api from '../api/client';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';

export default function ProfilePage() {
  const { user, refreshMe } = useAuth();
  const [form, setForm] = useState({
    full_name: user?.full_name || '',
    phone: user?.student?.phone || user?.faculty?.phone || '',
    avatar_url: user?.avatar_url || '',
    study_hours_weekly: user?.student?.study_hours_weekly || 10,
    guardian_name: user?.student?.guardian_name || '',
  });
  const [history, setHistory] = useState([]);
  const [savedMsg, setSavedMsg] = useState('');

  useEffect(() => {
    api.get('/auth/login-history').then((res) => setHistory(res.data || [])).catch(() => {});
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    setSavedMsg('');
    await api.put('/auth/profile', {
      ...form,
      study_hours_weekly: Number(form.study_hours_weekly),
    });
    await refreshMe();
    setSavedMsg('Profile updated successfully.');
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-[#0F274A]">Account Profile & Login History</h1>
        <p className="text-xs text-slate-500 mt-0.5">Manage your account settings and review recent login sessions</p>
      </div>

      {savedMsg && (
        <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 font-medium">
          {savedMsg}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <form onSubmit={handleSave} className="lg:col-span-5 card-surface p-5 space-y-4">
          <div className="flex items-center gap-3 pb-3 border-b border-slate-200">
            <UserCircle className="w-8 h-8 text-[#1D4ED8]" />
            <div>
              <p className="text-sm font-bold text-[#0F274A]">{user?.full_name}</p>
              <p className="text-xs text-slate-500">
                {user?.email} &bull; Active Sessions: {user?.active_sessions_count || 1}
              </p>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
            <input className="input-field" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Phone</label>
            <input className="input-field" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Profile Picture URL (Optional)</label>
            <input className="input-field" placeholder="https://..." value={form.avatar_url} onChange={(e) => setForm({ ...form, avatar_url: e.target.value })} />
          </div>
          {user?.role === 'student' && (
            <>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Weekly Study Hours</label>
                <input type="number" step="0.5" min={0} max={80} className="input-field" value={form.study_hours_weekly} onChange={(e) => setForm({ ...form, study_hours_weekly: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Guardian Name</label>
                <input className="input-field" value={form.guardian_name} onChange={(e) => setForm({ ...form, guardian_name: e.target.value })} />
              </div>
            </>
          )}
          <button type="submit" className="btn-primary w-full">
            <Save className="w-4 h-4" /> Save Profile Changes
          </button>
        </form>

        <div className="lg:col-span-7 card-surface overflow-hidden">
          <div className="p-4 border-b border-slate-200 flex items-center gap-2">
            <Shield className="w-4 h-4 text-[#0D9488]" />
            <h2 className="text-sm font-bold text-[#0F274A]">My Recent Login Activity</h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                <tr>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">IP Address</th>
                  <th className="px-4 py-3">Device / Browser</th>
                  <th className="px-4 py-3">Location</th>
                  <th className="px-4 py-3 text-center">Security</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {history.map((h) => (
                  <tr key={h.id}>
                    <td className="px-4 py-3">
                      <StatusBadge label={h.success ? 'Success' : 'Failed'} variant={h.success ? 'success' : 'danger'} />
                    </td>
                    <td className="px-4 py-3 font-mono">{h.ip_address}</td>
                    <td className="px-4 py-3">{h.browser} ({h.os_name})</td>
                    <td className="px-4 py-3 text-slate-600">{h.location_label}</td>
                    <td className="px-4 py-3 text-center">
                      <StatusBadge label={h.is_suspicious ? 'Flagged' : 'Normal'} variant={h.is_suspicious ? 'warning' : 'neutral'} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
