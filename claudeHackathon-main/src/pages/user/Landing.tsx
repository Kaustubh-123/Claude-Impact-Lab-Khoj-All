import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search, AlertCircle, MapPin, ShieldCheck } from 'lucide-react';
import StatusBadge from '../../components/StatusBadge';
import { mockCases } from '../../mockData';

export default function Landing() {
  const navigate = useNavigate();
  const [welcomed, setWelcomed] = useState(false);

  if (!welcomed) {
    return (
      <div className="flex flex-col items-center justify-between flex-1 px-6 py-10">
        {/* Brand */}
        <div className="flex-1 flex flex-col items-center justify-center text-center">
          <div className="w-20 h-20 rounded-3xl flex items-center justify-center mb-5 shadow-lg"
            style={{ background: '#1D9E75' }}>
            <ShieldCheck size={40} className="text-white" />
          </div>
          <h1 className="text-3xl font-medium text-gray-900 mb-2">SafeFind</h1>
          <p className="text-base text-gray-500 max-w-xs leading-relaxed">
            Help reunite missing persons with their families — powered by community and AI.
          </p>

          {/* Stats row */}
          <div className="flex gap-6 mt-8">
            {[
              { value: '187', label: 'Reunited' },
              { value: '24', label: 'Active cases' },
              { value: '5 km', label: 'Alert radius' },
            ].map(s => (
              <div key={s.label} className="text-center">
                <p className="text-xl font-medium text-gray-900">{s.value}</p>
                <p className="text-xs text-gray-400 mt-0.5">{s.label}</p>
              </div>
            ))}
          </div>
        </div>

        {/* Actions */}
        <div className="w-full max-w-sm space-y-3">
          <button
            onClick={() => setWelcomed(true)}
            className="w-full py-4 rounded-2xl text-white font-medium text-base transition-all active:scale-98 shadow-sm"
            style={{ background: '#1D9E75' }}>
            Continue as user
          </button>
          <button
            onClick={() => navigate('/admin/login')}
            className="w-full py-3.5 rounded-2xl border border-gray-200 text-sm font-medium text-gray-600 hover:bg-gray-50 transition-colors">
            Admin sign in
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-white overflow-hidden">
      {/* Header */}
      <div className="px-5 pt-5 pb-4" style={{ background: '#1D9E75' }}>
        <div className="flex items-center justify-between mb-4">
          <div>
            <h1 className="text-xl font-medium text-white">SafeFind</h1>
            <p className="text-sm text-green-100">Missing persons network</p>
          </div>
          <img
            src="https://api.dicebear.com/9.x/initials/svg?seed=SF&backgroundColor=ffffff&textColor=1D9E75"
            className="w-8 h-8 rounded-full"
            alt="logo"
          />
        </div>

        {/* Alert banner */}
        <div className="bg-white/20 rounded-xl p-3 flex items-center gap-2">
          <AlertCircle size={16} className="text-white flex-shrink-0" />
          <p className="text-sm text-white">
            <span className="font-medium">3 new reports</span> filed within 5 km of you
          </p>
        </div>
      </div>

      {/* CTAs */}
      <div className="px-5 py-4 grid grid-cols-2 gap-3">
        <button
          onClick={() => navigate('/report')}
          className="flex flex-col items-center gap-2 p-4 rounded-2xl border-2 text-center transition-all active:scale-95"
          style={{ borderColor: '#1D9E75', background: '#f0fdf8' }}>
          <div className="w-10 h-10 rounded-full flex items-center justify-center"
            style={{ background: '#1D9E75' }}>
            <AlertCircle size={20} className="text-white" />
          </div>
          <span className="text-sm font-medium text-gray-800">Report missing person</span>
        </button>

        <button
          onClick={() => navigate('/search')}
          className="flex flex-col items-center gap-2 p-4 rounded-2xl border-2 border-gray-200 bg-white text-center transition-all active:scale-95">
          <div className="w-10 h-10 rounded-full flex items-center justify-center bg-gray-100">
            <Search size={20} className="text-gray-600" />
          </div>
          <span className="text-sm font-medium text-gray-800">Search reports</span>
        </button>
      </div>

      {/* Recent cases */}
      <div className="px-5">
        <h2 className="text-sm font-medium text-gray-500 uppercase tracking-wide mb-3">
          Nearby cases
        </h2>
        <div className="space-y-3">
          {mockCases.map((c) => (
            <button
              key={c.id}
              onClick={() => navigate(`/case/${c.id}`)}
              className="w-full flex items-center gap-3 p-3 bg-white rounded-xl border border-gray-100 shadow-sm text-left transition-all active:scale-98">
              <img src={c.photo} alt={c.name} className="w-12 h-12 rounded-xl object-cover bg-gray-100" />
              <div className="flex-1 min-w-0">
                <p className="font-medium text-gray-900 text-sm truncate">{c.name}</p>
                <div className="flex items-center gap-1 text-xs text-gray-500 mt-0.5">
                  <MapPin size={10} />
                  <span className="truncate">{c.location}</span>
                </div>
                <p className="text-xs text-gray-400 mt-0.5">{c.lastSeen}</p>
              </div>
              <StatusBadge status={c.status} confidence={c.matchConfidence} />
            </button>
          ))}
        </div>
      </div>

      <div className="h-6" />
    </div>
  );
}
