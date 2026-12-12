-- Disposable PostgreSQL fixture ONLY; never execute on a deployed database.
-- The runner replaces only the http extension creation with a typed fake.
create type observatory_sync.http_header as (field varchar, value varchar);
create type observatory_sync.http_request as (
  method varchar, uri varchar, headers observatory_sync.http_header[],
  content_type varchar, content varchar
);
create type observatory_sync.http_response as (status integer, content varchar);

create table observatory_sync.fixture_http (
  day text primary key, status integer, content text
);

create function observatory_sync.http_header(varchar,varchar)
returns observatory_sync.http_header language sql immutable as
$$ select row($1,$2)::observatory_sync.http_header $$;
create function observatory_sync.http(observatory_sync.http_request)
returns observatory_sync.http_response language sql as
$$ select row(200,json_build_object('object',json_build_object('sha',repeat('a',40)))::varchar)::observatory_sync.http_response $$;
create function observatory_sync.http_get(varchar)
returns observatory_sync.http_response language sql as
$$ select row(status,content)::observatory_sync.http_response
   from observatory_sync.fixture_http
   where day=substring($1 from '/data/([0-9-]+)/public-status[.]jsonl$') $$;
