import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { ArrowRight, Check, Sparkles } from 'lucide-react';
import { apiRequest } from '@/services/apiClient';
import { Badge, Card, ErrorAlert, LoadingState } from '@/components/ui';
import type { SubscriptionPlan } from '@/types/api';

export function PricingPage() {
  const { data: plans, isLoading, error } = useQuery({
    queryKey: ['public-plans'],
    queryFn: () => apiRequest<SubscriptionPlan[]>('/subscriptions/plans'),
  });

  return (
    <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8 lg:py-16">
      <div className="mx-auto max-w-3xl text-center">
        <Badge tone="teal"><Sparkles className="mr-1.5 h-3.5 w-3.5" />Straightforward workspace plans</Badge>
        <h1 className="mt-5 text-3xl font-extrabold tracking-tight text-brand-950 sm:text-5xl">A plan that grows with your organization.</h1>
        <p className="mx-auto mt-4 max-w-2xl text-sm leading-6 text-slate-600 sm:text-base sm:leading-7">
          Start with a 14-day trial. Choose the capacity that fits your team, then grow when you’re ready.
        </p>
      </div>

      {isLoading && <LoadingState message="Loading plans..." />}
      {error && <div className="mx-auto mt-8 max-w-2xl"><ErrorAlert message={(error as Error).message} /></div>}

      {plans && (
        <div className="stagger-children mx-auto mt-10 grid max-w-6xl gap-5 md:grid-cols-2 xl:grid-cols-3">
          {plans.map((plan, index) => (
            <Card key={plan.id} className={`relative flex flex-col overflow-hidden p-6 sm:p-7 ${index === 1 ? 'border-brand-200 shadow-xl shadow-brand-950/10 ring-2 ring-brand-500/15' : ''}`}>
              {index === 1 && <span className="absolute right-4 top-4 rounded-full bg-gradient-to-r from-brand-600 to-loop-cyan px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-white">Popular</span>}
              <div>
                <p className="text-xs font-bold uppercase tracking-[0.16em] text-brand-600">{plan.code}</p>
                <h2 className="mt-2 text-xl font-extrabold tracking-tight text-brand-950">{plan.name}</h2>
                <p className="mt-2 min-h-10 text-sm leading-6 text-slate-500">{plan.description}</p>
                <div className="mt-6 flex items-baseline gap-1.5">
                  <span className="text-4xl font-extrabold tracking-tight text-brand-950">${(plan.monthly_price_cents / 100).toFixed(0)}</span>
                  <span className="text-sm font-medium text-slate-500">/ month</span>
                </div>
                <p className="mt-1 text-xs text-slate-400">Billed monthly · {plan.currency}</p>
                <div className="my-6 h-px bg-gradient-to-r from-brand-100 via-slate-100 to-transparent" />
                <ul className="space-y-3 text-sm text-slate-600">
                  <li className="flex items-start gap-2.5"><Check className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" /><span>Records and work items for your team</span></li>
                  <li className="flex items-start gap-2.5"><Check className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" /><span>Up to <strong className="text-brand-950">{plan.max_staff}</strong> staff members</span></li>
                  <li className="flex items-start gap-2.5"><Check className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" /><span><strong className="text-brand-950">{plan.max_monthly_notifications.toLocaleString()}</strong> monthly reminders</span></li>
                  <li className="flex items-start gap-2.5"><Check className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" /><span>WhatsApp and SMS routing</span></li>
                </ul>
              </div>
              <Link to="/register" className="mt-8 inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-brand-600 to-brand-500 px-4 py-3 text-sm font-bold text-white shadow-lg shadow-brand-600/15 transition hover:-translate-y-0.5 hover:shadow-xl">
                Start free trial <ArrowRight className="h-4 w-4" />
              </Link>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
