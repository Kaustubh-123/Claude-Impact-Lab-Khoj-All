import { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ChevronLeft, MapPin, Share2, MessageCircle, Send, AlertCircle } from 'lucide-react';
import StatusBadge from '../../components/StatusBadge';
import { mockCases } from '../../mockData';

export default function CaseDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [sighting, setSighting] = useState('');
  const [submitted, setSubmitted] = useState(false);

  const c = mockCases.find(m => m.id === id);
  if (!c) {
    return (
      <div className="flex items-center justify-center h-64">
        <p className="text-gray-500">Case not found</p>
      </div>
    );
  }

  const handleSightingSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!sighting.trim()) return;
    setSubmitted(true);
    setSighting('');
  };

  return (
    <div>
      {/* Header */}
      <div className="flex items-center gap-3 px-5 py-4 sticky top-0 bg-white border-b border-gray-100 z-10">
        <button onClick={() => navigate(-1)} className="p-1 -ml-1">
          <ChevronLeft size={22} className="text-gray-700" />
        </button>
        <h1 className="text-base font-medium text-gray-900 flex-1">Case #{c.id}</h1>
        <StatusBadge status={c.status} confidence={c.matchConfidence} />
      </div>

      <div className="px-5 py-4 space-y-5">
        {/* Photo + name */}
        <div className="flex items-center gap-4">
          <img src={c.photo} alt={c.name} className="w-24 h-24 rounded-2xl object-cover bg-gray-100" />
          <div>
            <h2 className="text-xl font-medium text-gray-900">{c.name}</h2>
            <p className="text-sm text-gray-500 mt-1">Reported {c.lastSeen}</p>
            {c.matchConfidence && (
              <div className="mt-2 px-3 py-1 rounded-lg inline-block text-xs font-medium"
                style={{ background: 'var(--match-bg)', color: 'var(--match-text)' }}>
                AI match: {c.matchConfidence}% confidence
              </div>
            )}
          </div>
        </div>

        {/* Info rows */}
        <div className="bg-gray-50 rounded-2xl divide-y divide-gray-100">
          {[
            { label: 'Age', value: `${c.age} years old` },
            { label: 'Gender', value: c.gender },
            { label: 'Last seen', value: c.location },
            { label: 'Wearing', value: c.wearing || 'Not specified' },
            { label: 'Medical notes', value: c.medicalNotes || 'None' },
            { label: 'Reported by', value: 'Family member' },
          ].map(row => (
            <div key={row.label} className="flex items-start gap-3 px-4 py-3">
              <span className="text-xs font-medium text-gray-400 w-24 flex-shrink-0 pt-0.5">{row.label}</span>
              <span className="text-sm text-gray-800">{row.value}</span>
            </div>
          ))}
        </div>

        {/* Last seen map placeholder */}
        <div className="rounded-2xl overflow-hidden border border-gray-200 h-32 bg-gray-100 flex items-center justify-center">
          <div className="flex items-center gap-2 text-gray-400">
            <MapPin size={16} />
            <span className="text-sm">{c.location}</span>
          </div>
        </div>

        {/* Submit sighting */}
        {!submitted ? (
          <div>
            <h3 className="text-sm font-medium text-gray-700 mb-2">Submit a sighting</h3>
            <form onSubmit={handleSightingSubmit}>
              <textarea
                value={sighting}
                onChange={e => setSighting(e.target.value)}
                placeholder="Describe where or when you saw this person..."
                rows={3}
                className="w-full border border-gray-200 rounded-xl px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-green-400 resize-none mb-3"
              />
              <button
                type="submit"
                className="w-full py-3.5 rounded-xl text-white font-medium flex items-center justify-center gap-2"
                style={{ background: '#1D9E75' }}>
                <Send size={16} />
                Submit sighting
              </button>
            </form>
          </div>
        ) : (
          <div className="p-4 rounded-2xl flex items-center gap-3"
            style={{ background: 'var(--reunited-bg)' }}>
            <AlertCircle size={18} style={{ color: 'var(--reunited-text)' }} />
            <p className="text-sm" style={{ color: 'var(--reunited-text)' }}>
              Thank you — your sighting has been reported to the family.
            </p>
          </div>
        )}

        {/* Share + contact */}
        <div className="grid grid-cols-2 gap-3">
          <button className="flex items-center justify-center gap-2 py-3.5 rounded-xl border border-gray-200 text-sm font-medium text-gray-700">
            <Share2 size={16} />
            Share case
          </button>
          <button className="flex items-center justify-center gap-2 py-3.5 rounded-xl border border-gray-200 text-sm font-medium text-gray-700">
            <MessageCircle size={16} />
            Contact
          </button>
        </div>

        <div className="h-4" />
      </div>
    </div>
  );
}
