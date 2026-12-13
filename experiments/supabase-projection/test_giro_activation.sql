-- Offline psql fixture only; substitute cron calls, never use on production.
begin;
create schema cron;
create table cron.fixture_jobs(job_name text primary key,cadence text,command text);
create function cron.schedule(text,text,text) returns bigint language sql as $$
 insert into cron.fixture_jobs values($1,$2,$3) returning 1::bigint
$$;
create function cron.unschedule(text) returns boolean language sql as $$
 delete from cron.fixture_jobs where job_name=$1 returning true
$$;
-- ACTIVATE_HERE
do $$
declare j record;
 expected record;
begin
 if (select count(*) from cron.fixture_jobs)<>3 then raise exception 'wrong job count'; end if;
 for expected in select * from (values
 ('observatory-giro-jr055','9,39 * * * *','JR055'),
 ('observatory-giro-mz152','10,40 * * * *','MZ152'),
 ('observatory-giro-tr169','12,42 * * * *','TR169')
 ) as jobs(job_name,cadence,source_id) loop
  select * into j from cron.fixture_jobs where job_name=expected.job_name;
  if not found or j.cadence<>expected.cadence
     or position(format('cron.unschedule(%L)',expected.job_name) in j.command)=0
     or position(format('collect_giro(%L)',expected.source_id) in j.command)=0 then
    raise exception 'incorrect generated schedule';
  end if;
  -- Execute the expired branch in this disposable database, not a real scheduler.
  execute regexp_replace(j.command, 'clock_timestamp\(\) >= ''[^'']+''::timestamptz','true');
 end loop;
 if exists(select 1 from cron.fixture_jobs) then raise exception 'pilot did not self-expire'; end if;
end $$;
rollback;
