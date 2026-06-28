import { type ReactNode } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { Home, Search, AlertCircle, ShieldCheck } from 'lucide-react';

const mobileNavItems = [
  { path: '/', label: 'Home', icon: Home },
  { path: '/search', label: 'Search', icon: Search },
  { path: '/report', label: 'Report', icon: AlertCircle },
];

export default function UserLayout({ children }: { children: ReactNode }) {
  const navigate = useNavigate();
  const location = useLocation();

  const isHome = location.pathname === '/';

  return (
    <div className="min-h-screen flex flex-col bg-white md:bg-gray-100">

      {/* ── Desktop top nav (hidden on mobile) ── */}
      <header className="hidden md:flex items-center justify-between px-8 py-4 bg-white border-b border-gray-100 shadow-sm sticky top-0 z-40">
        <button onClick={() => navigate('/')} className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-xl flex items-center justify-center shadow-sm" style={{ background: '#1D9E75' }}>
            <ShieldCheck size={20} className="text-white" />
          </div>
          <span className="font-semibold text-gray-900">SafeFind</span>
        </button>
        <nav className="flex items-center gap-2">
          {[
            { path: '/', label: 'Home' },
            { path: '/search', label: 'Search cases' },
          ].map(item => (
            <button
              key={item.path}
              onClick={() => navigate(item.path)}
              className="px-4 py-2 rounded-xl text-sm font-medium transition-colors"
              style={{ color: location.pathname === item.path ? '#1D9E75' : '#6b7280' }}>
              {item.label}
            </button>
          ))}
          <button
            onClick={() => navigate('/report')}
            className="px-4 py-2 rounded-xl text-white text-sm font-medium ml-2 shadow-sm hover:opacity-90 transition-opacity"
            style={{ background: '#1D9E75' }}>
            Report missing
          </button>
          <button
            onClick={() => navigate('/admin/login')}
            className="px-4 py-2 rounded-xl text-sm font-medium border border-gray-200 text-gray-600 hover:bg-gray-50 transition-colors ml-1">
            Admin portal
          </button>
        </nav>
      </header>

      {/* ── Content ── */}
      <main className={`
        flex-1 flex flex-col w-full
        pb-20 md:pb-0
        md:max-w-2xl md:mx-auto md:px-4 md:py-8
        ${isHome ? '' : 'md:bg-white md:rounded-2xl md:shadow-sm md:border md:border-gray-100 md:my-8'}
      `}>
        {children}
      </main>

      {/* ── Mobile bottom nav (hidden on desktop) ── */}
      <nav className="md:hidden fixed bottom-0 left-0 right-0 bg-white border-t border-gray-100 z-50 flex safe-area-pb"
        style={{ paddingBottom: 'env(safe-area-inset-bottom)' }}>
        {mobileNavItems.map(item => {
          const active = location.pathname === item.path;
          return (
            <button
              key={item.path}
              onClick={() => navigate(item.path)}
              className="flex-1 flex flex-col items-center gap-1 pt-3 pb-2 text-xs font-medium transition-colors"
              style={{ color: active ? '#1D9E75' : '#9ca3af' }}>
              <item.icon size={22} strokeWidth={active ? 2.5 : 1.8} />
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>
    </div>
  );
}
