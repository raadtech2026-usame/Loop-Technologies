import { useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Bell,
  Building2,
  Calendar,
  CalendarDays,
  Clock,
  CreditCard,
  HeartPulse,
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

interface NavItem {
  to: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  permission?: string;
}

const ORG_NAV: NavItem[] = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/patients', label: 'Patients', icon: Users, permission: 'patient:read' },
  { to: '/appointments', label: 'Appointments', icon: Calendar, permission: 'appointment:read' },
  { to: '/calendar', label: 'Calendar', icon: CalendarDays, permission: 'appointment:read' },
  { to: '/follow-ups', label: 'Follow-ups', icon: Clock, permission: 'appointment:read' },
  { to: '/medications', label: 'Medications', icon: Pill, permission: 'medication:read' },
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

  const visibleOrgNav = ORG_NAV.filter((item) => !item.permission || hasPermission(item.permission));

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
            `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${
              isActive
                ? 'bg-brand-50 text-brand-700'
                : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
            }`
          }
        >
          <Icon className="h-4 w-4 shrink-0" />
          <span>{item.label}</span>
        </NavLink>
      );
    });

  return (
    <div className="flex min-h-screen bg-slate-50">
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-slate-200 bg-white transition-transform lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between border-b border-slate-200 px-4 py-4">
          <Link to="/dashboard" className="flex items-center gap-2 font-bold text-slate-900">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 text-white">
              <HeartPulse className="h-4 w-4" />
            </span>
            <span>Loop</span>
          </Link>
          <button
            type="button"
            className="rounded-lg p-1 text-slate-500 lg:hidden"
            onClick={() => setSidebarOpen(false)}
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {me && me.memberships.length > 0 && (
          <div className="border-b border-slate-100 p-3">
            <label htmlFor="org-switcher" className="block text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Organization
            </label>
            <select
              id="org-switcher"
              value={me.active_organization_id || ''}
              onChange={(e) => void switchOrganization(e.target.value)}
              className="mt-1 w-full rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-800"
            >
              {me.memberships.map((m) => (
                <option key={m.organization_id} value={m.organization_id}>
                  {m.organization_name} ({m.role})
                </option>
              ))}
            </select>
          </div>
        )}

        <nav className="flex-1 space-y-1 overflow-y-auto p-3">
          {renderLinks(visibleOrgNav)}

          {me?.user.is_superadmin && (
            <div className="pt-4">
              <p className="px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Platform Admin
              </p>
              <div className="space-y-1">{renderLinks(ADMIN_NAV)}</div>
            </div>
          )}
        </nav>

        <div className="border-t border-slate-200 p-3">
          <div className="mb-2 px-2">
            <p className="truncate text-sm font-medium text-slate-900">{me?.user.full_name}</p>
            <p className="truncate text-xs text-slate-500">{me?.user.email}</p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-slate-600 hover:bg-red-50 hover:text-red-700"
          >
            <LogOut className="h-4 w-4" />
            <span>Sign out</span>
          </button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 lg:hidden">
          <button
            type="button"
            onClick={() => setSidebarOpen(true)}
            className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100"
            aria-label="Open navigation"
          >
            <Menu className="h-5 w-5" />
          </button>
          <span className="font-semibold text-slate-900">Loop</span>
          <div className="w-8" />
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8">
          <div className="mx-auto max-w-7xl">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
