import { useState } from 'react';
import { CheckCircle, XCircle, MapPin } from 'lucide-react';
import AdminLayout from './AdminLayout';
import { mockPendingMatches } from '../../mockData';
import type { PendingMatch } from '../../types';

export default function PendingMatches() {
  const [matches] = useState<PendingMatch[]>(mockPendingMatches);
  const [resolved, setResolved] = useState<Record<string, 'confirmed' | 'dismissed'>>({});

  const handleAction = (id: string, action: 'confirmed' | 'dismissed') => {
    setResolved(prev => ({ ...prev, [id]: action }));
  };

  const pending = matches.filter(m => !resolved[m.id]);
  const done = matches.filter(m => !!resolved[m.id]);

  return (
    <AdminLayout>
      <div className="mb-6">
        <h1 className="text-xl font-medium text-gray-900">Pending AI matches</h1>
        <p className="text-sm text-gray-500 mt-1">Review face matches before notifying families</p>
      </div>

      {pending.length === 0 && done.length > 0 && (
        <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-8 text-center mb-6">
          <div className="w-14 h-14 rounded-full flex items-center justify-center mx-auto mb-3"
            style={{ background: '#EAF3DE' }}>
            <CheckCircle size={28} style={{ color: '#3B6D11' }} />
          </div>
          <p className="font-medium text-gray-800">All matches reviewed</p>
          <p className="text-sm text-gray-500 mt-1">No pending AI matches at the moment</p>
        </div>
      )}

      {pending.length > 0 && (
        <div className="space-y-4 mb-6">
          <h2 className="text-sm font-medium text-gray-500 uppercase tracking-wide">
            Awaiting review ({pending.length})
          </h2>
          {pending.map(m => (
            <MatchCard
              key={m.id}
              match={m}
              onConfirm={() => handleAction(m.id, 'confirmed')}
              onDismiss={() => handleAction(m.id, 'dismissed')}
            />
          ))}
        </div>
      )}

      {done.length > 0 && (
        <div className="space-y-4">
          <h2 className="text-sm font-medium text-gray-500 uppercase tracking-wide">
            Reviewed ({done.length})
          </h2>
          {done.map(m => (
            <div key={m.id} className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5 opacity-60">
              <div className="flex items-center gap-3">
                <img src={m.missingCase.photo} alt={m.missingCase.name} className="w-12 h-12 rounded-xl bg-gray-100" />
                <div>
                  <p className="font-medium text-gray-900 text-sm">{m.missingCase.name}</p>
                  <p className="text-xs text-gray-400 mt-0.5">
                    {resolved[m.id] === 'confirmed' ? '✓ Confirmed — family notified' : '✗ Dismissed'}
                  </p>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {matches.length === 0 && (
        <div className="text-center py-16 text-gray-400 text-sm">No pending matches</div>
      )}
    </AdminLayout>
  );
}

function MatchCard({ match, onConfirm, onDismiss }: {
  match: PendingMatch;
  onConfirm: () => void;
  onDismiss: () => void;
}) {
  const confidence = match.confidence;
  const barColor = confidence >= 90 ? '#3B6D11' : confidence >= 70 ? '#854F0B' : '#A32D2D';

  return (
    <div className="bg-white rounded-2xl border border-gray-100 shadow-sm p-5">
      <div className="flex items-start gap-4">
        <img
          src={match.missingCase.photo}
          alt={match.missingCase.name}
          className="w-16 h-16 rounded-2xl object-cover bg-gray-100"
        />
        <div className="flex-1 min-w-0">
          <div className="flex items-start justify-between gap-2">
            <div>
              <p className="font-medium text-gray-900">{match.missingCase.name}</p>
              <p className="text-sm text-gray-500 mt-0.5">{match.missingCase.age} years old · #{match.missingCase.id}</p>
            </div>
            {/* Confidence badge */}
            <div className="flex-shrink-0 text-right">
              <div className="text-2xl font-medium" style={{ color: barColor }}>
                {confidence}%
              </div>
              <p className="text-xs text-gray-400">confidence</p>
            </div>
          </div>

          {/* Confidence bar */}
          <div className="mt-3 h-1.5 bg-gray-100 rounded-full overflow-hidden">
            <div
              className="h-full rounded-full transition-all"
              style={{ width: `${confidence}%`, background: barColor }}
            />
          </div>

          {/* Source */}
          <div className="flex items-center gap-1.5 mt-3 text-xs text-gray-500">
            <MapPin size={11} />
            <span>Shelter — {match.location}</span>
          </div>
          <p className="text-xs text-gray-400 mt-1">Matched {new Date(match.matchedAt).toLocaleString()}</p>
        </div>
      </div>

      {/* Actions */}
      <div className="flex gap-3 mt-4">
        <button
          onClick={onConfirm}
          className="flex-1 flex items-center justify-center gap-2 py-3 rounded-xl text-sm font-medium text-white transition-all"
          style={{ background: '#1D9E75' }}>
          <CheckCircle size={16} />
          Confirm match — notify family
        </button>
        <button
          onClick={onDismiss}
          className="flex-1 flex items-center justify-center gap-2 py-3 rounded-xl text-sm font-medium border border-gray-200 text-gray-600 hover:bg-gray-50 transition-colors">
          <XCircle size={16} />
          Dismiss
        </button>
      </div>
    </div>
  );
}
