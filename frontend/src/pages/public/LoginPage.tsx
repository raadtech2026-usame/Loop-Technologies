import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Link, useNavigate } from 'react-router-dom';
import { z } from 'zod';
import { useAuth } from '@/app/AuthContext';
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

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginForm>({ resolver: zodResolver(loginSchema) });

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
    <div className="mx-auto max-w-md px-4 py-16">
      <Card className="p-6 sm:p-8">
        <h1 className="text-2xl font-bold text-slate-900">Sign in to Loop</h1>
        <p className="mt-1 text-sm text-slate-500">Access your clinic follow-up workspace.</p>

        {serverError && <div className="mt-4"><ErrorAlert message={serverError} /></div>}

        <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-4">
          <Input label="Email" type="email" {...register('email')} error={errors.email?.message} />
          <Input
            label="Password"
            type="password"
            {...register('password')}
            error={errors.password?.message}
          />
          <div className="flex justify-end">
            <Link to="/forgot-password" className="text-xs font-medium text-brand-600 hover:underline">
              Forgot password?
            </Link>
          </div>
          <Button type="submit" className="w-full" loading={isSubmitting}>
            Sign in
          </Button>
        </form>

        <p className="mt-6 text-center text-sm text-slate-600">
          New healthcare provider?{' '}
          <Link to="/register" className="font-semibold text-brand-600 hover:underline">
            Create clinic account
          </Link>
        </p>
      </Card>
    </div>
  );
}
