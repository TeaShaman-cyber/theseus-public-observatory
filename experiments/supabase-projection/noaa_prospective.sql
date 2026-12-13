-- #120: small, private, time-stamped NOAA prospective evidence.
begin;
create table observatory_sync.noaa_prospective_attempts (
 source text not null check(source in ('kp_forecast','forecast_bulletin','propagated_wind')),
 started_at timestamptz not null,
 observed_at timestamptz not null check(observed_at>=started_at),
 http_status integer check(http_status between 100 and 599),
 outcome text not null check(outcome in ('available','no_future_targets','received_unvalidated','http_error','transport_error','invalid_size','invalid_payload')),
 body text check(octet_length(body) between 1 and 65536),
 payload_sha256 text,
 summary jsonb,
 error_code text,
 primary key(source,started_at),
 check((body is null)=(payload_sha256 is null)),
 check(body is null or payload_sha256=encode(sha256(convert_to(body,'UTF8')),'hex')),
 check((outcome in ('available','no_future_targets','received_unvalidated'))=(summary is not null)),
 check(summary is null or (http_status=200 and body is not null and jsonb_typeof(summary)='object')),
 check(outcome not in ('available','no_future_targets') or source='kp_forecast')
);
alter table observatory_sync.noaa_prospective_attempts enable row level security;
revoke all on observatory_sync.noaa_prospective_attempts from public,anon,authenticated,service_role;

create function observatory_sync.reject_noaa_prospective_mutation()
returns trigger language plpgsql security invoker set search_path='' as $$
begin
 raise exception using errcode='42501',message='append-only NOAA prospective receipts';
end $$;
create trigger noaa_prospective_append_only before update or delete or truncate
 on observatory_sync.noaa_prospective_attempts for each statement
 execute function observatory_sync.reject_noaa_prospective_mutation();

create function observatory_sync.parse_noaa_prospective(p_source text, raw_body text, receipt_at timestamptz)
returns jsonb language plpgsql stable security invoker set search_path='' set timezone='UTC' as $$
declare
 data jsonb;
 item jsonb;
 tag text;
 target_at timestamptz;
 propagated_at timestamptz;
 latest_at timestamptz;
 latest_propagated_at timestamptz;
 seen timestamptz[]:='{}';
 future_targets jsonb:='[]';
 kp numeric;
 fields text[];
 n integer:=0;
 complete_n integer:=0;
 i integer;
