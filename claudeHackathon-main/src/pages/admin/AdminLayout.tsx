import { type ReactNode } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { LayoutDashboard, Users, AlertCircle, LogOut, Shield } from 'lucide-react';

const navItems = [
  { path: '/admin/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/admin/cases', label: 'All cases', icon: Users },
  { path: '/admin/matches', label: 'Pending matches', icon: AlertCircle },
];

export default function AdminLayout({ children }: { children: ReactNode }) {
  const navigate = useNavigate();
  const location = useLocation();

  return (
    <div className="min-h-screen flex flex-col md:flex-row" style={{ background: '#f0f4f8' }}>

      {/* ── Desktop sidebar (hidden on mobile) ── */}
      <aside className="hidden md:flex w-64 flex-shrink-0 flex-col sticky top-0 h-screen" style={{ background: '#0C447C' }}>
        <div className="px-6 py-6 border-b border-white/10">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-xl bg-white/20 flex items-center justify-center">
              <Shield size={16} className="text-white" />
            </div>
            <div>
              <h1 className="text-white font-semibold text-sm">SafeFind</h1>
              <p className="text-blue-200 text-xs">Admin portal</p>
            </div>
          </div>
        </div>
        <nav className="flex-1 px-3 py-4 space-y-1">
          {navItems.map(item => {
            const active = location.pathname === item.path;
            return (
              <button
                key={item.path}
                onClick={() => navigate(item.path)}
                className="w-full flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-medium transition-all text-left"
                style={active
                  ? { background: 'rgba(255,255,255,0.15)', color: 'white' }
                  : { color: 'rgba(255,255,255,0.6)' }}>
                <item.icon size={17} />
                {item.label}
              </button>
            );
          })}
        </nav>
        <div className="px-3 py-4 border-t border-white/10">
          <button
            onClick={() => navigate('/admin/login')}
            className="w-full flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-medium text-red-300 hover:bg-red-900/20 transition-colors">
            <LogOut size={17} />
            Sign out
          </button>
        </div>
      </aside>

      {/* ── Mobile top header (hidden on desktop) ── */}
      <div className="md:hidden flex items-center justify-between px-4 py-3 sticky top-0 z-40 flex-shrink-0" style={{ background: '#0C447C' }}>
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded-lg bg-white/20 flex items-center justify-center">
            <Shield size={14} className="text-white" />
          </div>
          <div>
            <p className="text-white font-semibold text-sm leading-none">SafeFind</p>
            <p className="text-blue-200 text-xs mt-0.5">Admin portal</p>
          </div>
        </div>
        <button
          onClick={() => navigate('/admin/login')}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-red-300 hover:bg-red-900/20 transition-colors">
          <LogOut size={13} />
          Sign out
        </button>
      </div>

      {/* ── Main content ── */}
      <main className="flex-1 overflow-auto p-4 md:p-6 pb-24 md:pb-6">
        {children}
      </main>

      {/* ── Mobile bottom nav (hidden on desktop) ── */}
      <nav className="md:hidden fixed bottom-0 left-0 right-0 bg-white border-t border-gray-200 flex z-50"
        style={{ paddingBottom: 'env(safe-area-inset-bottom)' }}>
        {navItems.map(item => {
          const active = location.pathname === item.path;
          return (
            <button
              key={item.path}
              onClick={() => navigate(item.path)}
              className="flex-1 flex flex-col items-center gap-1 pt-3 pb-2 text-xs font-medium transition-colors"
              style={{ color: active ? '#0C447C' : '#9ca3af' }}>
              <item.icon size={22} strokeWidth={active ? 2.5 : 1.8} />
              <span>{item.label.split(' ')[0]}</span>
            </button>
          );
        })}
      </nav>
    </div>
  );
}
