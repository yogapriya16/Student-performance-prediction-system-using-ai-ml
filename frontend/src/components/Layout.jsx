import { useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Award,
  BarChart3,
  BookOpen,
  Bot,
  BrainCircuit,
  FileText,
  GraduationCap,
  LayoutDashboard,
  LogOut,
  Menu,
  ShieldAlert,
  UserCircle,
  Users,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function Layout() {
  const { user, logout, securityNotice, clearSecurityNotice } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const navItems = [
    ...(user?.role === 'admin'
      ? [{ to: '/admin', label: 'Admin Command Center', icon: Users }]
      : []),
    {
      to: '/dashboard',
      label: user?.role === 'student' ? 'Student Dashboard' : 'Student Analytics',
      icon: LayoutDashboard,
    },
    { to: '/academics', label: 'Results, Marks & GPA', icon: BookOpen },
    { to: '/ml-predictor', label: 'AI/ML Prediction & Risk', icon: BrainCircuit },
    { to: '/certificates', label: 'Certificates', icon: Award },
    { to: '/chatbot', label: 'Smart Academic Assistant', icon: Bot },
    ...(user?.role === 'admin'
      ? [{ to: '/security', label: 'Fraud & Login Security', icon: ShieldAlert }]
      : []),
    { to: '/documentation', label: 'Architecture & Diagrams', icon: FileText },
    { to: '/profile', label: 'Profile & Sessions', icon: UserCircle },
  ];

  const roleBadgeColor =
    user?.role === 'admin'
      ? 'bg-teal-500/20 text-teal-200 border-teal-400/30'
      : user?.role === 'faculty'
      ? 'bg-blue-500/20 text-blue-200 border-blue-400/30'
      : 'bg-emerald-500/20 text-emerald-200 border-emerald-400/30';

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Mobile backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-slate-900/50 z-30 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 bg-[#0F274A] text-white flex flex-col transition-transform duration-200 lg:translate-x-0 lg:static ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="px-5 py-5 border-b border-white/10 flex items-center justify-between">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#1D4ED8] to-[#0D9488] flex items-center justify-center shrink-0 shadow">
              <GraduationCap className="w-6 h-6 text-white" />
            </div>
            <div className="min-w-0">
              <p className="font-bold text-sm tracking-tight truncate">Smart Academic AI</p>
              <p className="text-[11px] text-slate-300 truncate">Performance & Analytics</p>
            </div>
          </div>
          <button
            className="lg:hidden text-slate-300 hover:text-white"
            onClick={() => setSidebarOpen(false)}
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-[#1D4ED8] text-white shadow-sm'
                      : 'text-slate-300 hover:bg-white/10 hover:text-white'
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="p-4 border-t border-white/10 bg-[#0B1E3B]">
          <div className="flex items-center gap-3 mb-3">
            <div className="w-9 h-9 rounded-full bg-[#1D4ED8] flex items-center justify-center text-xs font-bold shrink-0">
              {(user?.full_name || 'U').slice(0, 2).toUpperCase()}
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-xs font-semibold text-white truncate">{user?.full_name}</p>
              <span className={`inline-block mt-0.5 px-2 py-0.5 text-[10px] font-semibold uppercase rounded-full border ${roleBadgeColor}`}>
                {user?.role}
              </span>
            </div>
          </div>
          <button
            onClick={handleLogout}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-xs font-semibold bg-white/10 hover:bg-red-500/80 text-white transition-colors cursor-pointer"
          >
            <LogOut className="w-3.5 h-3.5" />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 bg-white border-b border-slate-200 px-4 sm:px-6 flex items-center justify-between sticky top-0 z-20">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-2 rounded-lg text-slate-600 hover:bg-slate-100"
              aria-label="Open menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="flex items-center gap-2 text-sm text-slate-600 truncate">
              <BarChart3 className="w-4 h-4 text-[#0D9488] shrink-0 hidden sm:block" />
              <span className="font-semibold text-[#0F274A] truncate">
                AI-Powered Student Performance Prediction & Academic Analytics
              </span>
            </div>
          </div>
          <div className="flex items-center gap-3 shrink-0">
            <NavLink
              to="/chatbot"
              className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-teal-50 text-teal-700 border border-teal-200 hover:bg-teal-100"
            >
              <Bot className="w-3.5 h-3.5" />
              Smart Assistant
            </NavLink>
            <NavLink
              to="/profile"
              className="text-xs font-semibold text-slate-600 hover:text-[#0F274A] px-2.5 py-1.5 rounded-lg border border-slate-200 bg-slate-50"
            >
              {user?.username}
            </NavLink>
          </div>
        </header>

        {securityNotice && (
          <div className="mx-4 sm:mx-6 mt-4 p-3.5 rounded-xl bg-amber-50 border border-amber-300 text-amber-900 text-xs flex items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-amber-600 shrink-0" />
              <span>{securityNotice}</span>
            </div>
            <button
              onClick={clearSecurityNotice}
              className="text-amber-700 font-semibold hover:underline shrink-0 cursor-pointer"
            >
              Dismiss
            </button>
          </div>
        )}

        <main className="flex-1 p-4 sm:p-6 max-w-[1440px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
