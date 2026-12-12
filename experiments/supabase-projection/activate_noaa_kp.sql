-- Apply as the existing cron owner only after the manual capture is verified.
-- Named schedule; no calendar expiry. The collector enforces the DB size guard.
select cron.schedule(
  'observatory-noaa-kp',
  '23 * * * *',
  'select observatory_sync.collect_noaa_kp();'
);
