-- Independent NOAA Kp capture, not a replacement for the public Git journal.
begin;
create table observatory_sync.noaa_kp_attempts (
  started_at timestamptz primary key,
  observed_at timestamptz not null check(observed_at>=started_at),
  http_status integer check(http_status between 100 and 599),
  outcome text not null check(outcome in ('available','http_error','transport_error','invalid_size','invalid_payload')),
  body text check(octet_length(body) between 1 and 65536),
  payload_sha256 text,
  source_time_tag text,
  measured_at timestamptz,
  kp numeric check(kp between 0 and 9),
  a_running numeric check(a_running>=0),
  station_count bigint check(station_count between 0 and 9007199254740991),
  error_code text,
  check((body is null)=(payload_sha256 is null)),
  check(body is null or payload_sha256=encode(sha256(convert_to(body,'UTF8')),'hex')),
  check((outcome='available')=(kp is not null)),
  check((outcome='available')=(measured_at is not null)),
  check((outcome='available')=(source_time_tag is not null)),
  check(outcome='available' or (a_running is null and station_count is null)),
  check(outcome<>'available' or (http_status=200 and body is not null and measured_at<=observed_at))
);
alter table observatory_sync.noaa_kp_attempts enable row level security;
revoke all on observatory_sync.noaa_kp_attempts from public,anon,authenticated,service_role;

create function observatory_sync.collect_noaa_kp()
returns void language plpgsql security invoker set search_path='' set timezone='UTC' as $$
declare
  started timestamptz := clock_timestamp();
  observed timestamptz;
  response observatory_sync.http_response;
  code integer;
  verdict text;
  raw_body text;
  digest text;
  latest jsonb;
  tag text;
  measured timestamptz;
  k numeric;
  a numeric;
  stations numeric;
  failure text;
begin
  if not pg_try_advisory_xact_lock(351128,4) then return; end if;
  if pg_database_size(current_database())>=262144000 then
    raise exception using errcode='54000',message='observatory capacity guard: database >= 250 MiB';
  end if;
  perform set_config('http.curlopt_timeout_ms','10000',true);
  perform set_config('http.curlopt_connecttimeout_ms','3000',true);
  perform set_config('http.curlopt_followlocation','0',true);
  begin
    select * into response from observatory_sync.http_get(
      'https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json');
    observed:=clock_timestamp();
    code:=response.status;
    if code is null then
      verdict:='transport_error'; failure:='02000';
    elsif code<>200 then
      verdict:='http_error';
    elsif response.content is null or octet_length(response.content) not between 1 and 65536 then
      verdict:='invalid_size';
    else
      raw_body:=response.content;
      digest:=encode(sha256(convert_to(raw_body,'UTF8')),'hex');
      verdict:='invalid_payload';
      begin
        if jsonb_typeof(raw_body::jsonb)='array' then
          latest:=raw_body::jsonb->-1;
        end if;
        if jsonb_typeof(latest)='object'
           and jsonb_typeof(latest->'time_tag')='string'
           and jsonb_typeof(latest->'Kp')='number'
           and (latest->'a_running' is null or latest->'a_running'='null'::jsonb or jsonb_typeof(latest->'a_running')='number')
           and (latest->'station_count' is null or latest->'station_count'='null'::jsonb or jsonb_typeof(latest->'station_count')='number') then
          tag:=latest->>'time_tag';
          if tag ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]([.][0-9]+)?(Z|[+-]([01][0-9]|2[0-3]):[0-5][0-9])?$' then
            measured:=tag::timestamptz;
            k:=(latest->>'Kp')::numeric;
            a:=(latest->>'a_running')::numeric;
            stations:=(latest->>'station_count')::numeric;
            if measured<=observed and k between 0 and 9
               and (a is null or a>=0)
               and (stations is null or (stations between 0 and 9007199254740991 and trunc(stations)=stations)) then
              verdict:='available';
            end if;
          end if;
        end if;
      exception when data_exception then
        failure:=sqlstate;
      end;
    end if;
  exception when others then
    observed:=clock_timestamp();
    code:=null; verdict:='transport_error'; failure:=sqlstate;
    raw_body:=null; digest:=null;
  end;
  if verdict<>'available' then
    tag:=null; measured:=null; k:=null; a:=null; stations:=null;
  end if;
  insert into observatory_sync.noaa_kp_attempts values
    (started,observed,code,verdict,raw_body,digest,tag,measured,k,a,stations::bigint,failure);
end $$;
revoke all on function observatory_sync.collect_noaa_kp() from public,anon,authenticated,service_role;
commit;
