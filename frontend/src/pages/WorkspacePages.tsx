import { useState } from 'react';
import type { FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Activity, Plus, Users } from 'lucide-react';
import { apiRequest } from '@/services/apiClient';
import { Badge, Button, Card, ErrorAlert, Input, LoadingState, Select, statusTone } from '@/components/ui';
import type { WorkspaceRecord, WorkspaceWorkItem } from '@/types/api';

function CustomFieldsEditor({ value, onChange }: { value: Record<string, string>; onChange: (value: Record<string, string>) => void }) {
  const fields = Object.entries(value);
  const update = (oldKey: string, key: string, fieldValue: string) => {
    const next = { ...value };
    delete next[oldKey];
    if (key.trim()) next[key.trim()] = fieldValue;
    onChange(next);
  };
  return <div className="space-y-2"><p className="text-sm font-medium text-slate-700">Custom details <span className="font-normal text-slate-400">(optional)</span></p>{fields.map(([key, fieldValue], index) => <div key={`${key}-${index}`} className="grid grid-cols-[1fr_1fr_auto] gap-2"><input aria-label="Detail name" value={key} onChange={(e) => update(key, e.target.value, fieldValue)} placeholder="Field name" className="min-w-0 rounded-lg border border-slate-200 px-3 py-2 text-sm outline-none focus:border-brand-400 focus:ring-2 focus:ring-brand-100"/><input aria-label="Detail value" value={fieldValue} onChange={(e) => update(key, key, e.target.value)} placeholder="Value" className="min-w-0 rounded-lg border border-slate-200 px-3 py-2 text-sm outline-none focus:border-brand-400 focus:ring-2 focus:ring-brand-100"/><button type="button" onClick={() => { const next = { ...value }; delete next[key]; onChange(next); }} className="rounded-lg px-2 text-slate-500 hover:bg-slate-100" aria-label={`Remove ${key}`}>×</button></div>)}<button type="button" onClick={() => onChange({ ...value, [`detail_${fields.length + 1}`]: '' })} className="text-sm font-semibold text-brand-700 hover:text-brand-900">+ Add a detail</button></div>;
}

export function WorkspaceRecordsPage() {
  const client = useQueryClient();
  const [error, setError] = useState('');
  const [attributes, setAttributes] = useState<Record<string, string>>({});
  const records = useQuery({ queryKey: ['workspace-records'], queryFn: () => apiRequest<WorkspaceRecord[]>('/workspace/records') });
  const create = useMutation({
    mutationFn: (body: unknown) => apiRequest<WorkspaceRecord>('/workspace/records', { method: 'POST', body: JSON.stringify(body) }),
    onSuccess: () => { setError(''); void client.invalidateQueries({ queryKey: ['workspace-records'] }); },
    onError: (e: Error) => setError(e.message),
  });
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); setError('');
    const form = event.currentTarget;
    const data = new FormData(form);
    try {
      void create.mutateAsync({ record_type: data.get('record_type'), display_name: data.get('display_name'), email: data.get('email') || null, phone: data.get('phone') || null, attributes }).then(() => { form.reset(); setAttributes({}); }).catch(() => undefined);
    } catch (e) { setError(e instanceof Error ? e.message : 'Invalid record details.'); }
  };
  return <div className="space-y-6">
    <header><p className="text-sm font-medium text-brand-700">Workspace</p><h1 className="mt-1 text-3xl font-semibold tracking-tight text-slate-950">Records</h1><p className="mt-2 text-sm text-slate-500">Keep the people, services, assets, and other records your organization works with.</p></header>
    <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)]">
      <Card className="p-5"><h2 className="flex items-center gap-2 font-semibold text-slate-900"><Plus className="h-4 w-4"/>Add a record</h2>
        <form className="mt-4 space-y-4" onSubmit={submit}>
          <Input name="record_type" label="Record type" defaultValue="contact" placeholder="e.g. supplier, project, student" required maxLength={50}/>
          <Input name="display_name" label="Name" required maxLength={200}/><Input name="email" label="Email (optional)" type="email"/><Input name="phone" label="Phone (optional)" type="tel"/>
          <CustomFieldsEditor value={attributes} onChange={setAttributes}/>
          {error && <ErrorAlert message={error}/>}<Button type="submit" loading={create.isPending}>Save record</Button>
        </form>
      </Card>
      <Card className="overflow-hidden"><div className="flex items-center justify-between border-b border-slate-100 px-5 py-4"><div><h2 className="font-semibold text-slate-900">Organization records</h2><p className="mt-1 text-xs text-slate-500">Tenant-scoped and configurable for your industry</p></div><Users className="h-5 w-5 text-brand-600"/></div>
        {records.isLoading ? <LoadingState/> : records.error ? <div className="p-5"><ErrorAlert message={records.error.message}/></div> : records.data?.length ? <div className="divide-y divide-slate-100">{records.data.map((record) => <div key={record.id} className="flex items-center justify-between gap-4 px-5 py-4"><div className="min-w-0"><p className="truncate font-medium text-slate-900">{record.display_name}</p><p className="mt-1 truncate text-xs text-slate-500">{record.email || record.phone || 'No contact details'}</p></div><Badge tone="teal">{record.record_type}</Badge></div>)}</div> : <p className="p-6 text-sm text-slate-500">No records yet. Add one to get started.</p>}
      </Card>
    </div>
  </div>;
}

