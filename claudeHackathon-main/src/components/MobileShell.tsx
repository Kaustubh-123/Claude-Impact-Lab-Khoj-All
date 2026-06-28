import { type ReactNode } from 'react';

interface Props {
  children: ReactNode;
  primaryColor?: string;
}

export default function MobileShell({ children, primaryColor = '#1D9E75' }: Props) {
  return (
    <div className="min-h-screen flex items-start justify-center bg-gray-200 py-8 px-4">
      <div
        className="w-full max-w-sm bg-white rounded-3xl shadow-2xl overflow-hidden flex flex-col"
        style={{ height: '812px' }}>
        {/* Status bar */}
        <div
          className="h-7 flex items-center justify-between px-5 text-xs text-white font-medium flex-shrink-0"
          style={{ background: primaryColor }}>
          <span className="font-semibold tracking-tight">9:41</span>
          <div className="flex items-center gap-1.5">
            {/* Signal bars */}
            <svg width="16" height="10" viewBox="0 0 16 10" fill="none">
              <rect x="0" y="6" width="3" height="4" rx="0.5" fill="white" />
              <rect x="4.5" y="4" width="3" height="6" rx="0.5" fill="white" />
              <rect x="9" y="2" width="3" height="8" rx="0.5" fill="white" />
              <rect x="13.5" y="0" width="3" height="10" rx="0.5" fill="white" opacity="0.4" />
            </svg>
            {/* WiFi */}
            <svg width="14" height="10" viewBox="0 0 14 10" fill="none">
              <path d="M7 8.5a1 1 0 110 2 1 1 0 010-2z" fill="white" />
              <path d="M3.5 6.5C4.5 5.3 5.7 4.5 7 4.5s2.5.8 3.5 2" stroke="white" strokeWidth="1.2" strokeLinecap="round" fill="none"/>
              <path d="M1 4C2.5 2.2 4.6 1 7 1s4.5 1.2 6 3" stroke="white" strokeWidth="1.2" strokeLinecap="round" fill="none" opacity="0.6"/>
            </svg>
            {/* Battery */}
            <svg width="20" height="10" viewBox="0 0 20 10" fill="none">
              <rect x="0.5" y="1" width="16" height="8" rx="1.5" stroke="white" strokeWidth="1" />
              <rect x="17" y="3.5" width="2.5" height="3" rx="1" fill="white" opacity="0.6" />
              <rect x="2" y="2.5" width="11" height="5" rx="1" fill="white" />
            </svg>
          </div>
        </div>

        {/* Scrollable content area */}
        <div className="flex-1 overflow-y-auto flex flex-col">
          {children}
        </div>
      </div>
    </div>
  );
}
