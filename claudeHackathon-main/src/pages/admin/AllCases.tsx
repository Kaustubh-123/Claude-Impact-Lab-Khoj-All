import { useState } from 'react';
import { Search, Download, Pencil } from 'lucide-react';
import AdminLayout from './AdminLayout';
import StatusBadge from '../../components/StatusBadge';
import { mockCases } from '../../mockData';
import type { CaseStatus } from '../../types';

type StatusFilter = 'all' | CaseStatus;

const filterOptions: { key: StatusFilter; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'missing', label: 'Missing' },
  { key: 'match_found', label: 'Match found' },
  { key: 'reunited', label: 'Reunited' },
];

export default function AllCases() {
  const [query, setQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all');

  const filtered = mockCases.filter(c => {
    const q = query.toLowerCase();
    const matchesQuery = !q ||
      c.name.toLowerCase().includes(q) ||
      c.location.toLowerCase().includes(q) ||
      c.id.toLowerCase().includes(q);
    const matchesStatus = statusFilter === 'all' || c.status === statusFilter;
    return matchesQuery && matchesStatus;
  });

  return (
    <AdminLayout>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-xl font-medium text-gray-900">All cases</h1>
        <button className="flex items-center gap-2 px-4 py-2 rounded-xl border border-gray-200 text-sm font-medium text-gray-700 hover:bg-gray-50 transition-colors">
          <Download size={14} />
          Export CSV
        </button>
      </div>

      {/* Search + filter row */}
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3 mb-4">
        <div className="flex-1 flex items-center gap-2 bg-white border border-gray-200 rounded-xl px-4 py-3 shadow-sm">
          <Search size={16} className="text-gray-400 flex-shrink-0" />
          <input
            type="text"
            value={query}
            onChange={e => setQuery(e.target.value)}
            placeholder="Search by name, ID, or location..."
            className="flex-1 bg-transparent text-sm text-gray-800 placeholder-gray-400 focus:outline-none"
          />
        </div>
        <div className="flex flex-wrap gap-2">
          {filterOptions.map(f => (
            <button
              key={f.key}
              onClick={() => setStatusFilter(f.key)}
              className="px-3 py-2 rounded-xl text-xs font-medium transition-colors whitespace-nowrap"
              style={statusFilter === f.key
                ? { background: '#0C447C', color: 'white' }
                : { background: 'white', color: '#6b7280', border: '1px solid #e5e7eb' }}>
              {f.label}
            </button>
          ))}
        </div>
      </div>

      {/* Table */}
      <div className="bg-white rounded-2xl border border-gray-100 shadow-sm overflow-hidden overflow-x-auto">
        <table className="w-full min-w-[600px]">
          <thead>
            <tr className="border-b border-gray-100">
              {['', 'Case ID', 'Name', 'Age', 'Location', 'Reported', 'Status', 'Actions'].map(h => (
                <th key={h} className="px-4 py-3 text-left text-xs font-medium text-gray-400 uppercase tracking-wide">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-50">
            {filtered.map(c => (
              <tr key={c.id} className="hover:bg-gray-50 transition-colors">
                <td className="px-4 py-3">
                  <img src={c.photo} alt={c.name} className="w-9 h-9 rounded-xl bg-gray-100" />
                </td>
                <td className="px-4 py-3 text-xs font-medium text-gray-400">#{c.id}</td>
                <td className="px-4 py-3 text-sm font-medium text-gray-900">{c.name}</td>
                <td className="px-4 py-3 text-sm text-gray-600">{c.age}</td>
                <td className="px-4 py-3 text-sm text-gray-600 max-w-36 truncate">{c.location}</td>
                <td className="px-4 py-3 text-xs text-gray-400">{c.lastSeen}</td>
                <td className="px-4 py-3">
                  <StatusBadge status={c.status} confidence={c.matchConfidence} />
                </td>
                <td className="px-4 py-3">
                  <button className="p-1.5 rounded-lg hover:bg-gray-100 transition-colors text-gray-500">
                    <Pencil size={14} />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {filtered.length === 0 && (
          <div className="text-center py-12 text-gray-400 text-sm">No cases match your search</div>
        )}
      </div>
    </AdminLayout>
  );
}