export function WorkspaceDashboardPage() {
  const { data: records, isLoading: recordsLoading } = useQuery({ queryKey: ['workspace-records'], queryFn: () => apiRequest<WorkspaceRecord[]>('/workspace/records') });
  const { data: items, isLoading: itemsLoading } = useQuery({ queryKey: ['workspace-work-items'], queryFn: () => apiRequest<WorkspaceWorkItem[]>('/workspace/work-items') });
  const { data: organization } = useQuery({ queryKey: ['organization'], queryFn: () => apiRequest<{ name: string; industry: string }>('/organizations/current') });
  if (recordsLoading || itemsLoading) return <LoadingState message="Loading your workspace…"/>;
  return <div className="space-y-7"><header><p className="text-sm font-medium capitalize text-brand-700">{organization?.industry || 'General'} workspace</p><h1 className="mt-1 text-3xl font-semibold tracking-tight text-slate-950">Welcome to {organization?.name || 'your workspace'}</h1><p className="mt-2 text-sm text-slate-500">A shared place to manage your organization’s records and work.</p></header>
    <div className="grid gap-4 sm:grid-cols-2"><Card className="p-5"><p className="text-sm text-slate-500">Records</p><p className="mt-3 text-3xl font-semibold text-slate-900">{records?.length || 0}</p><Link className="mt-4 inline-block text-sm font-semibold text-brand-700" to="/workspace/records">Open records →</Link></Card><Card className="p-5"><p className="text-sm text-slate-500">Open work items</p><p className="mt-3 text-3xl font-semibold text-slate-900">{items?.filter((item) => item.status === 'open' || item.status === 'in_progress').length || 0}</p><Link className="mt-4 inline-block text-sm font-semibold text-brand-700" to="/workspace/work-items">Open work queue →</Link></Card></div>
    <Card className="overflow-hidden"><div className="border-b border-slate-100 px-5 py-4"><h2 className="font-semibold text-slate-900">Next in the work queue</h2></div>{items?.length ? <div className="divide-y divide-slate-100">{items.slice(0, 6).map((item) => <div key={item.id} className="flex items-center justify-between gap-3 px-5 py-4"><div><p className="font-medium text-slate-900">{item.title}</p><p className="mt-1 text-xs text-slate-500">{item.starts_at ? new Date(item.starts_at).toLocaleString() : 'No date set'}</p></div><Badge tone={statusTone(item.status)}>{item.status.replace('_', ' ')}</Badge></div>)}</div> : <p className="p-6 text-sm text-slate-500">Add a record or work item to start organizing your workspace.</p>}</Card>
  </div>;
}

export function WorkspaceReportsPage() {
  const records = useQuery({ queryKey: ['workspace-records'], queryFn: () => apiRequest<WorkspaceRecord[]>('/workspace/records') });
  const items = useQuery({ queryKey: ['workspace-work-items'], queryFn: () => apiRequest<WorkspaceWorkItem[]>('/workspace/work-items') });
  if (records.isLoading || items.isLoading) return <LoadingState/>;
  if (records.error) return <ErrorAlert message={records.error.message}/>;
  if (items.error) return <ErrorAlert message={items.error.message}/>;
  const recordCounts = (records.data || []).reduce<Record<string, number>>((counts, row) => ({ ...counts, [row.record_type]: (counts[row.record_type] || 0) + 1 }), {});
  const itemCounts = (items.data || []).reduce<Record<string, number>>((counts, row) => ({ ...counts, [row.status]: (counts[row.status] || 0) + 1 }), {});
  return <div className="grid gap-5 lg:grid-cols-2"><Card className="p-5"><h2 className="font-semibold">Records by type</h2><div className="mt-4 space-y-3">{Object.entries(recordCounts).map(([type, count]) => <div key={type} className="flex justify-between text-sm"><span className="capitalize text-slate-600">{type.replaceAll('_', ' ')}</span><span className="font-medium">{count}</span></div>)}</div>{!Object.keys(recordCounts).length && <p className="mt-3 text-sm text-slate-500">No records yet.</p>}</Card><Card className="p-5"><h2 className="font-semibold">Work items by status</h2><div className="mt-4 space-y-3">{Object.entries(itemCounts).map(([status, count]) => <div key={status} className="flex justify-between text-sm"><span className="capitalize text-slate-600">{status.replaceAll('_', ' ')}</span><span className="font-medium">{count}</span></div>)}</div>{!Object.keys(itemCounts).length && <p className="mt-3 text-sm text-slate-500">No work items yet.</p>}</Card></div>;
}

