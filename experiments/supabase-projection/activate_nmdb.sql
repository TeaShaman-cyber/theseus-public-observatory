-- Apply as existing cron owner only after verified live capture.
select cron.schedule('observatory-nmdb-realtime','7,22,37,52 * * * *','select observatory_sync.collect_nmdb();');
