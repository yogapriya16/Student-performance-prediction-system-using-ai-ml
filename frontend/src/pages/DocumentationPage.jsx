import { useState } from 'react';
import { BookOpen, Cpu, Database, GitBranch, Shield } from 'lucide-react';
import MermaidDiagram from '../components/MermaidDiagram';

const DIAGRAMS = [
  {
    id: 'sys-arch',
    category: 'architecture',
    title: '1. System Architecture Diagram',
    description: 'Full-stack React + FastAPI + SQLAlchemy + Scikit-Learn ML + Fraud Security architecture',
    chart: `
flowchart LR
  subgraph Client["Frontend Layer (React + Vite + Tailwind)"]
    UI["Role Dashboards (Student / Faculty / Admin)"]
    CHARTS["Recharts Visual Analytics"]
    CHATUI["Smart Academic Assistant UI"]
    MERMAID["Mermaid Documentation Viewer"]
  end

  subgraph API["Backend Layer (FastAPI REST API)"]
    AUTH["JWT Auth & RBAC Middleware"]
    ACAD["Academic & GPA Engine"]
    MLAPI["ML Prediction & Risk Service"]
    CERTAPI["Certificate & PDF Engine"]
    BOTAPI["AI Chatbot Router"]
    SECAPI["Fraud Login Anomaly Detector"]
  end

  subgraph DataML["Persistence & ML Layer"]
    DB[("SQLite + SQLAlchemy ORM (17 Tables)")]
    MODELS["Trained Joblib Pipelines (RF / DT / Linear / Logistic)"]
    ISO["Isolation Forest Login Scorer"]
    FILES["Uploaded & Generated PDFs"]
  end

  UI --> AUTH
  CHARTS --> ACAD
  CHATUI --> BOTAPI
  AUTH --> SECAPI
  AUTH --> DB
  ACAD --> DB
  MLAPI --> MODELS
  MLAPI --> DB
  CERTAPI --> DB
  CERTAPI --> FILES
  BOTAPI --> DB
  SECAPI --> ISO
  SECAPI --> DB
    `,
  },
  {
    id: 'overall-wf',
    category: 'architecture',
    title: '2. Overall Project Workflow Diagram',
    description: 'End-to-end operational flow across authentication, academics, ML, certificates, chatbot, and security',
    chart: `
flowchart TD
  START(["User Opens Web Portal"]) --> LOGIN["Authenticate via JWT + Anomaly Check"]
  LOGIN --> ROLE{"Check User Role"}
  ROLE -->|"Student"| SDASH["Student Dashboard (KPIs, GPA, Attendance)"]
  ROLE -->|"Faculty"| FDASH["Faculty Portal (Enter Marks, Attendance, Verify Certs)"]
  ROLE -->|"Administrator"| ADASH["Admin Command Center (Users, Rules, Security, Exports)"]
  SDASH --> ML["Run ML Performance Prediction & Risk Detection"]
  SDASH --> CERT["Apply / Track / Download Certificates"]
  SDASH --> CHAT["Query Smart Academic Assistant"]
  FDASH --> CALC["Auto-Compute Internals, Grades & Credit GPA/CGPA"]
  CALC --> ML
  ADASH --> SEC["Review Suspicious Login Alerts & Retrain ML"]
    `,
  },
  {
    id: 'student-login',
    category: 'workflows',
    title: '3. Student Login Workflow',
    description: 'Student sign-in, lockout check, anomaly scoring, JWT issuance, and scoped dashboard loading',
    chart: `
flowchart TD
  A["Student Submits Username & Password"] --> B["Lookup User in Users Table"]
  B --> C{"Account Locked?"}
  C -->|"Yes"| D["Return 423 Locked + Log Attempt"]
  C -->|"No"| E{"Verify Bcrypt Password Hash"}
  E -->|"Invalid"| F["Increment Failed Attempts & Check Lock Threshold"]
  F --> G["Run Login Anomaly Check & Record LoginHistory"]
  E -->|"Valid"| H["Reset Failure Counter & Issue JWT Token"]
  H --> I["Evaluate Device / IP / Time / Isolation Forest"]
  I --> J{"Suspicious Score >= 0.55?"}
  J -->|"Yes"| K["Create SecurityAlert + Show Review Notice"]
  J -->|"No"| L["Load Scoped Student Dashboard"]
  K --> L
    `,
  },
  {
    id: 'admin-wf',
    category: 'workflows',
    title: '4. Admin Workflow',
    description: 'System-wide governance, CRUD management, configurable academic rules, ML retraining, and security review',
    chart: `
flowchart LR
  ADM["Administrator Login"] --> OV["View Institutional KPIs & Charts"]
  OV --> CRUD["Manage Students, Faculty & Departments"]
  OV --> RULES["Configure Grade Boundaries & Attendance Policy"]
  OV --> MLADMIN["Inspect Metrics & Retrain ML Models"]
  OV --> SEC["Review Security Alerts & Unlock Accounts"]
  OV --> EXP["Export Institutional PDF & CSV Reports"]
  RULES --> RECALC["Auto-Recalculate Student Grades & CGPA"]
    `,
  },
  {
    id: 'faculty-wf',
    category: 'workflows',
    title: '5. Faculty Workflow',
    description: 'Academic data entry, CSV bulk uploads, risk monitoring, and certificate verification',
    chart: `
flowchart LR
  FAC["Faculty Login"] --> SEL["Select Authorized Student"]
  SEL --> INT["Enter Internal Marks (Tests, Assign, Att, Prac)"]
  SEL --> RES["Add/Edit Semester Results or Upload CSV"]
  SEL --> ATT["Record Subject Attendance"]
  INT --> AUTO["Auto-Compute Internal Total (/25)"]
  RES --> GPA["Auto-Compute Grade, Pass/Fail & CGPA"]
  FAC --> CERTREV["Review Student Certificate & Uploaded Docs"]
  CERTREV --> APPROVE["Approve (Generate PDF) or Reject with Remarks"]
    `,
  },
  {
    id: 'ml-wf',
    category: 'ml',
    title: '6. Machine Learning Workflow',
    description: 'Leakage-free training, scaling, 5-fold cross-validation, model comparison, and serialization',
    chart: `
flowchart TD
  DATA["Load Documented Synthetic Academic Dataset (1200 Rows)"] --> SPLIT["Stratified Train/Test Split (80% / 20%)"]
  SPLIT --> PIPE["Build Leakage-Free Sklearn Pipeline (StandardScaler + Estimator)"]
  PIPE --> REG["Train Regressors: Linear, Decision Tree, Random Forest"]
  PIPE --> CLS["Train Classifiers: Logistic, Decision Tree, Random Forest"]
  REG --> REGEVAL["Evaluate 5-Fold CV & Test MAE, RMSE, R2"]
  CLS --> CLSEVAL["Evaluate 5-Fold CV & Test Accuracy, Precision, Recall, F1, CM"]
  REGEVAL --> BEST["Select Best Regressor & Best Classifier"]
  CLSEVAL --> BEST
  BEST --> SAVE["Save Joblib Models & academic_ml_metrics.json"]
    `,
  },
  {
    id: 'pred-flow',
    category: 'ml',
    title: '7. Student Performance Prediction Flowchart',
    description: 'Real-time feature extraction from SQLAlchemy records into trained regression & classification inference',
    chart: `
flowchart TD
  REQ["Prediction Request (DB Student or What-If Simulator)"] --> FEAT["Extract 9 Academic Features (Prev GPA, Internals, Attendance, Backlogs, etc.)"]
  FEAT --> LOAD["Load Saved Best Regressor & Best Classifier"]
  LOAD --> REGPRED["Predict Next GPA & Expected Range (+/- RMSE)"]
  LOAD --> CLSPRED["Predict 5 Performance Categories & Probabilities"]
  REGPRED --> RISK["Compute Academic Risk Level (Low / Medium / High)"]
  CLSPRED --> RISK
  RISK --> TIPS["Generate Personalized Improvement Recommendations"]
  TIPS --> STORE["Save Snapshot in MLPredictions Table & Display UI"]
    `,
  },
  {
    id: 'er-diagram',
    category: 'data',
    title: '8. Database ER Diagram',
    description: 'Normalized 17-table relational schema implemented with SQLAlchemy ORM and foreign key constraints',
    chart: `
erDiagram
  USERS ||--o| STUDENTS : has_profile
  USERS ||--o| FACULTY : has_profile
  DEPARTMENTS ||--o{ STUDENTS : enrolls
  DEPARTMENTS ||--o{ FACULTY : employs
  DEPARTMENTS ||--o{ SUBJECTS : offers
  STUDENTS ||--o{ INTERNAL_MARKS : scores
  SUBJECTS ||--o{ INTERNAL_MARKS : evaluated_in
  STUDENTS ||--o{ SEMESTER_RESULTS : achieves
  SUBJECTS ||--o{ SEMESTER_RESULTS : graded_in
  STUDENTS ||--o{ ATTENDANCE : logs
  SUBJECTS ||--o{ ATTENDANCE : tracked_for
  STUDENTS ||--o{ GPA_RECORDS : earns
  STUDENTS ||--o{ CERTIFICATE_APPLICATIONS : submits
  CERTIFICATES ||--o{ CERTIFICATE_APPLICATIONS : defines
  STUDENTS ||--o{ ML_PREDICTIONS : receives
  USERS ||--o{ CHAT_HISTORY : converses
  USERS ||--o{ LOGIN_HISTORY : authenticates
  LOGIN_HISTORY ||--o{ SECURITY_ALERTS : triggers
    `,
  },
  {
    id: 'dfd-0',
    category: 'data',
    title: '9. Data Flow Diagram Level 0',
    description: 'Context-level data flow between Students, Faculty, Administrators, and the Academic AI System',
    chart: `
flowchart LR
  STU["Student"] -->|"Login, Cert Application, Chat Queries"| SYS(("Smart Academic AI System"))
  SYS -->|"Dashboards, GPA/CGPA, ML Forecast, PDFs"| STU
  FAC["Faculty"] -->|"Marks, Results, Attendance, Cert Verification"| SYS
  SYS -->|"Class Analytics, Risk Alerts, Reports"| FAC
  ADM["Administrator"] -->|"User/Dept CRUD, Academic Rules, Security Review"| SYS
  SYS -->|"Institutional KPIs, ML Metrics, Security Alerts"| ADM
    `,
  },
  {
    id: 'dfd-1',
    category: 'data',
    title: '10. Data Flow Diagram Level 1',
    description: 'Detailed internal data stores and processing subsystems across all functional modules',
    chart: `
flowchart TD
  U["Authenticated User"] --> P1["1.0 Auth & Anomaly Engine"]
  P1 --> D1[("Users & LoginHistory")]
  P1 --> D2[("SecurityAlerts")]
  U --> P2["2.0 Academic & GPA Processor"]
  P2 --> D3[("Internals, Results, Attendance, GPARecords")]
  D3 --> P3["3.0 ML Predictor & Risk Analyzer"]
  P3 --> D4[("MLPredictions & Trained Models")]
  U --> P4["4.0 Certificate Manager"]
  P4 --> D5[("CertificateApplications & PDFs")]
  U --> P5["5.0 Smart Academic Assistant"]
  D3 --> P5
  D4 --> P5
  D5 --> P5
  P5 --> D6[("ChatHistory")]
    `,
  },
  {
    id: 'cert-wf',
    category: 'workflows',
    title: '11. Certificate Application Workflow',
    description: 'Student submission, supporting document storage, staff verification, and official PDF generation',
    chart: `
sequenceDiagram
  actor Student
  participant API as Certificate API
  participant DB as SQLite DB
  actor Staff as Faculty / Admin
  Student->>API: Submit Application + Supporting File
  API->>DB: Store Application (Status: Pending)
  Staff->>API: Inspect Application & Download Supporting Doc
  Staff->>API: Submit Review (Under Review / Approved / Rejected + Remarks)
  alt Approved
    API->>API: Generate Verified Certificate PDF
    API->>DB: Update Status = Approved & Save PDF Path
    Student->>API: Download Official Certificate PDF
  else Rejected
    API->>DB: Update Status = Rejected & Save Remarks
  end
    `,
  },
  {
    id: 'chatbot-wf',
    category: 'workflows',
    title: '12. AI Chatbot Workflow',
    description: 'RBAC-enforced student resolution, live SQLAlchemy retrieval, optional LLM or rule-based engine',
    chart: `
flowchart TD
  MSG["User Sends Message"] --> SAVEU["Persist User Turn in ChatHistory"]
  SAVEU --> RBAC{"Resolve Target Student via Role"}
  RBAC -->|"Student asks other RegNo"| DENY["Block Access & Explain Privacy Policy"]
  RBAC -->|"Authorized Student / Staff"| FETCH["Query DB: GPA, Marks, Attendance, Certs, Risk, ML"]
  FETCH --> LLM{"Valid LLM API Key Set?"}
  LLM -->|"Yes"| CALL["Call LLM with Grounded DB JSON"]
  LLM -->|"No"| RULE["Run Intent-Matched Academic Rule Engine"]
  CALL --> SAVEB["Persist Assistant Reply in ChatHistory"]
  RULE --> SAVEB
  DENY --> SAVEB
  SAVEB --> OUT["Display Response in Chat UI"]
    `,
  },
  {
    id: 'fraud-wf',
    category: 'workflows',
    title: '13. Fraud Login Detection Workflow',
    description: 'Multi-factor rule evaluation + Isolation Forest scoring with suspicious-activity review labeling',
    chart: `
flowchart TD
  ATT["Login Attempt Received"] --> META["Extract IP, User-Agent, Device, Browser, OS, UTC Hour"]
  META --> RULES["Evaluate Rules: Failed Count, Unusual Hour, New IP/Device, Simultaneous Session"]
  RULES --> ISO{"LoginHistory >= 20 Rows?"}
  ISO -->|"Yes"| SCORE["Score via Isolation Forest"]
  ISO -->|"No"| AGG["Use Rule-Based Risk Score"]
  SCORE --> AGG
  AGG --> FLAG{"Risk Score >= 0.55 or >= 2 Rules?"}
  FLAG -->|"Yes"| ALERT["Flag is_suspicious=True & Create SecurityAlert (Requires Review)"]
  FLAG -->|"No"| CLEAN["Record Normal LoginHistory"]
  ALERT --> ADMIN["Admin Security Dashboard: Review / Resolve / Unlock"]
    `,
  },
];

