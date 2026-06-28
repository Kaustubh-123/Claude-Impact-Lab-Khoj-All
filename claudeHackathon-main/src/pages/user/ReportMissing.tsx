import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ChevronLeft, Camera, Upload } from 'lucide-react';

export default function ReportMissing() {
  const navigate = useNavigate();
  const [form, setForm] = useState({
    name: '',
    age: '',
    gender: '',
    phone: '',
    location: '',
    wearing: '',
    medicalNotes: '',
    relationship: '',
  });
  const [photoPreview, setPhotoPreview] = useState<string | null>(null);

  const handleChange = (field: string, value: string) => {
    setForm(prev => ({ ...prev, [field]: value }));
  };

  const handlePhotoChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      const reader = new FileReader();
      reader.onload = (ev) => setPhotoPreview(ev.target?.result as string);
      reader.readAsDataURL(file);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    navigate('/confirmed');
  };

  return (
    <div>
      {/* Header */}
      <div className="flex items-center gap-3 px-5 py-4 sticky top-0 bg-white border-b border-gray-100 z-10">
        <button onClick={() => navigate('/')} className="p-1 -ml-1">
          <ChevronLeft size={22} className="text-gray-700" />
        </button>
        <h1 className="text-base font-medium text-gray-900">Report a missing person</h1>
      </div>

      <form onSubmit={handleSubmit} className="px-5 py-4 space-y-5">
        {/* Photo upload */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">Photo</label>
          {photoPreview ? (
            <div className="relative w-28 h-28">
              <img src={photoPreview} alt="Preview" className="w-28 h-28 rounded-2xl object-cover" />
              <button
                type="button"
                onClick={() => setPhotoPreview(null)}
                className="absolute -top-2 -right-2 w-6 h-6 bg-gray-800 rounded-full text-white text-xs flex items-center justify-center">
                ×
              </button>
            </div>
          ) : (
            <label className="flex flex-col items-center justify-center w-full h-32 border-2 border-dashed border-gray-300 rounded-2xl cursor-pointer bg-gray-50 hover:bg-gray-100 transition-colors">
              <div className="flex gap-3 mb-2">
                <Camera size={20} className="text-gray-400" />
                <Upload size={20} className="text-gray-400" />
              </div>
              <span className="text-sm text-gray-500">Take photo or upload</span>
              <input type="file" accept="image/*" className="hidden" onChange={handlePhotoChange} />
            </label>
          )}
        </div>

        {/* Name */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1.5">Full name *</label>
          <input
            type="text"
            required
            value={form.name}
            onChange={e => handleChange('name', e.target.value)}
            placeholder="e.g. Arjun Sharma"
            className="w-full border border-gray-200 rounded-xl px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-green-400"
          />
        </div>

        {/* Age + Gender row */}
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1.5">Age *</label>
            <input
              type="number"
              required
              value={form.age}
              onChange={e => handleChange('age', e.target.value)}
              placeholder="Age"
              min="0"
              max="120"
              className="w-full border border-gray-200 rounded-xl px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-green-400"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1.5">Gender *</label>
            <select
              required
              value={form.gender}
              onChange={e => handleChange('gender', e.target.value)}
              className="w-full border border-gray-200 rounded-xl px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-green-400 bg-white">
              <option value="">Select</option>
              <option>Male</option>
              <option>Female</option>
              <option>Other</option>
            </select>
          </div>
        </div>

        {/* Phone */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1.5">Your phone number *</label>
          <input
            type="tel"
            required
            value={form.phone}
            onChange={e => handleChange('phone', e.target.value)}
            placeholder="+91 98765 43210"
            className="w-full border border-gray-200 rounded-xl px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-green-400"
          />
        </div>

        {/* Last seen location */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1.5">Last seen location *</label>
          <input
            type="text"
            required
            value={form.location}
            onChange={e => handleChange('location', e.target.value)}
            placeholder="e.g. Dadar Railway Station, Mumbai"
            className="w-full border border-gray-200 rounded-xl px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-green-400"
          />
        </div>

        {/* Wearing */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1.5">What they were wearing</label>
          <input
            type="text"
            value={form.wearing}
            onChange={e => handleChange('wearing', e.target.value)}
            placeholder="e.g. Blue school uniform, red backpack"
            className="w-full border border-gray-200 rounded-xl px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-green-400"
          />
        </div>

        {/* Medical notes */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1.5">Medical conditions / distinguishing marks</label>
          <textarea
            value={form.medicalNotes}
            onChange={e => handleChange('medicalNotes', e.target.value)}
            placeholder="e.g. Mild asthma, carries inhaler"
            rows={2}
            className="w-full border border-gray-200 rounded-xl px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-green-400 resize-none"
          />
        </div>

        {/* Relationship */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1.5">Your relationship to them *</label>
          <select
            required
            value={form.relationship}
            onChange={e => handleChange('relationship', e.target.value)}
            className="w-full border border-gray-200 rounded-xl px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-green-400 bg-white">
            <option value="">Select</option>
            <option>Parent</option>
            <option>Child</option>
            <option>Sibling</option>
            <option>Spouse</option>
            <option>Friend</option>
            <option>Other</option>
          </select>
        </div>

        <button
          type="submit"
          className="w-full py-4 rounded-2xl text-white font-medium text-base transition-all active:scale-98"
          style={{ background: '#1D9E75' }}>
          Submit report
        </button>

        <div className="h-4" />
      </form>
    </div>
  );
}
