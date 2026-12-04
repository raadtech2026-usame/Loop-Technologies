import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Link, useNavigate } from 'react-router-dom';
import { z } from 'zod';
import { useAuth } from '@/app/AuthContext';
import { Button, Card, ErrorAlert, Input, Select } from '@/components/ui';
import { apiRequest } from '@/services/apiClient';
import type { AuthTokenResponse } from '@/types/api';

const registerSchema = z.object({
  full_name: z.string().min(2, 'Full name is required'),
  email: z.string().email('Valid email required'),
  password: z.string().min(8, 'Password must be at least 8 characters'),
  phone: z.string().optional(),
  organization_name: z.string().min(2, 'Organization name is required'),
  facility_type: z.enum(['hospital', 'dental_clinic', 'medical_clinic', 'healthcare_center', 'other']),
  timezone: z.string().min(2),
  default_language: z.enum(['en', 'so', 'ar']),
  country: z.string().min(2).max(64),
});

type RegisterForm = z.infer<typeof registerSchema>;

export function RegisterPage() {
  const { applyAuthTokens } = useAuth();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterForm>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      facility_type: 'medical_clinic',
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
    <div className="mx-auto max-w-xl px-4 py-12">
      <Card className="p-6 sm:p-8">
        <h1 className="text-2xl font-bold text-slate-900">Register your healthcare organization</h1>
        <p className="mt-1 text-sm text-slate-500">
          Set up your clinic workspace and invite staff in minutes.
        </p>

        {serverError && <div className="mt-4"><ErrorAlert message={serverError} /></div>}

        <form onSubmit={handleSubmit(onSubmit)} className="mt-6 grid gap-4 sm:grid-cols-2">
          <Input label="Your Full Name" {...register('full_name')} error={errors.full_name?.message} />
          <Input label="Work Email" type="email" {...register('email')} error={errors.email?.message} />
          <Input
            label="Password"
            type="password"
            {...register('password')}
            error={errors.password?.message}
          />
          <Input label="Phone (optional)" placeholder="+252615000111" {...register('phone')} />
          <div className="sm:col-span-2">
            <Input
              label="Clinic / Hospital Name"
              {...register('organization_name')}
              error={errors.organization_name?.message}
            />
          </div>
          <Select label="Facility Type" {...register('facility_type')}>
            <option value="medical_clinic">Medical Clinic</option>
            <option value="dental_clinic">Dental Clinic</option>
            <option value="hospital">Hospital</option>
            <option value="healthcare_center">Healthcare Center</option>
            <option value="other">Other</option>
          </Select>
          <Select label="Default Reminder Language" {...register('default_language')}>
            <option value="en">English</option>
            <option value="so">Somali (Af-Soomaali)</option>
            <option value="ar">Arabic (العربية)</option>
          </Select>
          <Input label="Timezone (IANA)" {...register('timezone')} error={errors.timezone?.message} />
          <Input label="Country Code" {...register('country')} error={errors.country?.message} />

          <div className="sm:col-span-2 pt-2">
            <Button type="submit" className="w-full" loading={isSubmitting}>
              Create Clinic Workspace
            </Button>
          </div>
        </form>

        <p className="mt-6 text-center text-sm text-slate-600">
          Already registered?{' '}
          <Link to="/login" className="font-semibold text-brand-600 hover:underline">
            Sign in
          </Link>
        </p>
      </Card>
    </div>
  );
}
