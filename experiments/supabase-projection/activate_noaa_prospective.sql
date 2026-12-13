-- One-time operator action after all three live captures are verified.
-- Independent seven-day pilot; each job self-unschedules on expiry.
select cron.schedule(
 'observatory-noaa-kp-forecast','11 */3 * * *',
 format($job$do $body$ begin
 if clock_timestamp() >= %L::timestamptz then
   perform cron.unschedule('observatory-noaa-kp-forecast');
 else
   perform observatory_sync.collect_noaa_prospective('kp_forecast');
 end if;
 end $body$;$job$,clock_timestamp()+interval '7 days'));
select cron.schedule(
 'observatory-noaa-forecast-bulletin','13 */3 * * *',
 format($job$do $body$ begin
 if clock_timestamp() >= %L::timestamptz then
   perform cron.unschedule('observatory-noaa-forecast-bulletin');
 else
   perform observatory_sync.collect_noaa_prospective('forecast_bulletin');
 end if;
 end $body$;$job$,clock_timestamp()+interval '7 days'));
select cron.schedule(
 'observatory-noaa-propagated-wind','4,34 * * * *',
 format($job$do $body$ begin
 if clock_timestamp() >= %L::timestamptz then
   perform cron.unschedule('observatory-noaa-propagated-wind');
 else
   perform observatory_sync.collect_noaa_prospective('propagated_wind');
 end if;
 end $body$;$job$,clock_timestamp()+interval '7 days'));
