-- Offline fixture, never execute against production.
begin;
create or replace function observatory_sync.http_get(varchar)
returns observatory_sync.http_response language plpgsql as $$
declare r observatory_sync.http_response; key text;
begin
 key:=case $1
 when 'https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json' then 'kp_forecast'
 when 'https://services.swpc.noaa.gov/text/3-day-forecast.txt' then 'forecast_bulletin'
 when 'https://services.swpc.noaa.gov/products/geospace/propagated-solar-wind-1-hour.json' then 'propagated_wind'
 end;
 if key is null then raise exception 'unexpected destination'; end if;
 select status,content into r from observatory_sync.fixture_http where day=key;
 if r.status is null then raise exception using errcode='08006',message='fixture timeout'; end if;
 return r;
end $$;
do $$
declare
 now_at timestamptz:=clock_timestamp();
 future_tag text:=to_char(date_trunc('day',now_at at time zone 'UTC')+interval '1 day','YYYY-MM-DD"T"HH24:MI:SS');
 past_tag text:=to_char(date_trunc('day',now_at at time zone 'UTC')-interval '1 day','YYYY-MM-DD"T"HH24:MI:SS');
 wind_tag text:=to_char(date_trunc('minute',now_at at time zone 'UTC')-interval '5 minutes','YYYY-MM-DD"T"HH24:MI:SS"Z"');
 arrival_tag text:=to_char(date_trunc('minute',now_at at time zone 'UTC')+interval '50 minutes','YYYY-MM-DD"T"HH24:MI:SS"Z"');
 forecast text; wind text; bulletin text;
 r record;
