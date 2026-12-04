import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Link } from 'react-router-dom';
import { z } from 'zod';
import { Button, Card, ErrorAlert, Input } from '@/components/ui';
import { apiRequest } from '@/services/apiClient';

const schema = z.object({ email: z.string().email('Enter a valid email address') });

export function ForgotPasswordPage() {
  const [sentMessage, setSentMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<{ email: string }>({ resolver: zodResolver(schema) });

  const onSubmit = async (values: { email: string }) => {
    setError(null);
    try {
      const res = await apiRequest<{ message: string }>('/auth/forgot-password', {
        method: 'POST',
        body: JSON.stringify(values),
      });
      setSentMessage(res.message);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  return (
    <div className="mx-auto max-w-md px-4 py-16">
      <Card className="p-6 sm:p-8">
        <h1 className="text-2xl font-bold text-slate-900">Reset your password</h1>
        <p className="mt-1 text-sm text-slate-500">
          Enter your account email and we will issue reset instructions.
        </p>

        {error && <div className="mt-4"><ErrorAlert message={error} /></div>}
        {sentMessage && (
          <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
            {sentMessage}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-4">
          <Input label="Email" type="email" {...register('email')} error={errors.email?.message} />
          <Button type="submit" className="w-full" loading={isSubmitting}>
            Send Reset Instructions
          </Button>
        </form>

        <p className="mt-6 text-center text-sm">
          <Link to="/login" className="text-brand-600 hover:underline">
            Back to Sign in
          </Link>
        </p>
      </Card>
    </div>
  );
}
