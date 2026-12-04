import { Link } from 'react-router-dom';
import { CalendarCheck, CheckCircle2, Globe2, MessageSquare, Pill, ShieldCheck } from 'lucide-react';

export function LandingPage() {
  const features = [
    {
      icon: CalendarCheck,
      title: 'Staff-Controlled Scheduling',
      desc: 'Clinics register patients, manage appointments, and track follow-ups across multiple locations.',
    },
    {
      icon: MessageSquare,
      title: 'Per-Tenant WhatsApp Cloud API',
      desc: 'Each hospital or clinic connects its own WhatsApp Business Account with encrypted tokens.',
    },
    {
      icon: Pill,
      title: 'Multi-Dose Medication Reminders',
      desc: 'Schedule 08:00, 14:00, and 20:00 reminders with explicit clinic timezone & DST accuracy.',
    },
    {
      icon: Globe2,
      title: 'Somali, English & Arabic',
      desc: 'Built-in patient language preferences with previewable multi-language reminder templates.',
    },
    {
      icon: ShieldCheck,
      title: 'Strict Tenant Isolation',
      desc: 'Organization-scoped RBAC, audit logs, consent tracking, and PostgreSQL Row-Level Security.',
    },
    {
      icon: CheckCircle2,
      title: 'Durable Outbox Delivery',
      desc: 'Idempotent Celery background delivery with exponential backoff and real delivery status webhooks.',
    },
  ];

  return (
    <div>
      <section className="bg-gradient-to-b from-brand-50 to-white py-20">
        <div className="mx-auto max-w-5xl px-4 text-center sm:px-6">
          <span className="inline-flex items-center rounded-full bg-brand-100 px-3 py-1 text-xs font-semibold text-brand-700">
            Multi-Tenant Healthcare Follow-Up SaaS
          </span>
          <h1 className="mt-4 text-4xl font-extrabold tracking-tight text-slate-900 sm:text-5xl">
            Never miss a patient follow-up or medication reminder.
          </h1>
          <p className="mx-auto mt-4 max-w-2xl text-lg text-slate-600">
            Loop by Loop Technologies helps hospitals, dental clinics, and medical centers automate appointment
            confirmations, follow-up reminders, and daily medication alerts via WhatsApp and SMS.
          </p>
          <div className="mt-8 flex flex-wrap justify-center gap-4">
            <Link
              to="/register"
              className="rounded-lg bg-brand-600 px-6 py-3 text-sm font-semibold text-white shadow hover:bg-brand-700"
            >
              Register Your Clinic
            </Link>
            <Link
              to="/pricing"
              className="rounded-lg border border-slate-300 bg-white px-6 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              View Pricing
            </Link>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {features.map((f) => {
            const Icon = f.icon;
            return (
              <div key={f.title} className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
                  <Icon className="h-5 w-5" />
                </div>
                <h2 className="mt-4 text-base font-semibold text-slate-900">{f.title}</h2>
                <p className="mt-2 text-sm text-slate-600">{f.desc}</p>
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