export function WorkspaceWorkItemsPage() {
  const client = useQueryClient();
  const [error, setError] = useState('');
  const [attributes, setAttributes] = useState<Record<string, string>>({});
  const items = useQuery({ queryKey: ['workspace-work-items'], queryFn: () => apiRequest<WorkspaceWorkItem[]>('/workspace/work-items') });
  const records = useQuery({ queryKey: ['workspace-records'], queryFn: () => apiRequest<WorkspaceRecord[]>('/workspace/records') });
  const create = useMutation({
    mutationFn: (body: unknown) => apiRequest<WorkspaceWorkItem>('/workspace/work-items', { method: 'POST', body: JSON.stringify(body) }),
    onSuccess: () => { setError(''); void client.invalidateQueries({ queryKey: ['workspace-work-items'] }); },
    onError: (e: Error) => setError(e.message),
  });
  const update = useMutation({
    mutationFn: ({ id, status }: { id: string; status: WorkspaceWorkItem['status'] }) => apiRequest<WorkspaceWorkItem>(`/workspace/work-items/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) }),
    onSuccess: () => void client.invalidateQueries({ queryKey: ['workspace-work-items'] }),
  });
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault(); setError('');
    const form = event.currentTarget;
    const data = new FormData(form);
    try {
      const date = String(data.get('starts_at') || '');
      void create.mutateAsync({ title: data.get('title'), item_type: data.get('item_type'), description: data.get('description') || null, record_id: data.get('record_id') || null, starts_at: date ? new Date(date).toISOString() : null, attributes }).then(() => { form.reset(); setAttributes({}); }).catch(() => undefined);
    } catch (e) { setError(e instanceof Error ? e.message : 'Invalid work item details.'); }
  };
  return <div className="space-y-6">
    <header><p className="text-sm font-medium text-brand-700">Workspace</p><h1 className="mt-1 text-3xl font-semibold tracking-tight text-slate-950">Work items</h1><p className="mt-2 text-sm text-slate-500">Schedule or track the work your organization needs to complete.</p></header>
    <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)]">
      <Card className="p-5"><h2 className="flex items-center gap-2 font-semibold text-slate-900"><Plus className="h-4 w-4"/>Add work item</h2>
        <form className="mt-4 space-y-4" onSubmit={submit}><Input name="title" label="Title" required maxLength={200}/><Input name="item_type" label="Type" defaultValue="task" required maxLength={80}/>
          <Select name="record_id" label="Related record" defaultValue=""><option value="">No related record</option>{records.data?.map((r)=><option key={r.id} value={r.id}>{r.display_name}</option>)}</Select>
          <Input name="starts_at" label="Due or start time (optional)" type="datetime-local"/><label className="block text-sm font-medium text-slate-700">Description<textarea name="description" rows={2} className="mt-1.5 w-full rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm outline-none focus:border-brand-400 focus:ring-4 focus:ring-brand-100"/></label>
          <CustomFieldsEditor value={attributes} onChange={setAttributes}/>
          {error && <ErrorAlert message={error}/>}<Button type="submit" loading={create.isPending}>Save work item</Button>
        </form>
      </Card>
      <Card className="overflow-hidden"><div className="flex items-center justify-between border-b border-slate-100 px-5 py-4"><div><h2 className="font-semibold text-slate-900">Work queue</h2><p className="mt-1 text-xs text-slate-500">Tasks, bookings, projects, and other workflows</p></div><Activity className="h-5 w-5 text-brand-600"/></div>
        {items.isLoading ? <LoadingState/> : items.error ? <div className="p-5"><ErrorAlert message={items.error.message}/></div> : items.data?.length ? <div className="divide-y divide-slate-100">{items.data.map((item) => <div key={item.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4"><div className="min-w-0"><p className="truncate font-medium text-slate-900">{item.title}</p><p className="mt-1 text-xs text-slate-500">{item.item_type}{item.starts_at ? ` · ${new Date(item.starts_at).toLocaleString()}` : ''}</p></div><div className="flex items-center gap-2"><Badge tone={statusTone(item.status)}>{item.status.replace('_',' ')}</Badge><select aria-label={`Status for ${item.title}`} value={item.status} onChange={(e)=>update.mutate({id:item.id,status:e.target.value as WorkspaceWorkItem['status']})} className="rounded-lg border border-slate-200 bg-white px-2 py-1.5 text-xs"><option value="open">Open</option><option value="in_progress">In progress</option><option value="done">Done</option><option value="cancelled">Cancelled</option></select></div></div>)}</div> : <p className="p-6 text-sm text-slate-500">Nothing in the work queue yet.</p>}
      </Card>
    </div>
  </div>;
}
