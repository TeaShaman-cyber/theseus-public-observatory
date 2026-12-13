-- One-time operator action after live acceptance of all three fixed stations.
-- Seven-day pilot, staggered requests to the same service.
select cron.schedule(job_name,cadence,
 format($job$do $body$ begin
 if clock_timestamp() >= %L::timestamptz then
   perform cron.unschedule(%L);
 else
   perform observatory_sync.collect_giro(%L);
 end if;
 end $body$;$job$,statement_timestamp()+interval '7 days',job_name,station))
from (values
 ('observatory-giro-jr055','9,39 * * * *','JR055'),
 ('observatory-giro-mz152','10,40 * * * *','MZ152'),
 ('observatory-giro-tr169','12,42 * * * *','TR169')
) as jobs(job_name,cadence,station);
