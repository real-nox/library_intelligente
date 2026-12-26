create table if not exists print_jobs (
    id uuid primary key default gen_random_uuid(),
    code text not null unique check (code ~ '^[A-HJ-NP-Z2-9]{6}$'),
    status text not null default 'pending'
        check (status in ('pending', 'released', 'rejected', 'printing', 'done', 'failed', 'expired')),
    file_name text not null,
    file_path text,
    file_size integer not null check (file_size > 0 and file_size <= 20971520),
    pages_total integer not null check (pages_total between 1 and 200),
    page_range text,
    copies integer not null check (copies between 1 and 20),
    color boolean not null default false,
    price numeric(10, 2) not null check (price >= 0),
    client_ip text,
    error text,
    created_at timestamptz not null default now(),
    expires_at timestamptz not null,
    released_at timestamptz,
    printed_at timestamptz
);

create index if not exists print_jobs_status_idx on print_jobs (status, released_at);
create index if not exists print_jobs_ip_idx on print_jobs (client_ip, created_at);

alter table print_jobs enable row level security;

create policy "print_jobs_all" on print_jobs for all using (true) with check (true);

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('print-files', 'print-files', false, 20971520, array['application/pdf'])
on conflict (id) do nothing;

create policy "print_files_all" on storage.objects for all
    using (bucket_id = 'print-files') with check (bucket_id = 'print-files');
