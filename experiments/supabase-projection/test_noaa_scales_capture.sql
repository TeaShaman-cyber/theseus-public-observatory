-- Offline tests only. Never run fixture writes on hosted data.
begin;
create or replace function observatory_sync.http_get(varchar)
returns observatory_sync.http_response language plpgsql as $$
declare r observatory_sync.http_response;
begin
 if $1 <> 'https://services.swpc.noaa.gov/products/noaa-scales.json' then
   raise exception 'unexpected destination';
 end if;
 select status,content into r from observatory_sync.fixture_http where day='scales';
 if r.status is null then raise exception using errcode='08006',message='fixture transport'; end if;
 return r;
end $$;
do $$
declare
 measured jsonb := '{"DateStamp":"2026-12-12","TimeStamp":"23:29:00","R":{"Scale":"0","MinorProb":null},"S":{"Scale":"0"},"G":{"Scale":"0"}}';
 forecast jsonb := '{"DateStamp":"2026-12-13","TimeStamp":"00:00:00","R":{"Scale":null,"MinorProb":"15"},"S":{"Scale":null,"Prob":"1"},"G":{"Scale":"0"}}';
 sample jsonb;
 r observatory_sync.noaa_scales_attempts%rowtype;
begin
 sample:=jsonb_build_object('0',measured,'-1',measured,'1',forecast,'2',forecast,'3',forecast);
 insert into observatory_sync.fixture_http values('scales',200,sample::text);
 perform observatory_sync.collect_noaa_scales();
 select * into r from observatory_sync.noaa_scales_attempts order by started_at desc limit 1;
 if r.outcome is distinct from 'available'
    or r.summary#>>'{current,R,Scale}' is distinct from '0'
    or r.summary#>>'{forecast,R,MinorProb}' is distinct from '15'
    or r.summary#>'{forecast,R,Scale}' is distinct from 'null'::jsonb
    or r.body::jsonb is distinct from sample
    or r.payload_sha256 is distinct from encode(sha256(convert_to(r.body,'UTF8')),'hex') then
   raise exception 'valid observed/current or raw custody rejected';
 end if;
 -- Forecast alone cannot masquerade as an observation.
 update observatory_sync.fixture_http set content=jsonb_build_object('1',forecast)::text where day='scales';
 perform observatory_sync.collect_noaa_scales();
 select * into r from observatory_sync.noaa_scales_attempts order by started_at desc limit 1;
 if r.outcome is distinct from 'invalid_payload' or r.summary is not null or r.body is null then
   raise exception 'forecast promoted or invalid body lost';
 end if;
 update observatory_sync.fixture_http set content=jsonb_build_object('0',jsonb_set(measured,'{R,Scale}','null'::jsonb))::text where day='scales';
 perform observatory_sync.collect_noaa_scales();
 select * into r from observatory_sync.noaa_scales_attempts order by started_at desc limit 1;
 if r.outcome is distinct from 'invalid_payload' or r.summary is not null then raise exception 'null measured scale accepted'; end if;
 update observatory_sync.fixture_http set content=jsonb_build_object('0',jsonb_set(measured,'{DateStamp}','"2026-02-30"'::jsonb))::text where day='scales';
 perform observatory_sync.collect_noaa_scales();
 select * into r from observatory_sync.noaa_scales_attempts order by started_at desc limit 1;
 if r.outcome is distinct from 'invalid_payload' then raise exception 'invalid calendar date accepted'; end if;
 update observatory_sync.fixture_http set content=jsonb_build_object('0',jsonb_set(measured,'{G,Scale}','"6"'::jsonb))::text where day='scales';
 perform observatory_sync.collect_noaa_scales();
 select * into r from observatory_sync.noaa_scales_attempts order by started_at desc limit 1;
 if r.outcome is distinct from 'invalid_payload' then raise exception 'out of range scale accepted'; end if;
 update observatory_sync.fixture_http set status=503,content='unavailable' where day='scales';
 perform observatory_sync.collect_noaa_scales();
 select * into r from observatory_sync.noaa_scales_attempts order by started_at desc limit 1;
 if r.outcome is distinct from 'http_error' or r.http_status is distinct from 503 or r.summary is not null or r.body is distinct from 'unavailable' then raise exception 'HTTP failure masked or lost'; end if;
 update observatory_sync.fixture_http set status=200,content=repeat('x',65537) where day='scales';
 perform observatory_sync.collect_noaa_scales();
 select * into r from observatory_sync.noaa_scales_attempts order by started_at desc limit 1;
 if r.outcome is distinct from 'invalid_size' or r.body is not null then raise exception 'size cap ignored'; end if;
 update observatory_sync.fixture_http set status=200,content='not JSON' where day='scales';
 perform observatory_sync.collect_noaa_scales();
 select * into r from observatory_sync.noaa_scales_attempts order by started_at desc limit 1;
 if r.outcome is distinct from 'invalid_payload' or r.body is distinct from 'not JSON' then raise exception 'invalid JSON evidence lost'; end if;
 update observatory_sync.fixture_http set status=null where day='scales';
 perform observatory_sync.collect_noaa_scales();
 select * into r from observatory_sync.noaa_scales_attempts order by started_at desc limit 1;
 if r.outcome is distinct from 'transport_error' or r.error_code is distinct from '08006' then raise exception 'transport failure lost'; end if;
 if (select count(*) from observatory_sync.noaa_scales_attempts)<>9 then raise exception 'attempt count wrong'; end if;
 if has_table_privilege('anon','observatory_sync.noaa_scales_attempts','select') or has_table_privilege('service_role','observatory_sync.noaa_scales_attempts','select') or has_function_privilege('authenticated','observatory_sync.collect_noaa_scales()','execute') then raise exception 'unexpected access'; end if;
end $$;
rollback;
