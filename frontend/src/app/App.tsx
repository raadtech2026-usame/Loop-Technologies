import { Navigate, Route, Routes } from 'react-router-dom';
import { useAuth } from '@/app/AuthContext';
import { DashboardLayout } from '@/layouts/DashboardLayout';
import { PublicLayout } from '@/layouts/PublicLayout';
import { AuthPage, EntityPage, ManagementPage, PatientDetailPage } from '@/pages/Pages';
import { LandingPage } from '@/pages/public/LandingPage';
import { PricingPage } from '@/pages/public/PricingPage';
import { LoginPage } from '@/pages/public/LoginPage';
import { RegisterPage } from '@/pages/public/RegisterPage';
import { ForgotPasswordPage } from '@/pages/public/ForgotPasswordPage';
import { AboutPage, ContactPage, DataDeletionPage, PrivacyPolicyPage, TermsPage } from '@/pages/public/LegalPages';
import { LoadingState } from '@/components/ui';
import { WorkspaceDashboardPage, WorkspaceRecordsPage, WorkspaceWorkItemsPage } from '@/pages/WorkspacePages';
import { WhatsAppOAuthCallbackPage } from '@/pages/WhatsAppIntegrationPage';

function RequireAuth() {
  const { isAuthenticated, isLoading } = useAuth();
  if (isLoading) return <LoadingState message="Loading your workspace…" />;
  return isAuthenticated ? <DashboardLayout /> : <Navigate to="/login" replace />;
}

export function App() {
  const { isAuthenticated } = useAuth();
  return <Routes>
    <Route element={<PublicLayout />}>
      <Route path="/" element={<LandingPage />} />
      <Route path="/pricing" element={<PricingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<AuthPage mode="reset" />} />
      <Route path="/privacy-policy" element={<PrivacyPolicyPage />} />
      <Route path="/terms" element={<TermsPage />} />
      <Route path="/data-deletion" element={<DataDeletionPage />} />
      <Route path="/about" element={<AboutPage />} />
      <Route path="/contact" element={<ContactPage />} />
    </Route>
    <Route element={<RequireAuth />}>
      <Route path="/integrations/whatsapp/callback" element={<WhatsAppOAuthCallbackPage />} />
      <Route path="/dashboard" element={<WorkspaceDashboardPage />} />
      <Route path="/workspace/records" element={<WorkspaceRecordsPage />} />
      <Route path="/workspace/work-items" element={<WorkspaceWorkItemsPage />} />
      <Route path="/patients" element={<EntityPage kind="patients" />} />
      <Route path="/patients/:patientId" element={<PatientDetailPage />} />
      <Route path="/appointments" element={<EntityPage kind="appointments" />} />
      <Route path="/calendar" element={<EntityPage kind="calendar" />} />
      <Route path="/follow-ups" element={<EntityPage kind="followups" />} />
      <Route path="/medications" element={<EntityPage kind="medications" />} />
      <Route path="/notifications" element={<EntityPage kind="notifications" />} />
      <Route path="/integrations/sms" element={<EntityPage kind="sms" />} />
      <Route path="/integrations/whatsapp" element={<ManagementPage kind="whatsapp" title="WhatsApp integration" description="Connect this organization's WhatsApp Business account." />} />
      <Route path="/staff" element={<ManagementPage kind="staff" title="Team" description="Manage organization membership and invite team members." />} />
      <Route path="/reports" element={<ManagementPage kind="reports" title="Reports" description="Review organization activity and message delivery." />} />
      <Route path="/subscription" element={<ManagementPage kind="subscription" title="Subscription" description="Plan and usage details for this organization." />} />
      <Route path="/settings" element={<ManagementPage kind="settings" title="Organization settings" description="Organization profile, industry, and workspace preferences." />} />
      <Route path="/admin/*" element={<ManagementPage kind="admin" title="Platform administration" description="Platform-wide service health and SaaS metrics." />} />
    </Route>
    <Route path="*" element={<Navigate to={isAuthenticated ? '/dashboard' : '/'} replace />} />
  </Routes>;
}
