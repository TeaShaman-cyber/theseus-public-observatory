-- Derived operational report; original receipt_coverage v1 remains unchanged.
begin;
-- Versioned admission evidence for the current physical episodes only.
-- Earlier magnetic pilot is outside this manifest. Update by reviewed migration
-- when job identity, cadence or admission window changes.
create function observatory_sync.physical_schedule_episodes()
returns table(stream_id text,source_id text,job_id bigint,period interval,first_due timestamptz,active_until timestamptz,window_lag interval)
language sql immutable security invoker set search_path='' as $$
 select * from (values
 ('noaa:kp','kp',10::bigint,interval '1 hour','2026-12-12 23:23Z'::timestamptz,null::timestamptz,null::interval),
 ('noaa:scales','scales',11::bigint,interval '1 hour','2026-12-13 00:29Z'::timestamptz,null::timestamptz,null::interval),
 ('magnetic:irt:fresh','irt',9::bigint,interval '6 hours','2026-12-13 00:17Z'::timestamptz,'2026-12-19 21:47:21.386681Z'::timestamptz,interval '6 hours'),
 ('magnetic:irt:revisit','irt',9::bigint,interval '6 hours','2026-12-13 00:17Z'::timestamptz,'2026-12-19 21:47:21.386681Z'::timestamptz,interval '78 hours'),
 ('magnetic:kak:fresh','kak',9::bigint,interval '6 hours','2026-12-13 00:17Z'::timestamptz,'2026-12-19 21:47:21.386681Z'::timestamptz,interval '6 hours'),
 ('magnetic:kak:revisit','kak',9::bigint,interval '6 hours','2026-12-13 00:17Z'::timestamptz,'2026-12-19 21:47:21.386681Z'::timestamptz,interval '78 hours')
 ) v;
$$;

create function observatory_sync.operational_coverage(
 p_start timestamptz,p_end timestamptz,p_as_of timestamptz
) returns jsonb language plpgsql volatile security invoker
set search_path='' set timezone='UTC' as $$
declare
 base jsonb;
 physical jsonb;
 grace constant interval := interval '10 minutes';
 epoch constant timestamptz := '2000-01-01 00:00Z';
begin
 -- Inherit the existing bounded UTC interval and wall-clock validation.
 base:=observatory_sync.receipt_coverage(p_start,p_end,p_as_of);
 with streams as (
   select * from observatory_sync.physical_schedule_episodes()
 ), due as (
   select s.*,g.due_at
   from streams s cross join lateral generate_series(
     greatest(s.first_due,date_bin(s.period,p_start,s.first_due)),
     p_end-grace,s.period) as g(due_at)
   where g.due_at>=p_start and (s.active_until is null or g.due_at<s.active_until)
 ), evidence as (
   select 'kp'::text as source_id,started_at,observed_at,outcome,null::timestamptz as window_start
     from observatory_sync.noaa_kp_attempts
     where started_at>=p_start and started_at<p_end and observed_at<=p_as_of
   union all
   select 'scales',started_at,observed_at,outcome,null::timestamptz
     from observatory_sync.noaa_scales_attempts
     where started_at>=p_start and started_at<p_end and observed_at<=p_as_of
   union all
   select station,captured_at,captured_at,outcome,window_start
     from observatory_sync.magnetic_attempts
     where captured_at>=p_start and captured_at<p_end and captured_at<=p_as_of
 ), matched as (
   select d.stream_id,d.due_at,e.started_at,e.observed_at,e.outcome,
     exists(select 1 from cron.job_run_details c
       where c.jobid=d.job_id and c.status='succeeded'
         and c.start_time>=d.due_at and c.start_time<d.due_at+grace
         and c.start_time<=e.started_at and c.end_time>=e.observed_at
         and c.end_time<=p_as_of) as confirmed
   from due d left join evidence e on e.source_id=d.source_id
     and e.started_at>=d.due_at and e.observed_at<d.due_at+grace
     and (d.window_lag is null or e.window_start=date_bin(interval '6 hours',d.due_at,epoch)-d.window_lag)
 ), per_due as (
   select stream_id,due_at,count(started_at) as receipts,
     count(*) filter(where outcome not in ('available','received_unvalidated')) as failed_receipts,
     coalesce(bool_or(outcome='available'),false) as usable,
     coalesce(bool_or(outcome='received_unvalidated'),false) as unvalidated,
     bool_or(confirmed) as confirmed,
     max(observed_at) as latest,
     max(observed_at) filter(where outcome='available') as latest_usable
   from matched group by stream_id,due_at
 ), summary as (
   select s.stream_id,s.job_id,s.period,s.first_due,s.active_until,s.window_lag,
     count(p.due_at) as expected_bins,count(*) filter(where p.receipts>0) as recorded_bins,
     count(*) filter(where p.receipts=0) as missing_bins,
     count(*) filter(where p.usable) as usable_bins,
     count(*) filter(where p.unvalidated) as unvalidated_bins,
     count(*) filter(where p.receipts>0 and not p.usable and not p.unvalidated) as failed_only_bins,
     count(*) filter(where p.confirmed) as confirmed_bins,
     coalesce(sum(p.receipts),0) as receipts,coalesce(sum(p.failed_receipts),0) as failed_receipts,
     max(p.latest) as latest_receipt_at,max(p.latest_usable) as latest_usable_at,
     coalesce(jsonb_agg(jsonb_build_object('start',p.due_at,'end',p.due_at+grace)
       order by p.due_at) filter(where p.receipts=0),'[]'::jsonb) as missing_ranges
   from streams s left join per_due p using(stream_id)
   group by s.stream_id,s.job_id,s.period,s.first_due,s.active_until,s.window_lag
 )
 select jsonb_agg(jsonb_build_object(
   'stream_id',stream_id,'basis','documented due tick with 10-minute receipt window',
   'job_id',job_id,'bin_seconds',extract(epoch from period),
   'first_due',first_due,'active_until',active_until,'window_lag_seconds',extract(epoch from window_lag),
   'expected_bins',expected_bins,'recorded_bins',recorded_bins,'missing_bins',missing_bins,
   'usable_bins',case when window_lag is null then usable_bins end,
   'received_unvalidated_bins',case when window_lag is not null then unvalidated_bins end,
   'failed_only_bins',failed_only_bins,'receipts',receipts,'failed_receipts',failed_receipts,
   'confirmed_scheduled_bins',confirmed_bins,
   'unconfirmed_recorded_bins',recorded_bins-confirmed_bins,
   'latest_receipt_at',latest_receipt_at,'latest_usable_at',latest_usable_at,
   'missing_ranges',missing_ranges
 ) order by stream_id) into physical from summary;
 return base || jsonb_build_object(
   'schema_version',2,
   'scope','legacy nominal receipt bins plus documented physical due windows; not proof of scientific validity or historical publication availability',
   'physical_activation_history','current documented episodes only; earlier pilot and receipts outside due windows excluded; absence of cron proof is not proof of no execution',
   'streams',(base->'streams')||physical
 );
end $$;
revoke all on function observatory_sync.physical_schedule_episodes(),observatory_sync.operational_coverage(timestamptz,timestamptz,timestamptz) from public,anon,authenticated,service_role;
commit;
