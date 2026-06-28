import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { TrendingUp, TrendingDown, MapPin } from 'lucide-react';
import AdminLayout from './AdminLayout';
import StatusBadge from '../../components/StatusBadge';
import { mockCases } from '../../mockData';
import type { CaseStatus } from '../../types';

const weeklyData = [
  { day: 'Mon', missing: 4, matches: 2, reunited: 1 },
  { day: 'Tue', missing: 6, matches: 3, reunited: 2 },
  { day: 'Wed', missing: 3, matches: 4, reunited: 3 },
  { day: 'Thu', missing: 7, matches: 2, reunited: 1 },
  { day: 'Fri', missing: 5, matches: 5, reunited: 4 },
  { day: 'Sat', missing: 8, matches: 3, reunited: 2 },
  { day: 'Sun', missing: 4, matches: 6, reunited: 5 },
];

const CHART_HEIGHT = 100;
const maxVal = Math.max(...weeklyData.map(d => d.missing + d.matches + d.reunited));

type DashFilter = 'all' | 'missing' | 'match_found' | 'reunited';

export default function Dashboard() {
  const navigate = useNavigate();
  const [caseFilter, setCaseFilter] = useState<DashFilter>('all');

  const stats = [
    { label: 'Active cases', value: 24, delta: '+3 today', positive: false },
    { label: 'Reunited', value: 187, delta: '+12 this week', positive: true },
    { label: 'Pending', value: 2, delta: 'Needs review', positive: false },
  ];

  const filterOptions: { key: DashFilter; label: string }[] = [
    { key: 'all', label: 'All' },
    { key: 'missing', label: 'Missing' },
    { key: 'match_found', label: 'Match' },
    { key: 'reunited', label: 'Reunited' },
  ];

  const filteredCases = caseFilter === 'all'
    ? mockCases
    : mockCases.filter(c => c.status === caseFilter as CaseStatus);

  return (
    <AdminLayout>
      <h1 className="text-base font-semibold text-gray-900 mb-3">Dashboard</h1>

      {/* Stat cards — 3 columns, compact */}
      <div className="grid grid-cols-3 gap-2 mb-4">
        {stats.map(s => (
          <div key={s.label} className="bg-white rounded-xl p-3 border border-gray-100 shadow-sm">
            <p className="text-xs text-gray-400 leading-tight mb-1">{s.label}</p>
            <p className="text-2xl font-semibold text-gray-900">{s.value}</p>
            <div className={`flex items-center gap-0.5 text-xs font-medium mt-1 leading-tight ${s.positive ? 'text-green-600' : 'text-orange-500'}`}>
              {s.positive ? <TrendingUp size={10} /> : <TrendingDown size={10} />}
              <span>{s.delta}</span>
            </div>
          </div>
        ))}
      </div>

      {/* Weekly activity — full width */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-4 mb-4">
        <h2 className="text-sm font-medium text-gray-900 mb-3">Weekly activity</h2>

        <div className="flex items-end gap-1.5 mb-2" style={{ height: `${CHART_HEIGHT}px` }}>
          {weeklyData.map(d => {
            const total = d.missing + d.matches + d.reunited;
            const barPx = (total / maxVal) * CHART_HEIGHT;
            return (
              <div key={d.day} className="flex-1 flex flex-col justify-end">
                <div
                  className="w-full flex flex-col rounded-sm overflow-hidden"
                  style={{ height: `${barPx}px` }}>
                  <div style={{ flex: d.missing, background: '#F5A5A5' }} />
                  <div style={{ flex: d.matches, background: '#F5CE87' }} />
                  <div style={{ flex: d.reunited, background: '#90C46A' }} />
                </div>
              </div>
            );
          })}
        </div>

        <div className="flex justify-between mb-3">
          {weeklyData.map(d => (
            <span key={d.day} className="text-xs text-gray-400 flex-1 text-center">{d.day}</span>
          ))}
        </div>

        <div className="flex gap-4">
          {[
            { color: '#F5A5A5', label: 'Missing' },
            { color: '#F5CE87', label: 'Matches' },
            { color: '#90C46A', label: 'Reunited' },
          ].map(l => (
            <div key={l.label} className="flex items-center gap-1.5">
              <div className="w-2.5 h-2.5 rounded-sm flex-shrink-0" style={{ background: l.color }} />
              <span className="text-xs text-gray-500">{l.label}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Recent cases — card list */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden">
        <div className="flex items-center justify-between px-4 py-3 border-b border-gray-100">
          <h2 className="text-sm font-medium text-gray-900">Recent cases</h2>
          <button
            onClick={() => navigate('/admin/cases')}
            className="text-xs font-medium"
            style={{ color: '#0C447C' }}>
            View all
          </button>
        </div>

        {/* Filter pills */}
        <div className="flex gap-2 px-4 py-2.5 border-b border-gray-50 overflow-x-auto">
          {filterOptions.map(f => (
            <button
              key={f.key}
              onClick={() => setCaseFilter(f.key)}
              className="px-3 py-1 rounded-full text-xs font-medium transition-colors whitespace-nowrap flex-shrink-0"
              style={caseFilter === f.key
                ? { background: '#0C447C', color: 'white' }
                : { background: '#f3f4f6', color: '#6b7280' }}>
              {f.label}
            </button>
          ))}
        </div>

        {/* Case cards */}
        <div className="divide-y divide-gray-50">
          {filteredCases.length === 0 ? (
            <p className="px-4 py-8 text-center text-sm text-gray-400">No cases with this status</p>
          ) : filteredCases.map(c => (
            <button
              key={c.id}
              onClick={() => navigate(`/case/${c.id}`)}
              className="w-full flex items-center gap-3 px-4 py-3 hover:bg-gray-50 transition-colors text-left">
              <img src={c.photo} alt={c.name} className="w-10 h-10 rounded-xl object-cover bg-gray-100 flex-shrink-0" />
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-gray-900 truncate">{c.name}</p>
                <div className="flex items-center gap-1 text-xs text-gray-400 mt-0.5">
                  <MapPin size={10} className="flex-shrink-0" />
                  <span className="truncate">{c.location}</span>
                  <span className="flex-shrink-0">· Age {c.age}</span>
                </div>
              </div>
              <StatusBadge status={c.status} confidence={c.matchConfidence} />
            </button>
          ))}
        </div>
      </div>
    </AdminLayout>
  );
}
