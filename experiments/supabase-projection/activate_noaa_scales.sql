-- Apply only after manual capture acceptance, as existing cron owner (GMT/UTC).
select cron.schedule(
  'observatory-noaa-scales',
  '29 * * * *',
  'select observatory_sync.collect_noaa_scales();'
);
