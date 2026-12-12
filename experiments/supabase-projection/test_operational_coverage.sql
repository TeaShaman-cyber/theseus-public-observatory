-- Offline fixture only. Verify activation manifest, then substitute past fixture episodes.
begin;
do $$
begin
 if (select count(*) from observatory_sync.physical_schedule_episodes())<>6
    or not exists(select 1 from observatory_sync.physical_schedule_episodes() where stream_id='noaa:scales' and first_due='2026-12-13 00:29Z'::timestamptz)
    or not exists(select 1 from observatory_sync.physical_schedule_episodes() where stream_id='magnetic:kak:fresh' and active_until='2026-12-19 21:47:21.386681Z'::timestamptz) then
   raise exception 'incorrect current activation manifest';
 end if;
end $$;
create or replace function observatory_sync.physical_schedule_episodes()
returns table(stream_id text,source_id text,job_id bigint,period interval,first_due timestamptz,active_until timestamptz,window_lag interval)
language sql immutable security invoker set search_path='' as $$
 select * from (values
 ('noaa:kp','kp',10::bigint,interval '1 hour','2026-01-01 01:23Z'::timestamptz,null::timestamptz,null::interval),
 ('noaa:scales','scales',11::bigint,interval '1 hour','2026-01-01 02:29Z'::timestamptz,null::timestamptz,null::interval),
 ('magnetic:irt:fresh','irt',9::bigint,interval '6 hours','2026-01-01 00:17Z'::timestamptz,'2026-01-01 06:00Z'::timestamptz,interval '6 hours'),
 ('magnetic:irt:revisit','irt',9::bigint,interval '6 hours','2026-01-01 00:17Z'::timestamptz,'2026-01-01 06:00Z'::timestamptz,interval '78 hours'),
 ('magnetic:kak:fresh','kak',9::bigint,interval '6 hours','2026-01-01 00:17Z'::timestamptz,'2026-01-01 06:00Z'::timestamptz,interval '6 hours'),
 ('magnetic:kak:revisit','kak',9::bigint,interval '6 hours','2026-01-01 00:17Z'::timestamptz,'2026-01-01 06:00Z'::timestamptz,interval '78 hours')
 ) v;
$$;
insert into observatory_sync.noaa_kp_attempts(started_at,observed_at,http_status,outcome,body,payload_sha256,source_time_tag,measured_at,kp)
select at,at+interval '1 second',200,'available','fixture',encode(sha256(convert_to('fixture','UTF8')),'hex'),'2026-01-01T00:00:00','2026-01-01 00:00Z'::timestamptz,1.67
from unnest(array['2026-01-01 00:23Z','2026-01-01 01:23:01Z','2026-01-01 01:24Z']::timestamptz[]) t(at);
insert into observatory_sync.noaa_kp_attempts(started_at,observed_at,http_status,outcome)
values('2026-01-01 02:23Z','2026-01-01 02:23:01Z',503,'http_error');
insert into cron.job_run_details(jobid,runid,status,start_time,end_time) values
(10,1,'succeeded','2026-01-01 01:23Z','2026-01-01 01:23:05Z'),
(9,2,'succeeded','2026-01-01 00:17Z','2026-01-01 00:18Z'),
(11,3,'succeeded','2026-01-01 02:29Z','2026-01-01 02:30Z');
select observatory_sync.record_magnetic_capture('kak','2025-12-31 18:00Z','2026-01-01 00:17:05Z',200,'fixture raw',null);
select observatory_sync.record_magnetic_capture('kak','2025-12-28 18:00Z','2026-01-01 00:17:06Z',400,'fixture error',null);
select observatory_sync.record_magnetic_capture('irt','2025-12-31 18:00Z','2026-01-01 00:17:07Z',400,'fixture error',null);
select observatory_sync.record_magnetic_capture('kak','2026-01-01 00:00Z','2026-01-01 06:17:05Z',200,'late after expiry',null);
do $$
declare report jsonb; s jsonb;
begin
 report:=observatory_sync.operational_coverage('2026-01-01 00:00Z','2026-01-01 08:00Z','2026-01-01 08:00Z');
 if jsonb_array_length(report->'streams')<>25 then raise exception 'not a combined report'; end if;
 select value into s from jsonb_array_elements(report->'streams') where value->>'stream_id'='noaa:kp';
 if not coalesce(s @> '{"expected_bins":7,"recorded_bins":2,"usable_bins":1,"failed_only_bins":1,"missing_bins":5,"receipts":3,"confirmed_scheduled_bins":1}'::jsonb,false) then raise exception 'kp counts: %',s; end if;
 select value into s from jsonb_array_elements(report->'streams') where value->>'stream_id'='noaa:scales';
 if not coalesce(s @> '{"expected_bins":6,"recorded_bins":0,"missing_bins":6,"confirmed_scheduled_bins":0}'::jsonb,false) then raise exception 'green cron without receipt counted: %',s; end if;
 select value into s from jsonb_array_elements(report->'streams') where value->>'stream_id'='magnetic:kak:fresh';
 if not coalesce(s @> '{"expected_bins":1,"recorded_bins":1,"received_unvalidated_bins":1,"usable_bins":null,"confirmed_scheduled_bins":1,"receipts":1}'::jsonb,false) then raise exception 'raw received, expiry or validity wrong: %',s; end if;
 select value into s from jsonb_array_elements(report->'streams') where value->>'stream_id'='magnetic:kak:revisit';
 if not coalesce(s @> '{"expected_bins":1,"recorded_bins":1,"failed_only_bins":1,"received_unvalidated_bins":0}'::jsonb,false) then raise exception 'revisit not separate: %',s; end if;
 select value into s from jsonb_array_elements(report->'streams') where value->>'stream_id'='magnetic:irt:revisit';
 if not coalesce(s @> '{"expected_bins":1,"recorded_bins":0,"missing_bins":1}'::jsonb,false) then raise exception 'missing revisit: %',s; end if;
 report:=observatory_sync.operational_coverage('2025-12-31 00:00Z','2026-01-01 00:00Z','2026-01-01 00:00Z');
 if exists(select 1 from jsonb_array_elements(report->'streams') v where v->>'stream_id' like 'noaa:%' and (v->>'expected_bins')::int<>0) then raise exception 'preactivation bins counted'; end if;
 if has_function_privilege('anon','observatory_sync.operational_coverage(timestamptz,timestamptz,timestamptz)','execute') or has_function_privilege('service_role','observatory_sync.physical_schedule_episodes()','execute') then raise exception 'unexpected grants'; end if;
end $$;
rollback;
