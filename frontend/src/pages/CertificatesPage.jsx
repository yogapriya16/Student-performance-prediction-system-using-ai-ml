import { useEffect, useState } from 'react';
import { Award, CheckCircle, Download, FileCheck2, Paperclip, Send } from 'lucide-react';
import api, { downloadAuthorizedFile } from '../api/client';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';

export default function CertificatesPage() {
  const { user } = useAuth();
  const isStaff = user?.role === 'faculty' || user?.role === 'admin';

  const [certTypes, setCertTypes] = useState([]);
  const [applications, setApplications] = useState([]);
  const [certType, setCertType] = useState('Bonafide Certificate');
  const [purpose, setPurpose] = useState('');
  const [details, setDetails] = useState('');
  const [file, setFile] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState('');

  // Staff review modal state
  const [reviewingApp, setReviewingApp] = useState(null);
  const [reviewStatus, setReviewStatus] = useState('Approved');
  const [reviewRemarks, setReviewRemarks] = useState('');

  const loadData = async () => {
    const [typesR, appsR] = await Promise.all([
      api.get('/certificates/types'),
      api.get('/certificates/applications'),
    ]);
    setCertTypes(typesR.data || []);
    if (typesR.data?.length && !certType) {
      setCertType(typesR.data[0].name);
    }
    setApplications(appsR.data || []);
  };

  useEffect(() => {
    loadData().catch(() => {});
  }, []);

  const handleApply = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setFeedback('');
    try {
      const fd = new FormData();
      fd.append('certificate_type', certType);
      fd.append('purpose', purpose);
      fd.append('details', details);
      if (file) {
        fd.append('file', file);
      }
      const { data } = await api.post('/certificates/apply', fd);
      setFeedback(`Submitted ${data.application_no}. Supporting documents require staff verification.`);
      setPurpose('');
      setDetails('');
      setFile(null);
      await loadData();
    } catch (err) {
      setFeedback(err.response?.data?.detail || 'Failed to submit application.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleReviewSubmit = async (e) => {
    e.preventDefault();
    if (!reviewingApp) return;
    await api.put(`/certificates/applications/${reviewingApp.id}/review`, {
      status: reviewStatus,
      remarks: reviewRemarks,
    });
    setReviewingApp(null);
    setReviewRemarks('');
    await loadData();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-[#0F274A]">Certificate Management System</h1>
        <p className="text-xs text-slate-500 mt-0.5">
          Apply for institutional certificates, upload supporting documents for staff verification, and download approved PDFs
        </p>
      </div>

      {feedback && (
        <div className="p-3.5 rounded-xl bg-teal-50 border border-teal-200 text-xs text-teal-800 font-medium">
          {feedback}
        </div>
      )}

      {/* Student Apply Form */}
      {user?.role === 'student' && (
        <form onSubmit={handleApply} className="card-surface p-5 space-y-4">
          <h2 className="text-sm font-bold text-[#0F274A] flex items-center gap-2">
            <Award className="w-4 h-4 text-[#0D9488]" />
            Apply for a New Certificate
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Certificate Type</label>
              <select className="input-field" value={certType} onChange={(e) => setCertType(e.target.value)}>
                {certTypes.map((c) => (
                  <option key={c.code} value={c.name}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Purpose / Reason</label>
              <input
                required
                className="input-field"
                placeholder="e.g., Scholarship Renewal / Internship Verification"
                value={purpose}
                onChange={(e) => setPurpose(e.target.value)}
              />
            </div>
            <div className="md:col-span-2">
              <label className="block text-xs font-semibold text-slate-700 mb-1">Additional Details</label>
              <textarea
                rows={2}
                className="input-field"
                placeholder="Provide organization name, dates, or specific verification instructions..."
                value={details}
                onChange={(e) => setDetails(e.target.value)}
              />
            </div>
            <div className="md:col-span-2 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Supporting Document (Optional PDF/Image — Verified by Staff)
                </label>
                <input
                  type="file"
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                  className="text-xs text-slate-600"
                />
              </div>
              <button type="submit" disabled={submitting} className="btn-primary">
                <Send className="w-4 h-4" />
                {submitting ? 'Submitting...' : 'Submit Application'}
              </button>
            </div>
          </div>
        </form>
      )}

      {/* Applications History Table */}
      <div className="card-surface overflow-hidden">
        <div className="p-4 border-b border-slate-200 flex items-center justify-between">
          <h3 className="text-sm font-bold text-[#0F274A]">
            {isStaff ? 'All Student Certificate Applications' : 'My Certificate Application History'}
          </h3>
          <span className="text-xs text-slate-500">{applications.length} application(s)</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
              <tr>
                <th className="px-4 py-3">Application No</th>
                {isStaff && <th className="px-4 py-3">Student</th>}
                <th className="px-4 py-3">Certificate Type</th>
                <th className="px-4 py-3">Purpose</th>
                <th className="px-4 py-3">Supporting Doc</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Staff Remarks</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {applications.map((app) => (
                <tr key={app.id} className="hover:bg-slate-50/80">
                  <td className="px-4 py-3 font-mono font-semibold text-[#0F274A]">{app.application_no}</td>
                  {isStaff && (
                    <td className="px-4 py-3">
                      <p className="font-semibold">{app.student_name}</p>
                      <p className="text-[11px] text-slate-500">{app.register_no}</p>
                    </td>
                  )}
                  <td className="px-4 py-3 font-medium">{app.certificate_type}</td>
                  <td className="px-4 py-3 max-w-xs truncate">{app.purpose}</td>
                  <td className="px-4 py-3">
                    {app.has_supporting_doc ? (
                      <button
                        onClick={() => downloadAuthorizedFile(`/certificates/applications/${app.id}/document`, app.supporting_doc_name || 'document')}
                        className="inline-flex items-center gap-1 text-[#1D4ED8] hover:underline cursor-pointer"
                      >
                        <Paperclip className="w-3.5 h-3.5" /> {app.supporting_doc_name}
                      </button>
                    ) : (
                      <span className="text-slate-400">None</span>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge label={app.status} />
                  </td>
                  <td className="px-4 py-3 text-slate-600 max-w-xs">
                    {app.remarks || <span className="text-slate-400 italic">Awaiting staff verification</span>}
                  </td>
                  <td className="px-4 py-3 text-right space-x-2 whitespace-nowrap">
                    {app.status === 'Approved' && (
                      <button
                        onClick={() => downloadAuthorizedFile(`/certificates/applications/${app.id}/download`, `${app.application_no}.pdf`)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-700 border border-emerald-200 font-semibold hover:bg-emerald-100 cursor-pointer"
                      >
                        <Download className="w-3.5 h-3.5" /> PDF
                      </button>
                    )}
                    {isStaff && (
                      <button
                        onClick={() => {
                          setReviewingApp(app);
                          setReviewStatus(app.status === 'Pending' ? 'Approved' : app.status);
                          setReviewRemarks(app.remarks || '');
                        }}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-blue-50 text-blue-700 border border-blue-200 font-semibold hover:bg-blue-100 cursor-pointer"
                      >
                        <FileCheck2 className="w-3.5 h-3.5" /> Verify / Review
                      </button>
                    )}
                  </td>
                </tr>
              ))}
              {applications.length === 0 && (
                <tr>
                  <td colSpan={isStaff ? 8 : 7} className="px-4 py-8 text-center text-slate-400">
                    No certificate applications found.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Staff Review Modal */}
      {reviewingApp && (
        <div className="fixed inset-0 bg-slate-900/50 z-50 flex items-center justify-center p-4">
          <form onSubmit={handleReviewSubmit} className="bg-white rounded-2xl max-w-md w-full p-6 space-y-4 shadow-xl">
            <h3 className="text-base font-bold text-[#0F274A] flex items-center gap-2">
              <CheckCircle className="w-5 h-5 text-[#0D9488]" />
              Review Application {reviewingApp.application_no}
            </h3>
            <p className="text-xs text-slate-600">
              Student: <strong>{reviewingApp.student_name}</strong> ({reviewingApp.register_no}) &bull; {reviewingApp.certificate_type}
            </p>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Verification Decision</label>
              <select className="input-field" value={reviewStatus} onChange={(e) => setReviewStatus(e.target.value)}>
                <option value="Under Review">Under Review</option>
                <option value="Approved">Approved (Generates Official PDF)</option>
                <option value="Rejected">Rejected</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Staff Remarks</label>
              <textarea
                rows={3}
                required
                className="input-field"
                value={reviewRemarks}
                onChange={(e) => setReviewRemarks(e.target.value)}
                placeholder="Document verification notes or reason for decision..."
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setReviewingApp(null)} className="btn-secondary">
                Cancel
              </button>
              <button type="submit" className="btn-primary">
                Save Verification
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