begin
 if p_source='forecast_bulletin' then
   if split_part(raw_body,E'\n',1)<>':Product: 3-Day Forecast' then
     raise exception using errcode='22023',message='unexpected bulletin product';
   end if;
   fields:=regexp_match(split_part(raw_body,E'\n',2),
     '^:Issued: ([0-9]{4}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) ([0-9]{2}) ([01][0-9]|2[0-3])([0-5][0-9]) UTC$');
   if fields is null then raise exception using errcode='22023',message='invalid bulletin issuance'; end if;
   target_at:=make_timestamptz(fields[1]::integer,
     array_position(array['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'],fields[2]),
     fields[3]::integer,fields[4]::integer,fields[5]::integer,0,'UTC');
   if target_at>receipt_at then raise exception using errcode='22023',message='future issuance'; end if;
   -- Header validated only; no linkage to a different JSON response.
   return jsonb_build_object('issued_at',target_at);
 end if;
 data:=raw_body::jsonb;
 if jsonb_typeof(data) is distinct from 'array' then
   raise exception using errcode='22023',message='expected NOAA array';
 end if;
 if jsonb_array_length(data) not between 1 and 128 then
   raise exception using errcode='22023',message='unexpected NOAA row count';
 end if;
 if p_source='kp_forecast' then
   for item in select value from jsonb_array_elements(data) loop
     if jsonb_typeof(item) is distinct from 'object' or
        coalesce(item->>'observed','') not in ('observed','estimated','predicted') then
       raise exception using errcode='22023',message='unknown forecast row class';
     end if;
     if item->>'observed'<>'predicted' then continue; end if;
     tag:=item->>'time_tag';
     if coalesce(tag,'') !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T(00|03|06|09|12|15|18|21):00:00$'
        or jsonb_typeof(item->'kp') is distinct from 'number' then
       raise exception using errcode='22023',message='invalid forecast row';
     end if;
     target_at:=tag::timestamptz;
     kp:=(item->>'kp')::numeric;
     if kp not between 0 and 9 or target_at=any(seen) then
       raise exception using errcode='22023',message='invalid or duplicate forecast';
     end if;
     seen:=array_append(seen,target_at);
     if target_at>receipt_at then
       future_targets:=future_targets||jsonb_build_array(jsonb_build_object('target_at',target_at,'kp',kp));
     end if;
   end loop;
   return jsonb_build_object('future_targets',future_targets);
 elsif p_source='propagated_wind' then
   if data->0 is distinct from
     '["time_tag","speed","density","temperature","bx","by","bz","bt","vx","vy","vz","propagated_time_tag"]'::jsonb
     or jsonb_array_length(data)<2 then
     raise exception using errcode='22023',message='unexpected wind header';
   end if;
   for item in select value from jsonb_array_elements(data) with ordinality as x(value,ordinality) where ordinality>1 loop
     if jsonb_typeof(item) is distinct from 'array' then
       raise exception using errcode='22023',message='invalid wind row';
     end if;
     if jsonb_array_length(item)<>12 then raise exception using errcode='22023',message='invalid wind width'; end if;
     tag:=item->>0;
     if coalesce(tag,'') !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T([01][0-9]|2[0-3]):[0-5][0-9]:00Z$' then
       raise exception using errcode='22023',message='invalid measurement tag';
     end if;
     target_at:=tag::timestamptz;
     if target_at>receipt_at or target_at=any(seen) then
       raise exception using errcode='22023',message='future or duplicate measurement tag';
     end if;
     seen:=array_append(seen,target_at);
     propagated_at:=null;
     if item->11<>'null'::jsonb then
       tag:=item->>11;
       if coalesce(tag,'') !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}T([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]Z$' then
         raise exception using errcode='22023',message='invalid propagated tag';
       end if;
       propagated_at:=tag::timestamptz;
     end if;
     for i in 1..10 loop
       if jsonb_typeof(item->i) not in ('number','null') then
         raise exception using errcode='22023',message='invalid wind field type';
       end if;
     end loop;
     n:=n+1;
     if jsonb_typeof(item->1)='number' and jsonb_typeof(item->2)='number' and jsonb_typeof(item->6)='number' then
       complete_n:=complete_n+1;
     end if;
     if latest_at is null or target_at>latest_at then
       latest_at:=target_at;
       latest_propagated_at:=propagated_at;
     end if;
   end loop;
   -- Only structural evidence. Coordinate frame and scientific validity are not established.
   return jsonb_build_object('rows',n,'complete_speed_density_bz_rows',complete_n,
     'latest_measurement_tag',latest_at,'latest_propagated_tag',latest_propagated_at);
 end if;
 raise exception using errcode='22023',message='unknown NOAA source';
end $$;

create function observatory_sync.collect_noaa_prospective(p_source text)
returns void language plpgsql security invoker set search_path='' set timezone='UTC' as $$
declare
 started timestamptz:=clock_timestamp();
 observed timestamptz;
 response observatory_sync.http_response;
 url text;
 code integer;
 verdict text;
 raw_body text;
 digest text;
 details jsonb;
 failure text;
 lock_key integer;
begin
 case p_source
 when 'kp_forecast' then
   url:='https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json'; lock_key:=1201;
 when 'forecast_bulletin' then
   url:='https://services.swpc.noaa.gov/text/3-day-forecast.txt'; lock_key:=1202;
 when 'propagated_wind' then
   url:='https://services.swpc.noaa.gov/products/geospace/propagated-solar-wind-1-hour.json'; lock_key:=1203;
 else raise exception using errcode='22023',message='unknown NOAA source';
 end case;
 if not pg_try_advisory_xact_lock(351128,lock_key) then
   raise exception using errcode='55P03',message='NOAA source already collecting';
 end if;
 if pg_database_size(current_database())>=262144000 then
   raise exception using errcode='54000',message='observatory capacity guard: database >= 250 MiB';
 end if;
 perform set_config('http.curlopt_timeout_ms','10000',true);
 perform set_config('http.curlopt_connecttimeout_ms','3000',true);
 perform set_config('http.curlopt_followlocation','0',true);
 begin
   select * into response from observatory_sync.http_get(url);
 exception when others then
   failure:=sqlstate;
 end;
 observed:=clock_timestamp();
 code:=response.status;
 if failure is not null or code is null then
   verdict:='transport_error'; failure:=coalesce(failure,'02000');
 elsif code<>200 then
   verdict:='http_error';
 elsif response.content is null or octet_length(response.content) not between 1 and 65536 then
   verdict:='invalid_size';
 else
   raw_body:=response.content;
   digest:=encode(sha256(convert_to(raw_body,'UTF8')),'hex');
   begin
     details:=observatory_sync.parse_noaa_prospective(p_source,raw_body,observed);
     verdict:=case when p_source<>'kp_forecast' then 'received_unvalidated'
                   when jsonb_array_length(details->'future_targets')=0 then 'no_future_targets'
                   else 'available' end;
   exception when data_exception then
     verdict:='invalid_payload'; failure:=sqlstate; details:=null;
   end;
 end if;
 insert into observatory_sync.noaa_prospective_attempts
   (source,started_at,observed_at,http_status,outcome,body,payload_sha256,summary,error_code)
 values(p_source,started,observed,code,verdict,raw_body,digest,details,failure);
end $$;
revoke all on function observatory_sync.reject_noaa_prospective_mutation(),
 observatory_sync.parse_noaa_prospective(text,text,timestamptz),
 observatory_sync.collect_noaa_prospective(text) from public,anon,authenticated,service_role;
commit;
