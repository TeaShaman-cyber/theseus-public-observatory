-- One-time operator action after all three live captures are verified.
-- Independent seven-day pilot; each job self-unschedules on expiry.
select cron.schedule(
 job_name, cadence,
 format($job$do $body$ begin
 if clock_timestamp() >= %L::timestamptz then
   perform cron.unschedule(%L);
 else
   perform observatory_sync.collect_noaa_prospective(%L);
 end if;
 end $body$;$job$,statement_timestamp()+interval '7 days',job_name,source_id))
from (values
 ('observatory-noaa-kp-forecast','11 */3 * * *','kp_forecast'),
 ('observatory-noaa-forecast-bulletin','13 */3 * * *','forecast_bulletin'),
 ('observatory-noaa-propagated-wind','4,34 * * * *','propagated_wind')
) as jobs(job_name,cadence,source_id);
