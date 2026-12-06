import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Link } from 'react-router-dom';
import { ArrowLeft, MailCheck } from 'lucide-react';
import { z } from 'zod';
import { BrandLogo } from '@/components/BrandLogo';
import { Button, Card, ErrorAlert, Input } from '@/components/ui';
import { apiRequest } from '@/services/apiClient';

const schema = z.object({ email: z.string().email('Enter a valid email address') });

export function ForgotPasswordPage() {
  const [sentMessage, setSentMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<{ email: string }>({
    resolver: zodResolver(schema),
  });

  const onSubmit = async (values: { email: string }) => {
    setError(null);
    setSentMessage(null);
    try {
      const result = await apiRequest<{ message: string }>('/auth/forgot-password', {
        method: 'POST',
        body: JSON.stringify(values),
      });
      setSentMessage(result.message);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  return (
    <div className="mx-auto flex min-h-[68vh] max-w-5xl items-center justify-center px-4 py-10 sm:px-6 lg:px-8">
      <Card className="grid w-full max-w-4xl overflow-hidden md:grid-cols-[.8fr_1.2fr]">
        <aside className="hidden flex-col justify-between bg-gradient-to-br from-brand-950 via-brand-900 to-brand-700 p-8 text-white md:flex">
          <div><BrandLogo size="md" /><p className="mt-8 text-xs font-bold uppercase tracking-[0.18em] text-cyan-200">Account recovery</p><h1 className="mt-3 text-3xl font-extrabold leading-tight">Get back to caring.</h1></div>
          <p className="text-xs leading-5 text-blue-100/70">Loop Technologies · Connect. Automate. Grow.</p>
        </aside>
        <div className="p-6 sm:p-9">
          <div className="mb-6 flex items-center gap-3 md:hidden"><BrandLogo size="sm" /><p className="font-extrabold text-brand-950">Loop Technologies</p></div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-brand-50 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-brand-700 ring-1 ring-brand-100"><MailCheck className="h-3.5 w-3.5" /> Secure reset</span>
          <h2 className="mt-3 text-2xl font-extrabold tracking-tight text-brand-950">Reset your password</h2>
          <p className="mt-2 text-sm leading-6 text-slate-500">Enter your account email and we’ll send reset instructions if the account exists.</p>

          {error && <div className="mt-5"><ErrorAlert message={error} /></div>}
          {sentMessage && <div role="status" className="mt-5 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm leading-6 text-emerald-800">{sentMessage}</div>}

          <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-4">
            <Input label="Email address" type="email" autoComplete="email" {...register('email')} error={errors.email?.message} />
            <Button type="submit" className="w-full" loading={isSubmitting}>Send reset instructions</Button>
          </form>
          <Link to="/login" className="mt-6 inline-flex items-center gap-2 text-sm font-semibold text-brand-700 transition hover:text-brand-500">
            <ArrowLeft className="h-4 w-4" /> Back to sign in
          </Link>
        </div>
      </Card>
    </div>
  );
}
