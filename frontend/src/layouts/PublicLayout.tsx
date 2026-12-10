import { Link, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from '@/app/AuthContext';
import { BrandLogo } from '@/components/BrandLogo';

export function PublicLayout() {
  const { isAuthenticated } = useAuth();
  const { pathname } = useLocation();

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-30 border-b border-white/70 bg-white/85 shadow-sm shadow-slate-900/[0.03] backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-2.5 sm:px-6 lg:px-8">
          <Link
            to="/"
            className="group flex items-center gap-3 rounded-xl focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500"
          >
            <BrandLogo size="sm" className="transition duration-300 group-hover:scale-[1.04]" />
            <span className="leading-tight">
              <span className="block text-base font-extrabold tracking-tight text-brand-950">Loop</span>
              <span className="block text-[10px] font-semibold uppercase tracking-[0.2em] text-slate-500">
                Technologies
              </span>
            </span>
          </Link>

          <nav aria-label="Main navigation" className="flex items-center gap-2 text-sm font-medium sm:gap-4">
            <Link
              to="/pricing"
              className="hidden rounded-lg px-3 py-2 text-slate-600 transition hover:bg-brand-50 hover:text-brand-800 sm:inline-flex"
            >
              Pricing
            </Link>
            {isAuthenticated ? (
              <Link
                to="/dashboard"
                className="inline-flex items-center rounded-xl bg-gradient-to-r from-brand-600 to-brand-500 px-3.5 py-2.5 text-xs font-semibold text-white shadow-lg shadow-brand-600/20 transition duration-200 hover:-translate-y-0.5 hover:shadow-xl sm:px-4 sm:text-sm"
              >
                Open Dashboard
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="rounded-lg px-2.5 py-2 text-slate-600 transition hover:bg-slate-100 hover:text-brand-900 sm:px-3"
                >
                  Sign in
                </Link>
                <Link
                  to="/register"
                  className="inline-flex items-center rounded-xl bg-gradient-to-r from-brand-600 to-brand-500 px-3.5 py-2.5 text-xs font-semibold text-white shadow-lg shadow-brand-600/20 transition duration-200 hover:-translate-y-0.5 hover:shadow-xl sm:px-4 sm:text-sm"
                >
                  <span className="hidden sm:inline">Start Free Trial</span>
                  <span className="sm:hidden">Get started</span>
                </Link>
              </>
            )}
          </nav>
        </div>
      </header>

      <main key={pathname} className="page-enter flex-1">
        <Outlet />
      </main>

      <footer className="mt-12 border-t border-white/70 bg-white/70 px-4 py-7 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-xs font-medium text-slate-600">Loop Technologies <span className="mx-1 text-loop-cyan">·</span> Connect. Automate. Grow.</p>
            <p className="mt-1 text-[11px] text-slate-400">One workspace for every organization</p>
          </div>
          <nav aria-label="Legal and company information" className="flex flex-wrap gap-x-4 gap-y-2 text-xs font-semibold">
            <Link className="text-slate-600 underline-offset-4 hover:text-brand-800 hover:underline" to="/privacy-policy">Privacy Policy</Link>
            <Link className="text-slate-600 underline-offset-4 hover:text-brand-800 hover:underline" to="/terms">Terms of Service</Link>
            <Link className="text-slate-600 underline-offset-4 hover:text-brand-800 hover:underline" to="/data-deletion">Data Deletion</Link>
            <Link className="text-slate-600 underline-offset-4 hover:text-brand-800 hover:underline" to="/about">About</Link>
            <Link className="text-slate-600 underline-offset-4 hover:text-brand-800 hover:underline" to="/contact">Contact</Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}
