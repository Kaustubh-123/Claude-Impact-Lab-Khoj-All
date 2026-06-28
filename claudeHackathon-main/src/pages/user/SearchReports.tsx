import { useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { ChevronLeft, Search, Camera, MapPin, X } from 'lucide-react';
import StatusBadge from '../../components/StatusBadge';
import { mockCases } from '../../mockData';

type Filter = 'all' | 'children' | 'elderly' | 'nearby';

export default function SearchReports() {
  const navigate = useNavigate();
  const [query, setQuery] = useState('');
  const [filter, setFilter] = useState<Filter>('all');
  const [photoPreview, setPhotoPreview] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleUpload = (e: { target: HTMLInputElement }) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const url = URL.createObjectURL(file);
    setPhotoPreview(url);
  };

  const filters: { key: Filter; label: string }[] = [
    { key: 'all', label: 'All' },
    { key: 'children', label: 'Children' },
    { key: 'elderly', label: 'Elderly' },
    { key: 'nearby', label: 'Nearby' },
  ];

  const filtered = mockCases.filter((c) => {
    const q = query.toLowerCase();
    const matchesQuery = !q || c.name.toLowerCase().includes(q) ||
      c.location.toLowerCase().includes(q) ||
      String(c.age).includes(q);
    const matchesFilter =
      filter === 'all' ||
      (filter === 'children' && c.age < 18) ||
      (filter === 'elderly' && c.age >= 60) ||
      filter === 'nearby';
    return matchesQuery && matchesFilter;
  });

  return (
    <div>
      {/* Header */}
      <div className="sticky top-0 bg-white z-10">
        <div className="flex items-center gap-3 px-5 py-4 border-b border-gray-100">
          <button onClick={() => navigate('/')} className="p-1 -ml-1">
            <ChevronLeft size={22} className="text-gray-700" />
          </button>
          <h1 className="text-base font-medium text-gray-900">Search reports</h1>
        </div>

        {/* Search bar */}
        <div className="px-5 py-3">
          <div className="flex items-center gap-2 bg-gray-100 rounded-xl px-4 py-3">
            <Search size={16} className="text-gray-400 flex-shrink-0" />
            <input
              type="text"
              value={query}
              onChange={e => setQuery(e.target.value)}
              placeholder="Search by name, location, or age..."
              className="flex-1 bg-transparent text-sm text-gray-800 placeholder-gray-400 focus:outline-none"
            />
          </div>
        </div>

        {/* Filter chips */}
        <div className="flex gap-2 px-5 pb-3 overflow-x-auto">
          {filters.map(f => (
            <button
              key={f.key}
              onClick={() => setFilter(f.key)}
              className="flex-shrink-0 px-4 py-1.5 rounded-full text-sm font-medium transition-colors"
              style={filter === f.key
                ? { background: '#1D9E75', color: 'white' }
                : { background: '#f3f4f6', color: '#6b7280' }}>
              {f.label}
            </button>
          ))}
        </div>
      </div>

      {/* Hidden file input */}
      <input
        ref={fileInputRef}
        type="file"
        accept="image/*"
        className="hidden"
        onChange={handleUpload}
      />

      {/* AI face match CTA */}
      <div className="mx-5 mb-4 p-3 border border-dashed rounded-2xl flex items-center gap-3"
        style={{ borderColor: photoPreview ? '#1D9E75' : '#d1d5db', background: photoPreview ? '#f0fdf8' : 'white' }}>
        <div className="w-10 h-10 rounded-xl flex items-center justify-center flex-shrink-0 overflow-hidden bg-gray-100">
          {photoPreview
            ? <img src={photoPreview} alt="Uploaded" className="w-full h-full object-cover" />
            : <Camera size={18} className="text-gray-600" />}
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-medium text-gray-800">
            {photoPreview ? 'Photo uploaded — searching...' : 'Try AI face match'}
          </p>
          <p className="text-xs text-gray-500">
            {photoPreview ? 'Comparing against all cases' : 'Upload a photo for instant similarity search'}
          </p>
        </div>
        {photoPreview ? (
          <button
            onClick={() => { setPhotoPreview(null); if (fileInputRef.current) fileInputRef.current.value = ''; }}
            className="p-1.5 rounded-lg text-gray-400 hover:text-gray-600 transition-colors">
            <X size={16} />
          </button>
        ) : (
          <button
            onClick={() => fileInputRef.current?.click()}
            className="text-xs font-semibold px-3 py-1.5 rounded-lg transition-colors"
            style={{ background: '#1D9E75', color: 'white' }}>
            Upload
          </button>
        )}
      </div>

      {/* Results */}
      <div className="px-5">
        <p className="text-xs text-gray-400 mb-3">{filtered.length} result{filtered.length !== 1 ? 's' : ''}</p>
        {filtered.length === 0 ? (
          <div className="text-center py-12">
            <p className="text-gray-500 text-sm mb-3">No matches for "{query}"</p>
            <button className="text-sm font-medium" style={{ color: '#1D9E75' }}>
              Try photo search instead
            </button>
          </div>
        ) : (
          <div className="space-y-3 pb-6">
            {filtered.map((c) => (
              <button
                key={c.id}
                onClick={() => navigate(`/case/${c.id}`)}
                className="w-full flex items-center gap-3 p-3 bg-white rounded-xl border border-gray-100 shadow-sm text-left">
                <img src={c.photo} alt={c.name} className="w-14 h-14 rounded-xl object-cover bg-gray-100" />
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between mb-1">
                    <p className="font-medium text-gray-900 text-sm">{c.name}, {c.age}</p>
                    <StatusBadge status={c.status} confidence={c.matchConfidence} />
                  </div>
                  <div className="flex items-center gap-1 text-xs text-gray-500">
                    <MapPin size={10} />
                    <span className="truncate">{c.location}</span>
                  </div>
                  <p className="text-xs text-gray-400 mt-0.5">{c.lastSeen}</p>
                </div>
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
