export type CaseStatus = 'missing' | 'match_found' | 'reunited';

export interface MissingCase {
  id: string;
  name: string;
  age: number;
  gender: string;
  photo: string;
  lastSeen: string;
  location: string;
  wearing: string;
  medicalNotes: string;
  relationship: string;
  status: CaseStatus;
  reportedAt: string;
  matchConfidence?: number;
}

export interface PendingMatch {
  id: string;
  missingCase: MissingCase;
  matchedAt: string;
  source: 'shelter';
  location: string;
  confidence: number;
}

export interface Sighting {
  id: string;
  caseId: string;
  note: string;
  submittedAt: string;
}