export default function DocumentationPage() {
  const [filter, setFilter] = useState('all');

  const visibleDiagrams =
    filter === 'all' ? DIAGRAMS : DIAGRAMS.filter((d) => d.category === filter);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-[#0F274A]">System Documentation & Architecture Diagrams</h1>
        <p className="text-xs text-slate-500 mt-0.5">
          Complete technical architecture, database schema overview, API capabilities, and all 13 interactive Mermaid diagrams
        </p>
      </div>

      {/* System Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="card-surface p-4">
          <div className="flex items-center gap-2 text-[#0F274A] font-bold text-xs mb-1.5">
            <BookOpen className="w-4 h-4 text-[#1D4ED8]" /> Tech Stack
          </div>
          <p className="text-xs text-slate-600">
            React 19, Tailwind CSS v4, Recharts, Mermaid, FastAPI REST API, SQLAlchemy ORM, SQLite, ReportLab/FPDF2.
          </p>
        </div>
        <div className="card-surface p-4">
          <div className="flex items-center gap-2 text-[#0F274A] font-bold text-xs mb-1.5">
            <Cpu className="w-4 h-4 text-[#0D9488]" /> ML Pipeline
          </div>
          <p className="text-xs text-slate-600">
            Scikit-Learn Random Forest, Decision Tree, Linear & Logistic Regression with 5-fold CV and zero data leakage.
          </p>
        </div>
        <div className="card-surface p-4">
          <div className="flex items-center gap-2 text-[#0F274A] font-bold text-xs mb-1.5">
            <Database className="w-4 h-4 text-[#1D4ED8]" /> Normalized Schema
          </div>
          <p className="text-xs text-slate-600">
            17 normalized tables with Primary Keys, Foreign Keys, unique constraints, and configurable institutional rules.
          </p>
        </div>
        <div className="card-surface p-4">
          <div className="flex items-center gap-2 text-[#0F274A] font-bold text-xs mb-1.5">
            <Shield className="w-4 h-4 text-amber-600" /> Security & Anomaly
          </div>
          <p className="text-xs text-slate-600">
            Bcrypt password hashing, JWT RBAC, account lockout, and rule-based + Isolation Forest login monitoring.
          </p>
        </div>
      </div>

      {/* Diagram Filter */}
      <div className="flex flex-wrap gap-2 bg-white p-1.5 rounded-xl border border-slate-200">
        {[
          { id: 'all', label: 'All 13 Diagrams' },
          { id: 'architecture', label: 'System Architecture (2)' },
          { id: 'workflows', label: 'Role & Feature Workflows (6)' },
          { id: 'ml', label: 'ML & Prediction (2)' },
          { id: 'data', label: 'ER & Data Flow Diagrams (3)' },
        ].map((f) => (
          <button
            key={f.id}
            onClick={() => setFilter(f.id)}
            className={`flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold cursor-pointer ${
              filter === f.id ? 'bg-[#0F274A] text-white' : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            <GitBranch className="w-3.5 h-3.5" />
            {f.label}
          </button>
        ))}
      </div>

      {/* Diagrams Grid */}
      <div className="space-y-6">
        {visibleDiagrams.map((d) => (
          <MermaidDiagram key={d.id} title={d.title} description={d.description} chart={d.chart} />
        ))}
      </div>
    </div>
  );
}
