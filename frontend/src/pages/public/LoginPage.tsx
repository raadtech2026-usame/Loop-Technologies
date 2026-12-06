import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, ShieldCheck } from 'lucide-react';
import { z } from 'zod';
import { useAuth } from '@/app/AuthContext';
import { BrandLogo } from '@/components/BrandLogo';
import { Button, Card, ErrorAlert, Input } from '@/components/ui';
import { apiRequest } from '@/services/apiClient';
import type { AuthTokenResponse } from '@/types/api';

const loginSchema = z.object({
  email: z.string().email('Enter a valid email address'),
  password: z.string().min(1, 'Password is required'),
});

type LoginForm = z.infer<typeof loginSchema>;

export function LoginPage() {
  const { applyAuthTokens } = useAuth();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
  });

  const onSubmit = async (values: LoginForm) => {
    setServerError(null);
    try {
      const auth = await apiRequest<AuthTokenResponse>('/auth/login', {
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
    <div className="mx-auto grid min-h-[72vh] max-w-6xl items-center gap-8 px-4 py-10 sm:px-6 lg:grid-cols-[1fr_.85fr] lg:gap-16 lg:px-8 lg:py-14">
      <section className="hidden lg:block">
        <BrandLogo size="lg" className="h-28 w-28 rounded-[1.75rem] shadow-lg" />
        <p className="mt-8 text-xs font-extrabold uppercase tracking-[0.2em] text-brand-600">Welcome back</p>
        <h1 className="mt-3 max-w-xl text-4xl font-extrabold leading-tight tracking-tight text-brand-950 xl:text-5xl">
          Care coordination, right where you left it.
        </h1>
        <p className="mt-5 max-w-lg text-base leading-7 text-slate-600">
          Sign in to see your organization’s records, workflows, and communication in one calm workspace.
        </p>
        <div className="mt-8 flex items-center gap-3 rounded-2xl border border-white/80 bg-white/75 p-4 shadow-sm backdrop-blur">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600"><ShieldCheck className="h-5 w-5" /></span>
          <div><p className="text-sm font-bold text-brand-950">Your workspace stays protected</p><p className="mt-0.5 text-xs text-slate-500">Organization-scoped access for your team.</p></div>
        </div>
      </section>

      <Card className="mx-auto w-full max-w-md p-6 sm:p-8">
        <div className="mb-6 flex items-center gap-3 lg:hidden">
          <BrandLogo size="sm" />
          <div><p className="font-extrabold text-brand-950">Loop</p><p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-500">Technologies</p></div>
        </div>
        <span className="inline-flex rounded-full bg-brand-50 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-brand-700 ring-1 ring-brand-100">Organization workspace</span>
        <h2 className="mt-3 text-2xl font-extrabold tracking-tight text-brand-950">Sign in to Loop</h2>
        <p className="mt-1.5 text-sm leading-6 text-slate-500">Access your organization workspace.</p>

        {serverError && <div className="mt-5"><ErrorAlert message={serverError} /></div>}

        <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-4">
          <Input label="Email address" type="email" autoComplete="email" {...register('email')} error={errors.email?.message} />
          <Input label="Password" type="password" autoComplete="current-password" {...register('password')} error={errors.password?.message} />
          <div className="flex justify-end">
            <Link to="/forgot-password" className="text-xs font-semibold text-brand-700 transition hover:text-brand-500 hover:underline">Forgot password?</Link>
          </div>
          <Button type="submit" className="w-full" loading={isSubmitting}>
            Sign in <ArrowRight className="h-4 w-4" />
          </Button>
        </form>

        <p className="mt-6 border-t border-slate-100 pt-5 text-center text-sm text-slate-600">
          New to Loop?{' '}
          <Link to="/register" className="font-bold text-brand-700 hover:text-brand-500">Create an organization account</Link>
        </p>
      </Card>
    </div>
  );
}
