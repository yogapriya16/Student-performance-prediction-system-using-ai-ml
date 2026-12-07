import { useEffect, useState } from 'react';
import { CheckCircle2, LockOpen, ShieldAlert } from 'lucide-react';
import api from '../api/client';
import StatusBadge from '../components/StatusBadge';

export default function SecurityMonitoringPage() {
  const [alerts, setAlerts] = useState([]);
  const [logins, setLogins] = useState([]);
  const [feedback, setFeedback] = useState('');

  const loadData = async () => {
    const [aR, lR] = await Promise.all([
      api.get('/admin/security/alerts'),
      api.get('/admin/security/logins'),
    ]);
    setAlerts(aR.data || []);
    setLogins(lR.data || []);
  };

  useEffect(() => {
    loadData().catch(() => {});
  }, []);

  const handleUpdateAlert = async (id, status) => {
    await api.put(`/admin/security/alerts/${id}`, {
      status,
      review_notes: `Reviewed by admin (${status})`,
    });
    setFeedback(`Alert #${id} marked as ${status}.`);
    await loadData();
  };

  const handleUnlockUser = async (userId) => {
    const { data } = await api.post(`/admin/security/unlock-user/${userId}`);
    setFeedback(data.message);
    await loadData();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-[#0F274A] flex items-center gap-2">
          <ShieldAlert className="w-6 h-6 text-amber-600" />
          Fraud Login & Security Anomaly Monitoring
        </h1>
        <p className="text-xs text-slate-500 mt-0.5">
          Rule-based & Isolation Forest anomaly monitoring. Unusual logins are flagged as suspicious activity requiring staff review.
        </p>
      </div>

      {feedback && (
        <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-800 font-medium">
          {feedback}
        </div>
      )}

      {/* Security Alerts */}
      <div className="card-surface overflow-hidden">
        <div className="p-4 border-b border-slate-200 flex items-center justify-between">
          <h2 className="text-sm font-bold text-[#0F274A]">Suspicious Login Alerts Requiring Review</h2>
          <span className="text-xs text-slate-500">{alerts.length} alert(s)</span>
        </div>
        <div className="divide-y divide-slate-100">
          {alerts.map((a) => (
            <div key={a.id} className="p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-bold text-sm text-[#0F274A]">{a.alert_type}</span>
                  <StatusBadge label={a.severity} />
                  <StatusBadge label={a.status} />
                  <span className="text-xs font-mono text-slate-500">Account: {a.username}</span>
                  {a.ip_address && <span className="text-xs font-mono text-slate-500">IP: {a.ip_address}</span>}
                </div>
                <p className="text-xs text-slate-600">{a.description}</p>
                {a.anomaly_reasons?.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {a.anomaly_reasons.map((r, i) => (
                      <span key={i} className="px-2 py-0.5 rounded-md bg-amber-50 border border-amber-200 text-[11px] text-amber-800">
                        {r}
                      </span>
                    ))}
                  </div>
                )}
              </div>
              <div className="flex flex-wrap items-center gap-2 shrink-0">
                {a.user_locked && a.user_id && (
                  <button
                    onClick={() => handleUnlockUser(a.user_id)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-red-50 text-red-700 border border-red-200 text-xs font-semibold hover:bg-red-100 cursor-pointer"
                  >
                    <LockOpen className="w-3.5 h-3.5" /> Unlock Account
                  </button>
                )}
                {a.status !== 'Resolved' && (
                  <button
                    onClick={() => handleUpdateAlert(a.id, 'Resolved')}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-emerald-50 text-emerald-700 border border-emerald-200 text-xs font-semibold hover:bg-emerald-100 cursor-pointer"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" /> Resolve
                  </button>
                )}
                {a.status !== 'Dismissed' && (
                  <button
                    onClick={() => handleUpdateAlert(a.id, 'Dismissed')}
                    className="btn-secondary text-xs py-1.5"
                  >
                    Dismiss
                  </button>
                )}
              </div>
            </div>
          ))}
          {alerts.length === 0 && (
            <div className="p-8 text-center text-xs text-slate-400">No security alerts recorded.</div>
          )}
        </div>
      </div>

      {/* Login History Table */}
      <div className="card-surface overflow-hidden">
        <div className="p-4 border-b border-slate-200">
          <h2 className="text-sm font-bold text-[#0F274A]">Recent Authentication & Session Activity</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Username</th>
                <th className="px-4 py-3">Outcome</th>
                <th className="px-4 py-3">IP Address</th>
                <th className="px-4 py-3">Device / Browser</th>
                <th className="px-4 py-3">Location</th>
                <th className="px-4 py-3 text-right">Risk Score</th>
                <th className="px-4 py-3 text-center">Flag</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {logins.map((l) => (
                <tr key={l.id} className={l.is_suspicious ? 'bg-amber-50/40' : ''}>
                  <td className="px-4 py-3 font-semibold">{l.username_attempted}</td>
                  <td className="px-4 py-3">
                    <StatusBadge label={l.success ? 'Success' : 'Failed'} variant={l.success ? 'success' : 'danger'} />
                  </td>
                  <td className="px-4 py-3 font-mono">{l.ip_address}</td>
                  <td className="px-4 py-3">{l.device_type} &bull; {l.browser} ({l.os_name})</td>
                  <td className="px-4 py-3 text-slate-600">{l.location_label}</td>
                  <td className="px-4 py-3 text-right font-semibold">{l.risk_score.toFixed(2)}</td>
                  <td className="px-4 py-3 text-center">
                    {l.is_suspicious ? (
                      <StatusBadge label="Suspicious Activity" variant="warning" />
                    ) : (
                      <StatusBadge label="Normal" variant="neutral" />
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
