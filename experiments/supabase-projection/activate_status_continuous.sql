-- Restore the already accepted continuous status schedule (job 8 at admission).
-- Retains the historical seven-day activation recipe separately.
select cron.schedule('observatory-status-probes','*/5 * * * *',$job$DO $body$ BEGIN
  IF pg_database_size(current_database()) >= 262144000 THEN
    RAISE EXCEPTION USING errcode='54000',message='observatory capacity guard: database >= 250 MiB';
  END IF;
  PERFORM observatory_sync.collect_status_pair();
END $body$;$job$);
