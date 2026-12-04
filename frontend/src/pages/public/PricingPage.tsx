import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { Check } from 'lucide-react';
import { apiRequest } from '@/services/apiClient';
import { Card, ErrorAlert, LoadingState } from '@/components/ui';
import type { SubscriptionPlan } from '@/types/api';

export function PricingPage() {
  const { data: plans, isLoading, error } = useQuery({
    queryKey: ['public-plans'],
    queryFn: () => apiRequest<SubscriptionPlan[]>('/subscriptions/plans'),
  });

  return (
    <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
      <div className="text-center">
        <h1 className="text-3xl font-bold text-slate-900 sm:text-4xl">Simple, clinic-ready pricing</h1>
        <p className="mt-2 text-slate-600">
          Every plan starts with a 14-day trial. Upgrade as your patient volume grows.
        </p>
      </div>

      {isLoading && <LoadingState message="Loading pricing plans..." />}
      {error && <div className="mt-6"><ErrorAlert message={(error as Error).message} /></div>}

      {plans && (
        <div className="mt-12 grid gap-6 md:grid-cols-3">
          {plans.map((plan) => (
            <Card key={plan.id} className="flex flex-col justify-between p-6">
              <div>
                <h2 className="text-lg font-semibold text-slate-900">{plan.name}</h2>
                <p className="mt-1 text-sm text-slate-500">{plan.description}</p>
                <div className="mt-5 flex items-baseline gap-1">
                  <span className="text-3xl font-bold text-slate-900">
                    ${(plan.monthly_price_cents / 100).toFixed(0)}
                  </span>
                  <span className="text-sm text-slate-500">/ month</span>
                </div>
                <ul className="mt-6 space-y-2.5 text-sm text-slate-600">
                  <li className="flex items-center gap-2">
                    <Check className="h-4 w-4 text-brand-600" />
                    Up to {plan.max_patients.toLocaleString()} patients
                  </li>
                  <li className="flex items-center gap-2">
                    <Check className="h-4 w-4 text-brand-600" />
                    Up to {plan.max_staff} staff members
                  </li>
                  <li className="flex items-center gap-2">
                    <Check className="h-4 w-4 text-brand-600" />
                    {plan.max_monthly_notifications.toLocaleString()} monthly reminders
                  </li>
                  <li className="flex items-center gap-2">
                    <Check className="h-4 w-4 text-brand-600" />
                    WhatsApp Cloud API & SMS routing
                  </li>
                </ul>
              </div>
              <Link
                to="/register"
                className="mt-8 block rounded-lg bg-brand-600 px-4 py-2.5 text-center text-sm font-semibold text-white hover:bg-brand-700"
              >
                Start Free Trial
              </Link>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