begin
 forecast:=jsonb_build_array(
  jsonb_build_object('time_tag',past_tag,'kp',2,'observed','predicted'),
  jsonb_build_object('time_tag',future_tag,'kp',0,'observed','predicted'),
  jsonb_build_object('time_tag',replace(future_tag,'T00:','T03:'),'kp',8,'observed','estimated'))::text;
 insert into observatory_sync.fixture_http values('kp_forecast',200,forecast);
 perform observatory_sync.collect_noaa_prospective('kp_forecast');
 select * into r from observatory_sync.noaa_prospective_attempts order by started_at desc limit 1;
 if r.outcome is distinct from 'available' or jsonb_array_length(r.summary->'future_targets')<>1
 or r.summary#>>'{future_targets,0,kp}' is distinct from '0'
 or r.summary ? 'issued_at' or r.payload_sha256<>encode(sha256(convert_to(forecast,'UTF8')),'hex') then
  raise exception 'forecast custody or future-only semantics failed';
 end if;
 update observatory_sync.fixture_http set content=replace(forecast,'"kp": 0','"kp": 4') where day='kp_forecast';
 perform observatory_sync.collect_noaa_prospective('kp_forecast');
 if (select count(distinct payload_sha256) from observatory_sync.noaa_prospective_attempts where source='kp_forecast')<>2 then
  raise exception 'forecast revision lost';
 end if;
 update observatory_sync.fixture_http set content=jsonb_build_array(jsonb_build_object('time_tag',past_tag,'kp',2,'observed','predicted'))::text where day='kp_forecast';
 perform observatory_sync.collect_noaa_prospective('kp_forecast');
 select * into r from observatory_sync.noaa_prospective_attempts order by started_at desc limit 1;
 if r.outcome<>'no_future_targets' then raise exception 'past prediction promoted'; end if;
 update observatory_sync.fixture_http set content=jsonb_build_array(jsonb_build_object('time_tag',future_tag,'kp','0','observed','predicted'))::text where day='kp_forecast';
 perform observatory_sync.collect_noaa_prospective('kp_forecast');
 select * into r from observatory_sync.noaa_prospective_attempts order by started_at desc limit 1;
 if r.outcome<>'invalid_payload' or r.summary is not null then raise exception 'malformed Kp accepted'; end if;
 update observatory_sync.fixture_http set content=(forecast::jsonb||jsonb_build_array(forecast::jsonb->1))::text where day='kp_forecast';
 perform observatory_sync.collect_noaa_prospective('kp_forecast');
 select * into r from observatory_sync.noaa_prospective_attempts order by started_at desc limit 1;
 if r.outcome<>'invalid_payload' then raise exception 'duplicate target accepted'; end if;
 bulletin:=':Product: 3-Day Forecast'||chr(10)||':Issued: 2026 Jan 01 0030 UTC'||chr(10)||'# NOAA fixture';
 insert into observatory_sync.fixture_http values('forecast_bulletin',200,bulletin);
 perform observatory_sync.collect_noaa_prospective('forecast_bulletin');
 select * into r from observatory_sync.noaa_prospective_attempts order by started_at desc limit 1;
 if r.outcome<>'received_unvalidated' or (r.summary->>'issued_at')::timestamptz<>'2026-01-01 00:30Z'::timestamptz then
  raise exception 'bulletin issuance lost';
 end if;
 wind:=jsonb_build_array(
 '["time_tag","speed","density","temperature","bx","by","bz","bt","vx","vy","vz","propagated_time_tag"]'::jsonb,
 jsonb_build_array(wind_tag,330,1.05,40000,-1,2,-3,4,-330,8,16,arrival_tag))::text;
 insert into observatory_sync.fixture_http values('propagated_wind',200,wind);
 perform observatory_sync.collect_noaa_prospective('propagated_wind');
 select * into r from observatory_sync.noaa_prospective_attempts order by started_at desc limit 1;
 if r.outcome<>'received_unvalidated' or (r.summary->>'latest_measurement_tag')::timestamptz<>wind_tag::timestamptz
 or (r.summary->>'latest_propagated_tag')::timestamptz<>arrival_tag::timestamptz then
  raise exception 'wind timestamps conflated';
 end if;
 update observatory_sync.fixture_http set content=replace(wind,'"speed"','"other"') where day='propagated_wind';
 perform observatory_sync.collect_noaa_prospective('propagated_wind');
 select * into r from observatory_sync.noaa_prospective_attempts order by started_at desc limit 1;
 if r.outcome<>'invalid_payload' then raise exception 'wind column drift accepted'; end if;
 update observatory_sync.fixture_http set status=503 where day='propagated_wind';
 perform observatory_sync.collect_noaa_prospective('propagated_wind');
 select * into r from observatory_sync.noaa_prospective_attempts order by started_at desc limit 1;
 if r.outcome<>'http_error' or r.summary is not null then raise exception 'HTTP failure masked'; end if;
 update observatory_sync.fixture_http set status=200,content=repeat('x',65537) where day='propagated_wind';
 perform observatory_sync.collect_noaa_prospective('propagated_wind');
 select * into r from observatory_sync.noaa_prospective_attempts order by started_at desc limit 1;
 if r.outcome<>'invalid_size' or r.body is not null then raise exception 'size cap bypassed'; end if;
 update observatory_sync.fixture_http set status=null where day='propagated_wind';
 perform observatory_sync.collect_noaa_prospective('propagated_wind');
 select * into r from observatory_sync.noaa_prospective_attempts order by started_at desc limit 1;
 if r.outcome<>'transport_error' or r.error_code<>'08006' then raise exception 'transport failure lost'; end if;
 begin
  update observatory_sync.noaa_prospective_attempts set outcome='http_error';
  raise exception 'receipt mutation accepted';
 exception when insufficient_privilege then null;
 end;
 begin
  perform observatory_sync.collect_noaa_prospective('unsupported');
  raise exception 'unknown source accepted';
 exception when invalid_parameter_value then null;
 end;
 if has_table_privilege('anon','observatory_sync.noaa_prospective_attempts','select')
 or has_function_privilege('service_role','observatory_sync.collect_noaa_prospective(text)','execute') then raise exception 'unexpected access'; end if;
end $$;
rollback;
