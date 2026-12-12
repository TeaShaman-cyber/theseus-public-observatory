-- Offline fixture, never execute against production.
begin;
create or replace function observatory_sync.http_get(varchar)
returns observatory_sync.http_response language plpgsql as $$
declare r observatory_sync.http_response;
begin
 if $1 <> 'https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json' then
   raise exception 'unexpected destination';
 end if;
 select status,content into r from observatory_sync.fixture_http where day='noaa';
 if r.status is null then raise exception using errcode='08006',message='fixture timeout'; end if;
 return r;
end $$;
do $$
declare r observatory_sync.noaa_kp_attempts%rowtype;
begin
 insert into observatory_sync.fixture_http values('noaa',200,
 '[{"time_tag":"2026-01-01T00:00:00","Kp":0,"a_running":0,"station_count":8}]');
 perform observatory_sync.collect_noaa_kp();
 select * into r from observatory_sync.noaa_kp_attempts order by started_at desc limit 1;
 if r.outcome is distinct from 'available' or r.kp is distinct from 0
    or r.measured_at is distinct from '2026-01-01T00:00:00Z'::timestamptz
    or r.station_count is distinct from 8
    or r.payload_sha256 is distinct from encode(sha256(convert_to(r.body,'UTF8')),'hex') then
   raise exception 'valid zero or custody failed';
 end if;
 update observatory_sync.fixture_http set content='[{"time_tag":"2026-01-01T00:00:00","Kp":4},{"time_tag":"2026-01-01T03:00:00","Kp":"5"}]' where day='noaa';
 perform observatory_sync.collect_noaa_kp();
 select * into r from observatory_sync.noaa_kp_attempts order by started_at desc limit 1;
 if r.outcome is distinct from 'invalid_payload' or r.kp is not null or r.body is null then
   raise exception 'malformed latest row substituted or lost';
 end if;
 update observatory_sync.fixture_http set content='[{"time_tag":"2099-01-01T00:00:00","Kp":3}]' where day='noaa';
 perform observatory_sync.collect_noaa_kp();
 select * into r from observatory_sync.noaa_kp_attempts order by started_at desc limit 1;
 if r.outcome is distinct from 'invalid_payload' or r.measured_at is not null then raise exception 'future tag accepted'; end if;
 update observatory_sync.fixture_http set status=503 where day='noaa';
 perform observatory_sync.collect_noaa_kp();
 select * into r from observatory_sync.noaa_kp_attempts order by started_at desc limit 1;
 if r.outcome is distinct from 'http_error' or r.kp is not null or r.http_status is distinct from 503 then raise exception 'HTTP failure masked'; end if;
 update observatory_sync.fixture_http set status=200,content=repeat('x',65537) where day='noaa';
 perform observatory_sync.collect_noaa_kp();
 select * into r from observatory_sync.noaa_kp_attempts order by started_at desc limit 1;
 if r.outcome is distinct from 'invalid_size' or r.body is not null then raise exception 'body cap bypassed'; end if;
 update observatory_sync.fixture_http set content='[{"time_tag":"2026-02-30T00:00:00","Kp":1}]' where day='noaa';
 perform observatory_sync.collect_noaa_kp();
 select * into r from observatory_sync.noaa_kp_attempts order by started_at desc limit 1;
 if r.outcome is distinct from 'invalid_payload' then raise exception 'invalid date accepted'; end if;
 update observatory_sync.fixture_http set status=null where day='noaa';
 perform observatory_sync.collect_noaa_kp();
 select * into r from observatory_sync.noaa_kp_attempts order by started_at desc limit 1;
 if r.outcome is distinct from 'transport_error' or r.error_code is distinct from '08006' or r.body is not null then raise exception 'transport failure lost'; end if;
 update observatory_sync.fixture_http set status=200,content='[{"time_tag":"2026-01-01T00:00:00","Kp":1.67}]' where day='noaa';
 perform observatory_sync.collect_noaa_kp();
 select * into r from observatory_sync.noaa_kp_attempts order by started_at desc limit 1;
 if r.outcome is distinct from 'available' or r.kp is distinct from 1.67 or r.a_running is not null or r.station_count is not null then raise exception 'revision or optional fields lost'; end if;
 if (select count(*) from observatory_sync.noaa_kp_attempts where outcome='available' and measured_at='2026-01-01T00:00:00Z'::timestamptz)<>2 then raise exception 'revision overwritten'; end if;
 if (select count(*) from observatory_sync.noaa_kp_attempts)<>8 then raise exception 'receipt lost'; end if;
 if has_table_privilege('anon','observatory_sync.noaa_kp_attempts','select') or has_table_privilege('service_role','observatory_sync.noaa_kp_attempts','select') or has_function_privilege('authenticated','observatory_sync.collect_noaa_kp()','execute') then raise exception 'unexpected access'; end if;
end $$;
rollback;
