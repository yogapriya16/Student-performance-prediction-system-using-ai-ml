import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import Layout from './components/Layout';
import { AuthProvider, useAuth } from './context/AuthContext';
import AcademicsManagementPage from './pages/AcademicsManagementPage';
import AdminDashboardPage from './pages/AdminDashboardPage';
import CertificatesPage from './pages/CertificatesPage';
import ChatbotPage from './pages/ChatbotPage';
import DocumentationPage from './pages/DocumentationPage';
import LoginPage from './pages/LoginPage';
import MLPredictorPage from './pages/MLPredictorPage';
import ProfilePage from './pages/ProfilePage';
import SecurityMonitoringPage from './pages/SecurityMonitoringPage';
import StudentDashboardPage from './pages/StudentDashboardPage';

function ProtectedRoute({ children, roles }) {
  const { user, loading } = useAuth();
  if (loading) {
    return <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">Loading session...</div>;
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (roles && !roles.includes(user.role)) {
    return <Navigate to="/dashboard" replace />;
  }
  return children;
}

function DefaultRedirect() {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (!user) return <Navigate to="/login" replace />;
  return <Navigate to={user.role === 'admin' ? '/admin' : '/dashboard'} replace />;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <Layout />
              </ProtectedRoute>
            }
          >
            <Route index element={<DefaultRedirect />} />
            <Route path="dashboard" element={<StudentDashboardPage />} />
            <Route path="academics" element={<AcademicsManagementPage />} />
            <Route path="ml-predictor" element={<MLPredictorPage />} />
            <Route path="certificates" element={<CertificatesPage />} />
            <Route path="chatbot" element={<ChatbotPage />} />
            <Route path="documentation" element={<DocumentationPage />} />
            <Route path="profile" element={<ProfilePage />} />
            <Route
              path="admin"
              element={
                <ProtectedRoute roles={['admin']}>
                  <AdminDashboardPage />
                </ProtectedRoute>
              }
            />
            <Route
              path="security"
              element={
                <ProtectedRoute roles={['admin']}>
                  <SecurityMonitoringPage />
                </ProtectedRoute>
              }
            />
          </Route>
          <Route path="*" element={<DefaultRedirect />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
