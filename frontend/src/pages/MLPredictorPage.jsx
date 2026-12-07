import { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  BrainCircuit,
  CheckCircle2,
  RefreshCw,
  Sliders,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import api from '../api/client';
import StatusBadge from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';

export default function MLPredictorPage() {
  const { user } = useAuth();
  const isStaff = user?.role === 'faculty' || user?.role === 'admin';

  const [students, setStudents] = useState([]);
  const [selectedStudentId, setSelectedStudentId] = useState('');
  const [studentPred, setStudentPred] = useState(null);
  const [riskData, setRiskData] = useState(null);
  const [metrics, setMetrics] = useState(null);
  const [customPred, setCustomPred] = useState(null);
  const [retraining, setRetraining] = useState(false);

  const [simForm, setSimForm] = useState({
    prev_semester_gpa: 7.8,
    current_internal_marks: 19.5,
    attendance_pct: 84.0,
    prev_semester_marks: 76.0,
    assignment_performance: 82.0,
    num_backlogs: 0,
    subject_wise_avg: 77.0,
    semester_number: 5,
    prev_academic_history_cgpa: 7.7,
  });

  const loadMetrics = async () => {
    const { data } = await api.get('/ml/metrics');
    setMetrics(data);
  };

  const runStudentPrediction = async (sid) => {
    if (!sid) return;
    const [predR, riskR] = await Promise.all([
      api.post(`/ml/predict/${sid}`),
      api.get(`/ml/risk/${sid}`),
    ]);
    setStudentPred(predR.data.prediction);
    setRiskData(riskR.data);
    if (predR.data.prediction?.features) {
      setSimForm(predR.data.prediction.features);
    }
  };

  useEffect(() => {
    loadMetrics().catch(() => {});
    if (isStaff) {
      api.get('/academics/students').then((res) => {
        setStudents(res.data || []);
        if (res.data?.length) {
          const sid = String(res.data[0].id);
          setSelectedStudentId(sid);
          runStudentPrediction(sid);
        }
      }).catch(() => {});
    } else if (user?.student?.id) {
      const sid = String(user.student.id);
      setSelectedStudentId(sid);
      runStudentPrediction(sid).catch(() => {});
    }
  }, [isStaff, user]);

  const handleSimulate = async (e) => {
    e.preventDefault();
    const payload = Object.fromEntries(
      Object.entries(simForm).map(([k, v]) => [k, k === 'num_backlogs' || k === 'semester_number' ? Number(v) : Number(v)])
    );
    const { data } = await api.post('/ml/predict-custom', payload);
    setCustomPred(data);
  };

  const handleRetrain = async () => {
    setRetraining(true);
    try {
      await api.post('/ml/retrain');
      await loadMetrics();
    } finally {
      setRetraining(false);
    }
  };

  const activePred = customPred || studentPred;
  const categoryProbData = activePred
    ? Object.entries(activePred.category_probabilities || {}).map(([name, prob]) => ({ name, prob }))
    : [];

  const acMl = metrics?.academic_ml;

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-[#0F274A]">AI/ML Performance Prediction & Risk Detection</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Trained Random Forest, Decision Tree, and Linear/Logistic Regression pipelines with leakage-free evaluation
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          {isStaff && students.length > 0 && (
            <select
              className="input-field w-64"
              value={selectedStudentId}
              onChange={(e) => {
                setSelectedStudentId(e.target.value);
                setCustomPred(null);
                runStudentPrediction(e.target.value);
              }}
            >
              {students.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.register_no} — {s.full_name}
                </option>
              ))}
            </select>
          )}
          {user?.role === 'admin' && (
            <button onClick={handleRetrain} disabled={retraining} className="btn-secondary">
              <RefreshCw className={`w-4 h-4 ${retraining ? 'animate-spin' : ''}`} />
              {retraining ? 'Retraining...' : 'Retrain ML Models'}
            </button>
          )}
        </div>
      </div>

      {/* Live Student Prediction + Simulator */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 card-surface p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-bold text-[#0F274A] flex items-center gap-2">
              <Sliders className="w-4 h-4 text-[#1D4ED8]" />
              Prediction Inputs & What-If Simulator
            </h2>
            {customPred && (
              <button
                onClick={() => setCustomPred(null)}
                className="text-xs text-[#1D4ED8] font-semibold hover:underline cursor-pointer"
              >
                Reset to DB Values
              </button>
            )}
          </div>
          <form onSubmit={handleSimulate} className="grid grid-cols-2 gap-3">
            {[
              { key: 'prev_semester_gpa', label: 'Prev Sem GPA (0-10)', step: '0.1', min: 0, max: 10 },
              { key: 'prev_academic_history_cgpa', label: 'Prior CGPA (0-10)', step: '0.1', min: 0, max: 10 },
              { key: 'current_internal_marks', label: 'Internal Marks (/25)', step: '0.5', min: 0, max: 25 },
              { key: 'attendance_pct', label: 'Attendance %', step: '0.5', min: 0, max: 100 },
              { key: 'prev_semester_marks', label: 'Prev Sem Marks %', step: '0.5', min: 0, max: 100 },
              { key: 'assignment_performance', label: 'Assignment Perf %', step: '0.5', min: 0, max: 100 },
              { key: 'subject_wise_avg', label: 'Subject Avg %', step: '0.5', min: 0, max: 100 },
              { key: 'num_backlogs', label: 'Number of Backlogs', step: '1', min: 0, max: 12 },
              { key: 'semester_number', label: 'Semester (1-8)', step: '1', min: 1, max: 8 },
            ].map((f) => (
              <div key={f.key}>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">{f.label}</label>
                <input
                  type="number"
                  step={f.step}
                  min={f.min}
                  max={f.max}
                  className="input-field"
                  value={simForm[f.key]}
                  onChange={(e) => setSimForm({ ...simForm, [f.key]: e.target.value })}
                />
              </div>
            ))}
            <div className="col-span-2 pt-2">
              <button type="submit" className="btn-primary w-full">
                <BrainCircuit className="w-4 h-4" /> Predict Performance Using Trained ML
              </button>
            </div>
          </form>
        </div>

        {/* Output Panel */}
        <div className="lg:col-span-7 space-y-6">
          {activePred && (
            <div className="card-surface p-5">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
                <div>
                  <h2 className="text-sm font-bold text-[#0F274A]">
                    {customPred ? 'Simulated Scenario Prediction' : 'Student Database ML Prediction'}
                  </h2>
                  <p className="text-[11px] text-slate-500">Models: {activePred.model_used}</p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge label={activePred.performance_category} />
                  <StatusBadge label={activePred.academic_risk_level} />
                </div>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-5">
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <p className="text-[11px] text-slate-500 font-semibold">Predicted GPA</p>
                  <p className="text-xl font-bold text-[#0F274A]">{activePred.predicted_gpa.toFixed(2)}</p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <p className="text-[11px] text-slate-500 font-semibold">Expected Range</p>
                  <p className="text-xl font-bold text-[#1D4ED8]">
                    {activePred.expected_gpa_range[0]}–{activePred.expected_gpa_range[1]}
                  </p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <p className="text-[11px] text-slate-500 font-semibold">Expected %</p>
                  <p className="text-xl font-bold text-[#0D9488]">{activePred.predicted_percentage}%</p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200">
                  <p className="text-[11px] text-slate-500 font-semibold">Confidence</p>
                  <p className="text-xl font-bold text-slate-800">{activePred.confidence_score}%</p>
                </div>
              </div>

              <div className="h-44 mb-4">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={categoryProbData} layout="vertical" margin={{ left: 30 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 11 }} />
                    <YAxis type="category" dataKey="name" width={130} tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(v) => `${v}%`} />
                    <Bar dataKey="prob" name="Probability %" fill="#1D4ED8" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>

              <div className="space-y-1.5 mb-3">
                <p className="text-xs font-bold text-[#0F274A]">Personalized Improvement Recommendations:</p>
                {activePred.improvement_recommendations.map((rec, i) => (
                  <p key={i} className="text-xs text-slate-600 flex items-start gap-2">
                    <CheckCircle2 className="w-3.5 h-3.5 text-[#0D9488] shrink-0 mt-0.5" />
                    <span>{rec}</span>
                  </p>
                ))}
              </div>
              <p className="text-[11px] text-amber-700 bg-amber-50 border border-amber-200 rounded-lg p-2.5">
                {activePred.dataset_notice}
              </p>
            </div>
          )}

          {riskData && (
            <div className="card-surface p-5">
              <div className="flex items-center justify-between mb-3">
                <h3 className="text-sm font-bold text-[#0F274A] flex items-center gap-2">
                  <Activity className="w-4 h-4 text-amber-600" />
                  Academic Risk Detection Analysis
                </h3>
                <StatusBadge label={riskData.risk_level} />
              </div>
              <p className="text-xs text-slate-700 bg-slate-50 border border-slate-200 p-3 rounded-xl mb-3">
                {riskData.summary_message}
              </p>
              <div className="space-y-1.5">
                {riskData.factors.map((f, idx) => (
                  <div key={idx} className="text-xs text-slate-600 flex items-start gap-2">
                    <AlertTriangle className="w-3.5 h-3.5 text-amber-500 shrink-0 mt-0.5" />
                    <span>{f}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Model Evaluation & Comparison */}
      {acMl && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="card-surface p-5">
              <h3 className="text-sm font-bold text-[#0F274A] mb-1">Regression Model Comparison (GPA Prediction)</h3>
              <p className="text-xs text-slate-500 mb-3">
                Best Selected: <strong>{acMl.regression.best_model}</strong> (Train: {acMl.train_rows} / Test: {acMl.test_rows} rows)
              </p>
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                  <tr>
                    <th className="px-3 py-2">Algorithm</th>
                    <th className="px-3 py-2 text-right">MAE</th>
                    <th className="px-3 py-2 text-right">RMSE</th>
                    <th className="px-3 py-2 text-right">R² Score</th>
                    <th className="px-3 py-2 text-right">CV RMSE</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {acMl.regression.models.map((m) => (
                    <tr key={m.model} className={m.model === acMl.regression.best_model ? 'bg-blue-50/50 font-semibold' : ''}>
                      <td className="px-3 py-2.5">{m.model}</td>
                      <td className="px-3 py-2.5 text-right">{m.mae}</td>
                      <td className="px-3 py-2.5 text-right">{m.rmse}</td>
                      <td className="px-3 py-2.5 text-right text-[#0D9488]">{m.r2_score}</td>
                      <td className="px-3 py-2.5 text-right">{m.cv_rmse}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="card-surface p-5">
              <h3 className="text-sm font-bold text-[#0F274A] mb-1">Classification Model Comparison (5 Categories)</h3>
              <p className="text-xs text-slate-500 mb-3">
                Best Selected: <strong>{acMl.classification.best_model}</strong>
              </p>
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-slate-600 font-semibold border-b border-slate-200">
                  <tr>
                    <th className="px-3 py-2">Algorithm</th>
                    <th className="px-3 py-2 text-right">Accuracy</th>
                    <th className="px-3 py-2 text-right">Precision</th>
                    <th className="px-3 py-2 text-right">Recall</th>
                    <th className="px-3 py-2 text-right">F1 Score</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {acMl.classification.models.map((m) => (
                    <tr key={m.model} className={m.model === acMl.classification.best_model ? 'bg-teal-50/50 font-semibold' : ''}>
                      <td className="px-3 py-2.5">{m.model}</td>
                      <td className="px-3 py-2.5 text-right">{(m.accuracy * 100).toFixed(1)}%</td>
                      <td className="px-3 py-2.5 text-right">{(m.precision * 100).toFixed(1)}%</td>
                      <td className="px-3 py-2.5 text-right">{(m.recall * 100).toFixed(1)}%</td>
                      <td className="px-3 py-2.5 text-right text-[#1D4ED8]">{(m.f1_score * 100).toFixed(1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Feature Importance & Confusion Matrix */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="card-surface p-5">
              <h3 className="text-sm font-bold text-[#0F274A] mb-3">Feature Importance (Random Forest)</h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={acMl.regression.feature_importance} layout="vertical" margin={{ left: 40 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis type="number" tick={{ fontSize: 11 }} />
                    <YAxis type="category" dataKey="feature" width={155} tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="importance" name="Relative Importance" fill="#0D9488" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card-surface p-5 overflow-x-auto">
              <h3 className="text-sm font-bold text-[#0F274A] mb-1">Confusion Matrix ({acMl.classification.best_model})</h3>
              <p className="text-xs text-slate-500 mb-3">Rows = True Category, Columns = Predicted Category</p>
              <table className="w-full text-center text-[11px] border border-slate-200">
                <thead className="bg-slate-50">
                  <tr>
                    <th className="p-2 border border-slate-200 text-left">True \ Pred</th>
                    {acMl.classification.labels.map((lbl) => (
                      <th key={lbl} className="p-2 border border-slate-200">{lbl.split(' ')[0]}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {acMl.classification.best_confusion_matrix.map((row, rIdx) => (
                    <tr key={rIdx}>
                      <td className="p-2 border border-slate-200 text-left font-semibold bg-slate-50">
                        {acMl.classification.labels[rIdx]?.split(' ')[0]}
                      </td>
                      {row.map((val, cIdx) => (
                        <td
                          key={cIdx}
                          className={`p-2 border border-slate-200 font-bold ${
                            rIdx === cIdx ? 'bg-teal-100 text-teal-900' : val > 0 ? 'bg-amber-50 text-amber-800' : 'text-slate-400'
                          }`}
                        >
                          {val}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
