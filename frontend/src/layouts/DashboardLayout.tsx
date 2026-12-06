import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Bell,
  Building2,
  Calendar,
  CalendarDays,
  Clock,
  CreditCard,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  Pill,
  Settings,
  Shield,
  Smartphone,
  Users,
  UserCheck,
  X,
} from 'lucide-react';
import { useAuth } from '@/app/AuthContext';
import { BrandLogo } from '@/components/BrandLogo';
import { apiRequest } from '@/services/apiClient';
import type { Organization } from '@/types/api';

interface NavItem {
  to: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  permission?: string;
  healthcare?: boolean;
}

const ORG_NAV: NavItem[] = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/workspace/records', label: 'Records', icon: Users, permission: 'workspace:read' },
  { to: '/workspace/work-items', label: 'Work items', icon: Activity, permission: 'workspace:read' },
  { to: '/patients', label: 'Patients', icon: Users, permission: 'patient:read', healthcare: true },
  { to: '/appointments', label: 'Appointments', icon: Calendar, permission: 'appointment:read', healthcare: true },
  { to: '/calendar', label: 'Calendar', icon: CalendarDays, permission: 'appointment:read', healthcare: true },
  { to: '/follow-ups', label: 'Follow-ups', icon: Clock, permission: 'appointment:read', healthcare: true },
  { to: '/medications', label: 'Medications', icon: Pill, permission: 'medication:read', healthcare: true },
  { to: '/notifications', label: 'Notifications', icon: Bell, permission: 'notification:read' },
  { to: '/integrations/whatsapp', label: 'WhatsApp', icon: MessageSquare, permission: 'integration:read' },
  { to: '/integrations/sms', label: 'SMS Settings', icon: Smartphone, permission: 'integration:read' },
  { to: '/staff', label: 'Staff', icon: UserCheck, permission: 'staff:read' },
  { to: '/reports', label: 'Reports', icon: BarChart3, permission: 'report:read' },
  { to: '/subscription', label: 'Subscription', icon: CreditCard, permission: 'subscription:read' },
  { to: '/settings', label: 'Org Settings', icon: Settings, permission: 'org:read' },
];

const ADMIN_NAV: NavItem[] = [
  { to: '/admin/organizations', label: 'Organizations', icon: Building2 },
  { to: '/admin/users', label: 'Platform Users', icon: Shield },
  { to: '/admin/subscriptions', label: 'Subscriptions', icon: CreditCard },
  { to: '/admin/health', label: 'System Health', icon: Activity },
];

export function DashboardLayout() {
  const { me, hasPermission, switchOrganization, logout } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const activeOrganizationId = me?.active_organization_id;
  const organization = useQuery({
    queryKey: ['organization', activeOrganizationId],
    queryFn: () => apiRequest<Organization>('/organizations/current'),
    enabled: Boolean(activeOrganizationId),
  });

  const healthcareEnabled = organization.data?.workspace_profile?.modules?.includes('healthcare') ?? false;
  const visibleOrgNav = ORG_NAV.filter((item) => (!item.healthcare || healthcareEnabled) && (!item.permission || hasPermission(item.permission)));

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const renderLinks = (items: NavItem[]) =>
    items.map((item) => {
      const Icon = item.icon;
      return (
        <NavLink
          key={item.to}
          to={item.to}
          onClick={() => setSidebarOpen(false)}
          className={({ isActive }) =>
              `group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition duration-200 ${
              isActive
                ? 'bg-white text-brand-900 shadow-lg shadow-black/10'
                : 'text-blue-100/75 hover:bg-white/10 hover:text-white'
            }`
          }
        >
          <Icon className="h-4 w-4 shrink-0" />
          <span>{item.label}</span>
        </NavLink>
      );
    });

  return (
    <div className="flex min-h-screen bg-[#f4f8fd]">
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col border-r border-brand-950/80 bg-gradient-to-b from-brand-950 via-brand-900 to-[#0d326b] text-white shadow-2xl shadow-brand-950/15 transition-transform duration-300 lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between border-b border-white/10 px-4 py-4">
          <Link to="/dashboard" className="group flex items-center gap-3 rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-loop-cyan">
            <BrandLogo size="sm" className="transition duration-300 group-hover:scale-[1.04]" />
            <span className="leading-tight">
              <span className="block text-base font-extrabold tracking-tight text-white">Loop</span>
              <span className="block text-[10px] font-semibold uppercase tracking-[0.18em] text-blue-200/75">Technologies</span>
            </span>
          </Link>
          <button
            type="button"
            className="rounded-lg p-1 text-blue-100 transition hover:bg-white/10 hover:text-white lg:hidden"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {me && me.memberships.length > 0 && (
          <div className="border-b border-white/10 p-4">
            <label htmlFor="org-switcher" className="block text-[10px] font-bold uppercase tracking-[0.16em] text-blue-200/70">
              Organization
            </label>
            <select
              id="org-switcher"
              value={me.active_organization_id || ''}
              onChange={(e) => void switchOrganization(e.target.value)}
              className="mt-2 w-full rounded-xl border border-white/15 bg-white/10 px-3 py-2.5 text-xs font-semibold text-white outline-none transition focus:border-loop-cyan focus:ring-2 focus:ring-loop-cyan/30 [&>option]:text-slate-900"
            >
              {me.memberships.map((m) => (
                <option key={m.organization_id} value={m.organization_id}>
                  {m.organization_name} ({m.role})
                </option>
              ))}
            </select>
          </div>
        )}

        <nav aria-label="Workspace navigation" className="flex-1 space-y-1 overflow-y-auto p-3">
          {renderLinks(visibleOrgNav)}

          {me?.user.is_superadmin && (
            <div className="mt-4 border-t border-white/10 pt-4">
              <p className="px-3 pb-2 text-[10px] font-bold uppercase tracking-[0.16em] text-blue-200/65">
                Platform Admin
              </p>
              <div className="space-y-1">{renderLinks(ADMIN_NAV)}</div>
            </div>
          )}
        </nav>

        <div className="border-t border-white/10 p-4">
          <div className="mb-3 rounded-xl bg-white/[0.07] px-3 py-2.5">
            <p className="truncate text-sm font-semibold text-white">{me?.user.full_name}</p>
            <p className="truncate text-xs text-blue-100/60">{me?.user.email}</p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="flex w-full items-center gap-2 rounded-xl px-3 py-2.5 text-sm font-medium text-blue-100/75 transition hover:bg-rose-400/15 hover:text-white"
          >
            <LogOut className="h-4 w-4" />
            <span>Sign out</span>
          </button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-white/80 bg-white/85 px-4 py-2.5 shadow-sm backdrop-blur-xl lg:hidden">
          <button
            type="button"
            onClick={() => setSidebarOpen(true)}
            className="rounded-xl p-2 text-brand-800 transition hover:bg-brand-50"
            aria-label="Open navigation"
            aria-expanded={sidebarOpen}
          >
            <Menu className="h-5 w-5" />
          </button>
          <span className="flex items-center gap-2 font-semibold text-brand-950"><BrandLogo size="sm" className="rounded-lg" /><span>Loop</span></span>
          <span className="w-11" />
        </header>

        <main className="flex-1 px-4 py-6 sm:px-6 sm:py-8 lg:px-9 lg:py-9">
          <div key={pathname} className="page-enter mx-auto max-w-7xl">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
