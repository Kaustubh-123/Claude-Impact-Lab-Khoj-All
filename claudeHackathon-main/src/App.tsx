import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import UserLayout from './components/UserLayout';

import Landing from './pages/user/Landing';
import ReportMissing from './pages/user/ReportMissing';
import Confirmed from './pages/user/Confirmed';
import SearchReports from './pages/user/SearchReports';
import CaseDetail from './pages/user/CaseDetail';

import AdminLogin from './pages/admin/AdminLogin';
import Dashboard from './pages/admin/Dashboard';
import AllCases from './pages/admin/AllCases';
import PendingMatches from './pages/admin/PendingMatches';

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        {/* User app — responsive layout */}
        <Route path="/" element={<UserLayout><Landing /></UserLayout>} />
        <Route path="/report" element={<UserLayout><ReportMissing /></UserLayout>} />
        <Route path="/confirmed" element={<UserLayout><Confirmed /></UserLayout>} />
        <Route path="/search" element={<UserLayout><SearchReports /></UserLayout>} />
        <Route path="/case/:id" element={<UserLayout><CaseDetail /></UserLayout>} />

        {/* Admin — AdminLayout handles its own responsive shell */}
        <Route path="/admin/login" element={<AdminLogin />} />
        <Route path="/admin/dashboard" element={<Dashboard />} />
        <Route path="/admin/cases" element={<AllCases />} />
        <Route path="/admin/matches" element={<PendingMatches />} />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
