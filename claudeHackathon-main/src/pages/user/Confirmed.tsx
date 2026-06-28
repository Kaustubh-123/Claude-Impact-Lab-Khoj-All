import { useNavigate } from 'react-router-dom';
import { CheckCircle, Bell, Camera, ChevronRight } from 'lucide-react';

export default function Confirmed() {
  const navigate = useNavigate();

  return (
    <div className="px-5 py-8 flex flex-col items-center text-center min-h-full">
      {/* Success icon */}
      <div className="w-20 h-20 rounded-full flex items-center justify-center mb-5"
        style={{ background: '#EAF3DE' }}>
        <CheckCircle size={42} style={{ color: '#3B6D11' }} />
      </div>

      <h1 className="text-xl font-medium text-gray-900 mb-1">Report submitted</h1>
      <p className="text-sm text-gray-500 mb-6">Case ID assigned</p>

      {/* Case ID pill */}
      <div className="px-6 py-3 rounded-2xl border-2 mb-8"
        style={{ borderColor: '#1D9E75', background: '#f0fdf8' }}>
        <p className="text-2xl font-medium" style={{ color: '#1D9E75' }}>#SF-4821</p>
      </div>

      {/* Notification banner */}
      <div className="w-full rounded-2xl p-4 mb-6 text-left flex items-start gap-3"
        style={{ background: '#EAF3DE' }}>
        <Bell size={18} style={{ color: '#3B6D11' }} className="mt-0.5 flex-shrink-0" />
        <div>
          <p className="text-sm font-medium" style={{ color: '#3B6D11' }}>
            247 users within 5 km notified
          </p>
          <p className="text-xs text-gray-600 mt-0.5">
            AI face matching is running against shelter records and community reports
          </p>
        </div>
      </div>

      {/* Next steps */}
      <div className="w-full space-y-3 mb-8 text-left">
        <h2 className="text-sm font-medium text-gray-500 uppercase tracking-wide">What happens next</h2>

        {[
          { icon: '👥', title: 'Community sightings', desc: 'Nearby users can submit tips and photos' },
          { icon: '🤖', title: 'AI face matching', desc: 'Photos are cross-matched against shelter records instantly' },
          { icon: '🔔', title: 'Push notification', desc: "You'll be notified the moment a match is found" },
        ].map((step) => (
          <div key={step.title} className="flex items-start gap-3 p-3 bg-gray-50 rounded-xl">
            <span className="text-lg">{step.icon}</span>
            <div>
              <p className="text-sm font-medium text-gray-800">{step.title}</p>
              <p className="text-xs text-gray-500 mt-0.5">{step.desc}</p>
            </div>
          </div>
        ))}
      </div>

      {/* CTAs */}
      <button
        onClick={() => navigate('/search')}
        className="w-full py-4 rounded-2xl text-white font-medium flex items-center justify-center gap-2 mb-3"
        style={{ background: '#1D9E75' }}>
        <Camera size={18} />
        Search existing reports
      </button>

      <button
        onClick={() => navigate('/')}
        className="w-full py-4 rounded-2xl border border-gray-200 text-gray-700 font-medium flex items-center justify-center gap-2">
        Go home
        <ChevronRight size={18} />
      </button>
    </div>
  );
}
