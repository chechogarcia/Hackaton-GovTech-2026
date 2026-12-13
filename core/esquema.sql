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
-- Solo en casos sin categoría clara: lo que sugiere el intérprete, sin confirmar.
alter table registros_anonimos add column if not exists categoria_sugerida text;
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

-- demo separa los pasaportes de demostración (el código se ve en pantalla) de los reales:
-- con DEMO_MODE activo nunca se puede abrir el pasaporte de una persona real.
create table if not exists pasaportes (
    id uuid primary key default gen_random_uuid(),
    telefono text not null,
    demo boolean not null,
    creado timestamptz not null default now(),
    consentimiento_fecha timestamptz not null default now(),
    unique (telefono, demo)
);
alter table pasaportes enable row level security;

-- Solo el día, sin relato.
create table if not exists orientaciones (
    id uuid primary key default gen_random_uuid(),
    pasaporte_id uuid not null references pasaportes on delete cascade,
    fecha date not null default (now() at time zone interval '-05:00')::date,
    categoria text not null,
    ruta_id text,
    autoridad text
);
create index if not exists orientaciones_pasaporte on orientaciones (pasaporte_id);
alter table orientaciones enable row level security;

create table if not exists radicados (
    id uuid primary key default gen_random_uuid(),
    pasaporte_id uuid not null references pasaportes on delete cascade,
    radicado text not null,
    alias text not null default '',
    ultima_consulta timestamptz,
    cache_json jsonb,
    unique (pasaporte_id, radicado)
);
alter table radicados enable row level security;

create table if not exists codigos_acceso (
    telefono text not null,
    demo boolean not null,
    codigo_hash text not null,
    solicitado timestamptz not null default now(),
    expira timestamptz not null,
    usado boolean not null default false,
    intentos int not null default 0,
    bloqueado_hasta timestamptz,
    primary key (telefono, demo)
);
alter table codigos_acceso enable row level security;

-- Estado temporal de WhatsApp: expira en 1 hora y nunca incluye el relato.
create table if not exists conversaciones (
    telefono text primary key,
    paso text not null,
    datos json not null default '{}',  -- json y no jsonb: conserva el orden de las opciones
    expira timestamptz not null
);
alter table conversaciones enable row level security;

-- Seguimiento de derechos de petición. Sin el escrito, sin nombre ni documento:
-- solo a quién se pidió, cuándo se entregó y hasta cuándo tienen para responder.
-- Una fila por plazo (copias 10 días, general 15, consulta 30).
create table if not exists peticiones (
    id uuid primary key default gen_random_uuid(),
    pasaporte_id uuid not null references pasaportes on delete cascade,
    entidad text not null,
    tipo text not null,
    radicado text not null default '',
    fecha_radicacion date not null,
    fecha_limite date not null,
    estado text not null default 'esperando' check (estado in ('esperando', 'respondida')),
    aviso_hoy boolean not null default false,
    aviso_vencida boolean not null default false,
    creado timestamptz not null default now()
);
create index if not exists peticiones_pasaporte on peticiones (pasaporte_id);
create index if not exists peticiones_pendientes on peticiones (fecha_limite) where estado = 'esperando';
alter table peticiones enable row level security;
