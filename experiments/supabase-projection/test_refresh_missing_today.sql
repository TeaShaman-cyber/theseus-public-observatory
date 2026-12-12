-- Offline integration checks; only for the disposable fixture database.
begin;
do $$
declare
  today text := to_char(clock_timestamp() at time zone 'UTC','YYYY-MM-DD');
  yesterday text := to_char((clock_timestamp() at time zone 'UTC')::date-1,'YYYY-MM-DD');
  line text := '{"collected_at":"2099-01-01T00:00:00Z","sources":[]}';
  verdict observatory_sync.runs%rowtype;
begin
  insert into observatory_sync.fixture_http values
    (yesterday,200,line || E'\n'), (today,404,'Not Found');
  perform observatory_sync.refresh();
  select * into verdict from observatory_sync.runs order by started_at desc limit 1;
  if verdict.status is distinct from 'error'
     or verdict.step is distinct from 'today_not_found:'||today
     or verdict.error_code is distinct from '02000'
     or verdict.inserted is distinct from 1
     or (select count(*) from public.observatory_journal) <> 1
     or not exists(select 1 from public.observatory_journal where journal_path='data/'||yesterday||'/public-status.jsonl') then
    raise exception 'missing today must preserve yesterday and report incomplete coverage: %', verdict;
  end if;
  perform observatory_sync.refresh();
  select * into verdict from observatory_sync.runs order by started_at desc limit 1;
  if verdict.inserted is distinct from 0 or verdict.error_code is distinct from '02000'
     or (select count(*) from public.observatory_journal) <> 1 then
    raise exception 'missing-today replay duplicated or changed verdict';
  end if;
  update observatory_sync.fixture_http set status=200,content=line||E'\n' where day=today;
  perform observatory_sync.refresh();
  select * into verdict from observatory_sync.runs order by started_at desc limit 1;
  if verdict.status is distinct from 'verified' or verdict.inserted is distinct from 1
     or (select count(*) from public.observatory_journal) <> 2 then
    raise exception 'publication recovery failed';
  end if;
  -- 404 when today's rows already exist is not an expected absent day.
  update observatory_sync.fixture_http set status=404 where day=today;
  update observatory_sync.fixture_http set content=line||E'\n'||line||E'\n' where day=yesterday;
  perform observatory_sync.refresh();
  select * into verdict from observatory_sync.runs order by started_at desc limit 1;
  if verdict.error_code is distinct from '22023' or verdict.inserted is distinct from 0
     or (select count(*) from public.observatory_journal) <> 2 then
    raise exception 'existing today disappeared but was treated as expected absence';
  end if;
  -- Non-404 failures retain the original atomic rollback contract.
  update observatory_sync.fixture_http set status=503 where day=today;
  perform observatory_sync.refresh();
  select * into verdict from observatory_sync.runs order by started_at desc limit 1;
  if verdict.error_code is distinct from '22023' or verdict.inserted is distinct from 0
     or (select count(*) from public.observatory_journal) <> 2 then
    raise exception 'HTTP 503 masked or yesterday committed unexpectedly';
  end if;
  update observatory_sync.fixture_http set status=404 where day=yesterday;
  update observatory_sync.fixture_http set status=200,content=line||E'\n'||line||E'\n' where day=today;
  perform observatory_sync.refresh();
  select * into verdict from observatory_sync.runs order by started_at desc limit 1;
  if verdict.step is distinct from 'day:'||yesterday or verdict.error_code is distinct from '22023'
     or (select count(*) from public.observatory_journal) <> 2 then
    raise exception 'missing yesterday masked';
  end if;
end $$;
rollback;
