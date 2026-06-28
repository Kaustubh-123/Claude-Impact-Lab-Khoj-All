import type { CaseStatus } from '../types';

interface Props {
  status: CaseStatus;
  confidence?: number;
}

export default function StatusBadge({ status, confidence }: Props) {
  if (status === 'missing') {
    return (
      <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium"
        style={{ background: 'var(--missing-bg)', color: 'var(--missing-text)' }}>
        Missing
      </span>
    );
  }
  if (status === 'match_found') {
    return (
      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-medium"
        style={{ background: 'var(--match-bg)', color: 'var(--match-text)' }}>
        Match found {confidence ? `· ${confidence}%` : ''}
      </span>
    );
  }
  return (
    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium"
      style={{ background: 'var(--reunited-bg)', color: 'var(--reunited-text)' }}>
      Reunited
    </span>
  );
}
