import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, CheckCircle2 } from 'lucide-react';
import { z } from 'zod';
import { useAuth } from '@/app/AuthContext';
import { BrandLogo } from '@/components/BrandLogo';
import { Button, Card, ErrorAlert, Input, Select } from '@/components/ui';
import { apiRequest } from '@/services/apiClient';
import type { AuthTokenResponse } from '@/types/api';

const registerSchema = z.object({
  full_name: z.string().min(2, 'Full name is required'),
  email: z.string().email('Valid email required'),
  password: z.string().min(8, 'Password must be at least 8 characters'),
  phone: z.string().optional(),
  organization_name: z.string().min(2, 'Organization name is required'),
  industry: z.string().min(2, 'Industry is required').max(80),
  timezone: z.string().min(2),
  default_language: z.enum(['en', 'so', 'ar']),
  country: z.string().min(2).max(64),
});

type RegisterForm = z.infer<typeof registerSchema>;

export function RegisterPage() {
  const { applyAuthTokens } = useAuth();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<RegisterForm>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      industry: '',
      timezone: 'Africa/Mogadishu',
      default_language: 'en',
      country: 'SO',
    },
  });

  const onSubmit = async (values: RegisterForm) => {
    setServerError(null);
    try {
      const auth = await apiRequest<AuthTokenResponse>('/auth/register', {
        method: 'POST',
        body: JSON.stringify(values),
      });
      await applyAuthTokens(auth);
      navigate('/dashboard');
    } catch (err) {
      setServerError((err as Error).message);
    }
  };

  return (
    <div className="mx-auto grid max-w-7xl items-start gap-8 px-4 py-8 sm:px-6 lg:grid-cols-[.75fr_1.25fr] lg:items-center lg:gap-14 lg:px-8 lg:py-12">
      <section className="hidden lg:block">
        <BrandLogo size="lg" className="h-28 w-28 rounded-[1.75rem] shadow-lg" />
        <p className="mt-8 text-xs font-extrabold uppercase tracking-[0.2em] text-brand-600">Start with a better rhythm</p>
        <h1 className="mt-3 text-4xl font-extrabold leading-tight tracking-tight text-brand-950 xl:text-5xl">Bring your organization’s work into focus.</h1>
        <p className="mt-5 text-base leading-7 text-slate-600">Create a workspace for your organization and give your team one place to coordinate what comes next.</p>
        <ul className="mt-8 space-y-3 text-sm font-medium text-slate-600">
          {['Flexible records and workflows', 'Somali, English, and Arabic preferences', 'Team roles and organization-level access'].map((item) => (
            <li key={item} className="flex items-center gap-2.5"><CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-500" />{item}</li>
          ))}
        </ul>
      </section>

      <Card className="mx-auto w-full max-w-3xl p-5 sm:p-8">
        <div className="mb-5 flex items-center gap-3 lg:hidden">
          <BrandLogo size="sm" />
          <div><p className="font-extrabold text-brand-950">Loop</p><p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500">Technologies</p></div>
        </div>
        <span className="inline-flex rounded-full bg-brand-50 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-brand-700 ring-1 ring-brand-100">14-day free trial</span>
        <h2 className="mt-3 text-2xl font-extrabold tracking-tight text-brand-950">Create your organization workspace</h2>
        <p className="mt-1.5 text-sm leading-6 text-slate-500">Set up your organization and owner account.</p>

        {serverError && <div className="mt-5"><ErrorAlert message={serverError} /></div>}

        <form onSubmit={handleSubmit(onSubmit)} className="mt-6 grid gap-x-4 gap-y-4 sm:grid-cols-2">
          <Input label="Your full name" autoComplete="name" {...register('full_name')} error={errors.full_name?.message} />
          <Input label="Work email" type="email" autoComplete="email" {...register('email')} error={errors.email?.message} />
          <Input label="Password" type="password" autoComplete="new-password" {...register('password')} error={errors.password?.message} />
          <Input label="Phone (optional)" type="tel" placeholder="+country code and number" {...register('phone')} />
          <div className="sm:col-span-2">
            <Input label="Organization name" {...register('organization_name')} error={errors.organization_name?.message} />
          </div>
          <Input label="Industry or sector" placeholder="e.g. healthcare, education, retail, logistics" {...register('industry')} error={errors.industry?.message} />
          <Select label="Reminder language" {...register('default_language')}>
            <option value="en">English</option>
            <option value="so">Somali (Af-Soomaali)</option>
            <option value="ar">Arabic (العربية)</option>
          </Select>
          <Input label="Timezone (IANA)" {...register('timezone')} error={errors.timezone?.message} />
          <Input label="Country code" maxLength={64} {...register('country')} error={errors.country?.message} />

          <div className="pt-1 sm:col-span-2">
            <Button type="submit" className="w-full" loading={isSubmitting}>
              Create workspace <ArrowRight className="h-4 w-4" />
            </Button>
          </div>
        </form>

        <p className="mt-5 border-t border-slate-100 pt-5 text-center text-sm text-slate-600">
          Already registered? <Link to="/login" className="font-bold text-brand-700 hover:text-brand-500">Sign in</Link>
        </p>
      </Card>
    </div>
  );
}
