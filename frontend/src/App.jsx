import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import Header from './components/Header';
import Footer from './components/Footer';
import ProtectedRoute from './components/ProtectedRoute';
import RegistrationPage from './pages/RegistrationPage';
import LoginPage from './pages/LoginPage';
import AdminDashboard from './pages/AdminDashboard';
import AdminLogin from './pages/AdminLogin';
import StudentDashboard from './pages/StudentDashboard';
import StudentProfile from './pages/StudentProfile';
import CourseMaterials from './pages/CourseMaterials';
import ExamResults from './pages/ExamResults';
import Certificates from './pages/Certificates';
import LiveClasses from './pages/LiveClasses';
import InstructorDashboard from './pages/instructor/InstructorDashboard';
import InstructorMessages from './pages/instructor/InstructorMessages';
import InstructorTasks from './pages/InstructorTasks';
import AddInstructor from './pages/admin/AddInstructor';
import StudentManagement from './pages/admin/StudentManagement';
import ExamCenter from './pages/admin/ExamCenter';
import SystemAnnouncements from './pages/admin/SystemAnnouncements';
import InstructorMaterials from './pages/instructor/InstructorMaterials';
import InstructorLiveClass from './pages/instructor/InstructorLiveClass';
import InstructorAnnouncements from './pages/instructor/InstructorAnnouncements';
import InstructorStudents from './pages/instructor/InstructorStudents';
import InstructorEvaluation from './pages/instructor/InstructorEvaluation';
import StudentAnnouncements from './pages/student/StudentAnnouncements';
import ForcePasswordChange from './pages/ForcePasswordChange';
import AdaptiveExam from './pages/AdaptiveExam';
import ExamPlayer from './pages/student/ExamPlayer';

// eslint-disable-next-line react/prop-types
const SessionBootstrapGate = ({ children }) => {
  const { isInitializing } = useAuth();

  if (isInitializing) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50">
        <div className="text-slate-600 font-semibold animate-pulse">
          Oturum ve profil bilgileri yükleniyor...
        </div>
      </div>
    );
  }

  return children;
};

const AppRoutes = () => {
  return (
    <SessionBootstrapGate>
      <div className="min-h-screen flex flex-col bg-slate-50 text-slate-800">
        <Header />

        <main className="flex-grow flex items-center justify-center p-4 md:p-10 relative overflow-hidden">
          <Routes>
            {/* Kamuya Açık Rotalar */}
            <Route path="/" element={<RegistrationPage />} />
            <Route path="/register" element={<RegistrationPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/admin-login" element={<AdminLogin />} />

            {/* Admin Rotaları */}
            <Route
              path="/admin-panel"
              element={
                <ProtectedRoute allowedRoles={['ADMIN']}>
                  <AdminDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin-ogrenciler"
              element={
                <ProtectedRoute allowedRoles={['ADMIN']}>
                  <StudentManagement />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin-duyurular"
              element={
                <ProtectedRoute allowedRoles={['ADMIN']}>
                  <SystemAnnouncements />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin-egitmen-ekle"
              element={
                <ProtectedRoute allowedRoles={['ADMIN']}>
                  <AddInstructor />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin-sinav-merkezi"
              element={
                <ProtectedRoute allowedRoles={['ADMIN']}>
                  <ExamCenter />
                </ProtectedRoute>
              }
            />

            {/* Ortak Admin / Eğitmen Rotası */}
            <Route
              path="/egitmen-sinavlar"
              element={
                <ProtectedRoute allowedRoles={['ADMIN', 'INSTRUCTOR']}>
                  <ExamCenter />
                </ProtectedRoute>
              }
            />

            {/* Eğitmen Rotaları */}
            <Route
              path="/egitmen-panel/*"
              element={
                <ProtectedRoute allowedRoles={['INSTRUCTOR']}>
                  <InstructorDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/egitmen-ogrenciler"
              element={
                <ProtectedRoute allowedRoles={['INSTRUCTOR']}>
                  <InstructorStudents />
                </ProtectedRoute>
              }
            />
            <Route
              path="/egitmen-degerlendirme"
              element={
                <ProtectedRoute allowedRoles={['INSTRUCTOR']}>
                  <InstructorEvaluation />
                </ProtectedRoute>
              }
            />
            <Route
              path="/egitmen-mesajlar"
              element={
                <ProtectedRoute allowedRoles={['INSTRUCTOR']}>
                  <InstructorMessages />
                </ProtectedRoute>
              }
            />
            <Route
              path="/egitmen-materyal"
              element={
                <ProtectedRoute allowedRoles={['INSTRUCTOR']}>
                  <InstructorMaterials />
                </ProtectedRoute>
              }
            />
            <Route
              path="/egitmen-canli"
              element={
                <ProtectedRoute allowedRoles={['INSTRUCTOR']}>
                  <InstructorLiveClass />
                </ProtectedRoute>
              }
            />
            <Route
              path="/egitmen-duyurular"
              element={
                <ProtectedRoute allowedRoles={['INSTRUCTOR']}>
                  <InstructorAnnouncements />
                </ProtectedRoute>
              }
            />

            {/* Ortak Oturumlu Rota */}
            <Route
              path="/sifre-belirle"
              element={
                <ProtectedRoute allowedRoles={['ADMIN', 'INSTRUCTOR', 'STUDENT']}>
                  <ForcePasswordChange />
                </ProtectedRoute>
              }
            />

            {/* Öğrenci Rotaları */}
            <Route
              path="/ogrenci-panel"
              element={
                <ProtectedRoute allowedRoles={['STUDENT']}>
                  <StudentDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/profil"
              element={
                <ProtectedRoute allowedRoles={['STUDENT']}>
                  <StudentProfile />
                </ProtectedRoute>
              }
            />
            <Route
              path="/materyaller"
              element={
                <ProtectedRoute allowedRoles={['STUDENT']}>
                  <CourseMaterials />
                </ProtectedRoute>
              }
            />
            <Route
              path="/canli-dersler"
              element={
                <ProtectedRoute allowedRoles={['STUDENT']}>
                  <LiveClasses />
                </ProtectedRoute>
              }
            />
            <Route
              path="/sinav-sonuclari"
              element={
                <ProtectedRoute allowedRoles={['STUDENT']}>
                  <ExamResults />
                </ProtectedRoute>
              }
            />
            <Route
              path="/egitmen-gorevleri"
              element={
                <ProtectedRoute allowedRoles={['STUDENT']}>
                  <InstructorTasks />
                </ProtectedRoute>
              }
            />
            <Route
              path="/duyurular"
              element={
                <ProtectedRoute allowedRoles={['STUDENT']}>
                  <StudentAnnouncements />
                </ProtectedRoute>
              }
            />
            <Route
              path="/sertifikalar"
              element={
                <ProtectedRoute allowedRoles={['STUDENT']}>
                  <Certificates />
                </ProtectedRoute>
              }
            />
            <Route
              path="/sinav/seviye-tespit"
              element={
                <ProtectedRoute allowedRoles={['STUDENT']}>
                  <AdaptiveExam />
                </ProtectedRoute>
              }
            />
            <Route
              path="/sinav-coz/:id"
              element={
                <ProtectedRoute allowedRoles={['STUDENT']}>
                  <ExamPlayer />
                </ProtectedRoute>
              }
            />
          </Routes>
        </main>

        <Footer />
      </div>
    </SessionBootstrapGate>
  );
};

function App() {
  return (
    <AuthProvider>
      <Router>
        <AppRoutes />
      </Router>
    </AuthProvider>
  );
}

export default App;
