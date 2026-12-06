import { Link } from 'react-router-dom';
import {
  ArrowRight,
  CalendarCheck,
  CheckCircle2,
  Globe2,
  MessageSquare,
  Pill,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';

const features = [
  {
    icon: CalendarCheck,
    title: 'Work, in sync',
    desc: 'Keep bookings, projects, and follow-ups organized across your team.',
  },
  {
    icon: MessageSquare,
    title: 'Messages your people receive',
    desc: 'Coordinate WhatsApp and SMS reminders with delivery history in one workspace.',
  },
  {
    icon: Pill,
    title: 'Flexible workflows',
    desc: 'Shape records and work items around the way your organization operates.',
  },
  {
    icon: Globe2,
    title: 'Made for your community',
    desc: 'Support Somali, English, and Arabic across your workspace.',
  },
  {
    icon: ShieldCheck,
    title: 'Privacy built in',
    desc: 'Organization roles, consent records, audit history, and tenant isolation work together.',
  },
  {
    icon: CheckCircle2,
    title: 'Reliable follow-through',
    desc: 'Track message status and keep background delivery visible to your staff.',
  },
];

export function LandingPage() {
  return (
    <div className="overflow-hidden">
      <section className="relative isolate">
        <div className="surface-grid absolute inset-0 -z-10 opacity-30 [mask-image:linear-gradient(to_bottom,black,transparent_80%)]" />
        <div className="absolute -right-24 top-10 -z-10 h-80 w-80 rounded-full bg-loop-cyan/10 blur-3xl" />
        <div className="mx-auto grid max-w-7xl items-center gap-12 px-4 pb-16 pt-12 sm:px-6 sm:pb-24 sm:pt-16 lg:grid-cols-[1.1fr_.9fr] lg:px-8 lg:pt-20">
          <div className="page-enter">
            <span className="inline-flex items-center gap-2 rounded-full border border-brand-100 bg-white/80 px-3.5 py-1.5 text-xs font-bold tracking-wide text-brand-800 shadow-sm">
              <Sparkles className="h-3.5 w-3.5 text-loop-cyan" />
              A clearer way to coordinate your organization
            </span>
            <h1 className="mt-6 max-w-2xl text-4xl font-extrabold leading-[1.08] tracking-tight text-brand-950 sm:text-5xl lg:text-6xl">
              Keep your work moving <span className="bg-gradient-to-r from-brand-600 to-loop-cyan bg-clip-text text-transparent">every day.</span>
            </h1>
            <p className="mt-6 max-w-xl text-base leading-7 text-slate-600 sm:text-lg sm:leading-8">
              Loop gives organizations in every industry one workspace for records, schedules, tasks, and communication.
              Keep your team informed and the people you serve connected through WhatsApp and SMS.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link
                to="/register"
                className="group inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-brand-600 to-brand-500 px-5 py-3 text-sm font-bold text-white shadow-xl shadow-brand-600/20 transition duration-200 hover:-translate-y-0.5 hover:shadow-2xl"
              >
                Create organization workspace
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
              </Link>
              <Link
                to="/pricing"
                className="rounded-xl border border-slate-200 bg-white/90 px-5 py-3 text-sm font-semibold text-slate-700 shadow-sm transition hover:border-brand-200 hover:bg-white hover:text-brand-800"
              >
                Explore plans
              </Link>
            </div>
            <div className="mt-8 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs font-medium text-slate-500">
              <span className="inline-flex items-center gap-1.5"><CheckCircle2 className="h-4 w-4 text-emerald-500" /> 14-day trial</span>
              <span className="inline-flex items-center gap-1.5"><CheckCircle2 className="h-4 w-4 text-emerald-500" /> Local timezone support</span>
              <span className="inline-flex items-center gap-1.5"><CheckCircle2 className="h-4 w-4 text-emerald-500" /> Built for every team</span>
            </div>
          </div>

          <div className="float-soft relative mx-auto w-full max-w-[440px]">
            <div className="absolute -inset-5 rounded-[2.5rem] bg-gradient-to-br from-brand-200/60 via-white/30 to-loop-cyan/30 blur-2xl" />
            <div className="relative rounded-[2rem] border border-white/80 bg-white/75 p-3 shadow-[0_30px_90px_-35px_rgba(11,33,79,0.38)] backdrop-blur-xl sm:p-4">
              <div className="overflow-hidden rounded-[1.5rem] border border-slate-100 bg-white">
                <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3.5 sm:px-5">
                  <div className="flex items-center gap-3">
                    <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-50 text-brand-700"><CalendarCheck className="h-4 w-4" /></span>
                    <div><p className="text-sm font-bold text-brand-950">Today at your organization</p><p className="text-[11px] text-slate-500">A clear view of what’s next</p></div>
                  </div>
                  <span className="flex h-2.5 w-2.5 rounded-full bg-emerald-400 ring-4 ring-emerald-50" />
                </div>
                <div className="grid grid-cols-2 gap-3 p-4 sm:gap-4 sm:p-5">
                  <div className="rounded-2xl bg-gradient-to-br from-brand-50 to-white p-4 ring-1 ring-brand-100">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-brand-700">Appointments</p>
                    <p className="mt-2 text-3xl font-extrabold tracking-tight text-brand-950">24</p>
                    <p className="mt-1 text-xs text-slate-500">6 still to come</p>
                  </div>
                  <div className="rounded-2xl bg-gradient-to-br from-cyan-50 to-white p-4 ring-1 ring-cyan-100">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-cyan-800">Follow-ups</p>
                    <p className="mt-2 text-3xl font-extrabold tracking-tight text-brand-950">08</p>
                    <p className="mt-1 text-xs text-slate-500">Ready for your team</p>
                  </div>
                </div>
                <div className="space-y-2.5 px-4 pb-4 sm:px-5 sm:pb-5">
                  {[
                    ['09:30', 'Appointment confirmed', 'WhatsApp'],
                    ['11:00', 'Customer check-in', 'SMS'],
                    ['13:15', 'Work item due', 'Needs review'],
                  ].map(([time, label, channel], index) => (
                    <div key={label} className="flex items-center gap-3 rounded-xl border border-slate-100 bg-white px-3 py-2.5 transition hover:border-brand-100 hover:bg-brand-50/40">
                      <span className="w-11 text-[11px] font-bold tabular-nums text-slate-400">{time}</span>
                      <span className={`h-2 w-2 rounded-full ${index === 2 ? 'bg-amber-400' : 'bg-loop-cyan'}`} />
                      <span className="min-w-0 flex-1 truncate text-xs font-semibold text-slate-700">{label}</span>
                      <span className="hidden rounded-full bg-slate-100 px-2 py-1 text-[10px] font-semibold text-slate-500 sm:inline-flex">{channel}</span>
                    </div>
                  ))}
                </div>
              </div>
              <div className="absolute -left-5 bottom-10 hidden items-center gap-3 rounded-2xl border border-white/80 bg-white/95 p-3 shadow-xl shadow-brand-950/10 sm:flex">
                <img src="/logoloop.jpg" alt="Loop Technologies" className="h-12 w-12 rounded-xl object-contain" />
                <div><p className="text-xs font-extrabold text-brand-950">Connect. Automate. Grow.</p><p className="mt-0.5 text-[10px] text-slate-500">Loop Technologies</p></div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-4 pb-20 sm:px-6 lg:px-8">
        <div className="mb-8 max-w-2xl">
          <p className="text-xs font-extrabold uppercase tracking-[0.18em] text-brand-600">One connected workflow</p>
          <h2 className="mt-3 text-2xl font-extrabold tracking-tight text-brand-950 sm:text-3xl">Everything between visits, in one place.</h2>
          <p className="mt-3 text-sm leading-6 text-slate-600 sm:text-base">Give your team a dependable rhythm for follow-up without adding another complicated system.</p>
        </div>
        <div className="stagger-children grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {features.map(({ icon: Icon, title, desc }) => (
            <article key={title} className="group rounded-2xl border border-white/90 bg-white/85 p-5 shadow-[0_10px_35px_-20px_rgba(15,35,70,0.2)] ring-1 ring-slate-900/[0.035] transition duration-300 hover:-translate-y-1 hover:border-brand-100 hover:shadow-xl hover:shadow-brand-950/[0.08] sm:p-6">
              <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-50 to-cyan-50 text-brand-700 ring-1 ring-brand-100 transition duration-300 group-hover:scale-105 group-hover:from-brand-600 group-hover:to-brand-500 group-hover:text-white">
                <Icon className="h-5 w-5" />
              </span>
              <h3 className="mt-4 text-base font-bold text-brand-950">{title}</h3>
              <p className="mt-2 text-sm leading-6 text-slate-600">{desc}</p>
            </article>
          ))}
        </div>
      </section>
    </div>
  );
}
