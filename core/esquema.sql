-- Se puede ejecutar varias veces. RLS sin políticas cierra la API pública de Supabase:
-- solo la conexión directa del servidor (dueña de las tablas) puede leer y escribir.

-- Sin hora, teléfono, id de usuario ni relato: nada que permita identificar a la persona.
create table if not exists registros_anonimos (
    fecha date not null default (now() at time zone interval '-05:00')::date,  -- hora de Colombia
    municipio text,
    departamento text,
    categoria text not null,
    subcategoria text,
    tipo_responsabilidad text,
    ruta_id text,
    remitido boolean not null,
    motivo_remision text,
    riesgo boolean not null,
    canal text not null check (canal in ('web', 'whatsapp')),
    simulado boolean not null default false
);
create index if not exists registros_departamento on registros_anonimos (departamento);
alter table registros_anonimos enable row level security;

create table if not exists funcionarios (
    usuario text primary key,
    nombre text not null,
    entidad text not null,
    region text not null,
    password_hash text not null,
    activo boolean not null default true,
    intentos int not null default 0,
    bloqueado_hasta timestamptz
);
alter table funcionarios enable row level security;

create table if not exists accesos_panel (
    usuario text not null,
    fecha_hora timestamptz not null default now(),
    region text not null
);
alter table accesos_panel enable row level security;
