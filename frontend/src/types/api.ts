export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface UserSummary {
  id: string;
  email: string;
  full_name: string;
  phone: string | null;
  is_email_verified: boolean;
  is_superadmin: boolean;
}

export interface MembershipSummary {
  membership_id: string;
  organization_id: string;
  organization_name: string;
  organization_slug: string;
  role: string;
  is_default: boolean;
}

export interface AuthTokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: UserSummary;
  active_organization_id: string | null;
  memberships: MembershipSummary[];
}

export interface MeResponse {
  user: UserSummary;
  active_organization_id: string | null;
  active_role: string | null;
  permissions: string[];
  memberships: MembershipSummary[];
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  industry: string;
  workspace_profile: { modules: string[]; labels: Record<string, string> };
  facility_type: string;
  timezone: string;
  default_language: string;
  phone: string | null;
  email: string | null;
  address: string | null;
  country: string;
  working_hours: Record<string, { open: string; close: string; enabled: boolean }>;
  reminder_settings: Record<string, unknown>;
  is_active: boolean;
  created_at: string;
}

export interface WorkspaceRecord {
  id: string;
  organization_id: string;
  record_type: string;
  display_name: string;
  email: string | null;
  phone: string | null;
  attributes: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface WorkspaceWorkItem {
  id: string;
  organization_id: string;
  record_id: string | null;
  item_type: string;
  title: string;
  description: string | null;
  status: 'open' | 'in_progress' | 'done' | 'cancelled';
  starts_at: string | null;
  ends_at: string | null;
  assigned_user_id: string | null;
  attributes: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface StaffMember {
  membership_id: string;
  user_id: string;
  email: string;
  full_name: string;
  phone: string | null;
  role: string;
  title: string | null;
  is_active: boolean;
  created_at: string;
}

export interface Invitation {
  id: string;
  organization_id: string;
  email: string;
  role: string;
  expires_at: string;
  accepted_at: string | null;
  revoked_at: string | null;
  created_at: string;
  debug_token?: string | null;
}

export interface Patient {
  id: string;
  organization_id: string;
  first_name: string;
  last_name: string;
  gender: string | null;
  date_of_birth: string | null;
  phone_number: string;
  alternative_phone: string | null;
  preferred_language: 'en' | 'so' | 'ar';
  whatsapp_opt_in: boolean;
  sms_opt_in: boolean;
  consent_status: 'opted_in' | 'opted_out' | 'pending';
  notes: string | null;
  created_at: string;
  updated_at: string;
  archived_at: string | null;
}

export interface PatientHistory {
  patient: Patient;
  consents: Array<{
    id: string;
    channel: string;
    status: string;
    source: string;
    recorded_at: string;
    notes: string | null;
  }>;
  appointments: Array<{
    id: string;
    appointment_type: string;
    status: string;
    scheduled_at: string;
    clinic_location: string | null;
    notes: string | null;
  }>;
  follow_ups: Array<{
    id: string;
    reason: string;
    due_at: string;
    status: string;
    notes: string | null;
  }>;
  medication_schedules: Array<{
    id: string;
    medication_name: string;
    frequency: string;
    reminder_times: string[];
    start_date: string;
    end_date: string;
    status: string;
  }>;
  notifications: Array<{
    id: string;
    notification_type: string;
    channel: string;
    status: string;
    language: string;
    sent_at: string | null;
    delivered_at: string | null;
    created_at: string;
  }>;
}

export interface Appointment {
  id: string;
  organization_id: string;
  patient_id: string;
  patient_name: string | null;
  patient_phone: string | null;
  assigned_staff_user_id: string | null;
  assigned_staff_name: string | null;
  appointment_type: string;
  status: 'scheduled' | 'confirmed' | 'completed' | 'cancelled' | 'rescheduled' | 'no_show';
  scheduled_at: string;
  duration_minutes: number;
  timezone: string;
  clinic_location: string | null;
  notes: string | null;
  cancellation_reason: string | null;
  reminder_intervals_hours: number[];
  rescheduled_from_id: string | null;
  created_at: string;
}

export interface FollowUp {
  id: string;
  organization_id: string;
  patient_id: string;
  patient_name: string | null;
  appointment_id: string | null;
  reason: string;
  due_at: string;
  timezone: string;
  status: 'pending' | 'scheduled' | 'completed' | 'cancelled' | 'missed';
  notes: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface MedicationSchedule {
  id: string;
  organization_id: string;
  patient_id: string;
  patient_name: string | null;
  medication_name: string;
  instructions: string | null;
  start_date: string;
  end_date: string;
  reminder_times: string[];
  frequency: string;
  timezone: string;
  status: 'active' | 'paused' | 'completed' | 'cancelled';
  created_at: string;
}

export interface NotificationRecord {
  id: string;
  patient_id: string;
  patient_name: string | null;
  notification_type: string;
  channel: 'whatsapp' | 'sms';
  language: string;
  status: string;
  provider_name: string | null;
  provider_message_id: string | null;
  retry_count: number;
  sent_at: string | null;
  delivered_at: string | null;
  read_at: string | null;
  failed_at: string | null;
  last_error_message: string | null;
  created_at: string;
}

export interface WhatsAppIntegration {
  id: string;
  organization_id: string;
  waba_id: string;
  phone_number_id: string;
  display_phone_number: string;
  business_name: string;
  connection_status: string;
  token_expires_at: string | null;
  webhook_configured: boolean;
  last_validated_at: string | null;
  updated_at: string;
}

export interface SMSIntegration {
  id: string | null;
  organization_id: string;
  provider_name: string;
  sender_id: string | null;
  is_enabled: boolean;
  supported_countries: string[];
  has_credentials: boolean;
  provider_settings: Record<string, unknown>;
}

export interface SMSProviderCatalogItem {
  provider_name: string;
  display_name: string;
  required_credential_fields: string[];
  somalia_notes: string;
}

export interface DashboardMetrics {
  total_patients: number;
  todays_appointments: number;
  upcoming_appointments: number;
  followups_due: number;
  missed_appointments: number;
  active_medication_schedules: number;
  messages_sent: number;
  failed_notifications: number;
}

export interface ReportsOverview {
  dashboard: DashboardMetrics;
  notification_breakdown: Array<{ channel: string; status: string; count: number }>;
  appointment_status_counts: Record<string, number>;
}

export interface SubscriptionPlan {
  id: string;
  code: string;
  name: string;
  description: string | null;
  monthly_price_cents: number;
  annual_price_cents: number;
  currency: string;
  max_patients: number;
  max_staff: number;
  max_monthly_notifications: number;
  features: Record<string, boolean>;
}

export interface OrganizationSubscription {
  id: string | null;
  organization_id: string;
  status: string;
  billing_period: string;
  payment_status: string;
  trial_ends_at: string | null;
  current_period_end: string | null;
  plan: SubscriptionPlan | null;
  usage: {
    patients_count: number;
    staff_count: number;
    monthly_notifications_count: number;
  };
}

export interface AdminOverview {
  total_organizations: number;
  active_organizations: number;
  total_users: number;
  total_patients: number;
  total_notifications_sent: number;
  subscription_status_counts: Record<string, number>;
}

export interface AdminOrganization {
  id: string;
  name: string;
  slug: string;
  facility_type: string;
  country: string;
  timezone: string;
  is_active: boolean;
  subscription_status: string | null;
  plan_name: string | null;
  created_at: string;
}

export interface AdminUser {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  is_email_verified: boolean;
  is_superadmin: boolean;
  last_login_at: string | null;
  created_at: string;
}

export interface AdminSystemHealth {
  database_ok: boolean;
  redis_ok: boolean;
  pending_outbox_events: number;
  pending_reminders: number;
  failed_notifications: number;
  checked_at: string;
}
