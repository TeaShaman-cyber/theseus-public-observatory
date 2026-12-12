-- Independent NOAA scales capture; existing journal remains canonical.
begin;
create table observatory_sync.noaa_scales_attempts (
 started_at timestamptz primary key,
 observed_at timestamptz not null check(observed_at>=started_at),
 http_status integer check(http_status between 100 and 599),
 outcome text not null check(outcome in ('available','http_error','transport_error','invalid_size','invalid_payload')),
 body text check(octet_length(body) between 1 and 65536),
 payload_sha256 text,
 summary jsonb,
 error_code text,
 check((body is null)=(payload_sha256 is null)),
 check(body is null or payload_sha256=encode(sha256(convert_to(body,'UTF8')),'hex')),
 check((outcome='available')=(summary is not null)),
 check(outcome<>'available' or (http_status=200 and body is not null))
);
alter table observatory_sync.noaa_scales_attempts enable row level security;
revoke all on observatory_sync.noaa_scales_attempts from public,anon,authenticated,service_role;

create function observatory_sync.noaa_scale_entry_valid(entry jsonb,allow_null boolean)
returns boolean language plpgsql immutable security invoker set search_path='' as $$
declare
 kind text;
 scale jsonb;
 d text;
 t text;
begin
 if jsonb_typeof(entry) is distinct from 'object'
    or jsonb_typeof(entry->'DateStamp') is distinct from 'string'
    or jsonb_typeof(entry->'TimeStamp') is distinct from 'string' then return false; end if;
 d:=btrim(entry->>'DateStamp'); t:=btrim(entry->>'TimeStamp');
 if d !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' or t !~ '^([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]$'
    or extract(year from d::date)<100 then return false; end if;
 foreach kind in array array['R','S','G'] loop
   if jsonb_typeof(entry->kind) is distinct from 'object' then return false; end if;
   scale:=entry->kind->'Scale';
   if allow_null and scale='null'::jsonb then continue; end if;
   if jsonb_typeof(scale) is distinct from 'string' or (scale #>> '{}') !~ '^[0-5]$' then return false; end if;
 end loop;
 return true;
exception when data_exception then return false;
end $$;

create function observatory_sync.noaa_scales_summary(raw_body text)
returns jsonb language plpgsql immutable security invoker set search_path='' as $$
declare
 j jsonb;
 observed jsonb;
 current_entry jsonb;
 forecast jsonb;
begin
 j:=raw_body::jsonb;
 if jsonb_typeof(j) is distinct from 'object' then return null; end if;
 observed:=coalesce(nullif(j->'-1','null'::jsonb),nullif(j->'observed','null'::jsonb));
 current_entry:=coalesce(nullif(j->'0','null'::jsonb),nullif(j->'current','null'::jsonb));
 forecast:=coalesce(nullif(j->'1','null'::jsonb),nullif(j->'forecast','null'::jsonb));
 if observed is null and current_entry is null then return null; end if;
 if observed is not null and not observatory_sync.noaa_scale_entry_valid(observed,false) then return null; end if;
 if current_entry is not null and not observatory_sync.noaa_scale_entry_valid(current_entry,false) then return null; end if;
 if forecast is not null and not observatory_sync.noaa_scale_entry_valid(forecast,true) then return null; end if;
 return jsonb_build_object('observed',observed,'current',current_entry,'forecast',forecast);
exception when data_exception then return null;
end $$;

create function observatory_sync.collect_noaa_scales()
returns void language plpgsql security invoker set search_path='' set timezone='UTC' as $$
declare
 started timestamptz:=clock_timestamp();
 observed timestamptz;
 response observatory_sync.http_response;
 code integer;
 verdict text;
 raw_body text;
 digest text;
 parsed jsonb;
 failure text;
begin
 if not pg_try_advisory_xact_lock(351128,5) then return; end if;
 if pg_database_size(current_database())>=262144000 then
   raise exception using errcode='54000',message='observatory capacity guard: database >= 250 MiB';
 end if;
 perform set_config('http.curlopt_timeout_ms','10000',true);
 perform set_config('http.curlopt_connecttimeout_ms','3000',true);
 perform set_config('http.curlopt_followlocation','0',true);
 begin
   select * into response from observatory_sync.http_get('https://services.swpc.noaa.gov/products/noaa-scales.json');
   observed:=clock_timestamp(); code:=response.status;
   if octet_length(response.content) between 1 and 65536 then
     raw_body:=response.content; digest:=encode(sha256(convert_to(raw_body,'UTF8')),'hex');
   end if;
   if code is null then verdict:='transport_error'; failure:='02000';
   elsif code<>200 then verdict:='http_error';
   elsif raw_body is null then verdict:='invalid_size';
   else
     parsed:=observatory_sync.noaa_scales_summary(raw_body);
     verdict:=case when parsed is null then 'invalid_payload' else 'available' end;
   end if;
 exception when others then
   observed:=clock_timestamp(); code:=null; verdict:='transport_error'; failure:=sqlstate;
   raw_body:=null; digest:=null; parsed:=null;
 end;
 insert into observatory_sync.noaa_scales_attempts values(started,observed,code,verdict,raw_body,digest,parsed,failure);
end $$;
revoke all on function observatory_sync.noaa_scale_entry_valid(jsonb,boolean),observatory_sync.noaa_scales_summary(text),observatory_sync.collect_noaa_scales() from public,anon,authenticated,service_role;
commit;
