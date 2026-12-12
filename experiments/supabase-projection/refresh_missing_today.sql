-- Apply only to the existing journal-refresh installation after fixture QA.
-- Preserves function ownership, grants, schedule and immutable import rules.
create or replace function observatory_sync.refresh()
returns void language plpgsql security invoker set search_path = '' as $$
declare
  started timestamptz := clock_timestamp();
  stage text := 'ref';
  sha text;
  response observatory_sync.http_response;
  day_text text;
  inserted_count integer := 0;
begin
  if not pg_try_advisory_xact_lock(351128,1) then return; end if;
  begin
    perform set_config('http.curlopt_timeout_ms','10000',true);
    perform set_config('http.curlopt_connecttimeout_ms','3000',true);
    perform set_config('http.curlopt_followlocation','0',true);
    select * into response from observatory_sync.http((
      'GET','https://api.github.com/repos/TeaShaman-cyber/theseus-public-observatory/git/ref/heads/main',
      array[observatory_sync.http_header('User-Agent','Theseus-Observatory-Sync'),observatory_sync.http_header('Accept','application/vnd.github+json')],
      null,null)::observatory_sync.http_request);
    if response.status is distinct from 200 or octet_length(response.content)>65536 then
      raise exception using errcode='22023',message='invalid Git reference response';
    end if;
    sha := response.content::jsonb#>>'{object,sha}';
    if sha is null or sha !~ '^[0-9a-f]{40}$' then
      raise exception using errcode='22023',message='invalid Git reference';
    end if;
    for day_text in select to_char((started at time zone 'UTC')::date-i,'YYYY-MM-DD') from generate_series(1,0,-1) i
    loop
      stage := 'day:' || day_text;
      select * into response from observatory_sync.http_get(
        'https://raw.githubusercontent.com/TeaShaman-cyber/theseus-public-observatory/' || sha || '/data/' || day_text || '/public-status.jsonl');
      -- An absent current-day journal is incomplete coverage, not a
      -- successful refresh. Retain yesterday's verified import only when
      -- there is no prior evidence of a current-day journal in the projection.
      if response.status = 404
         and day_text = to_char(started at time zone 'UTC','YYYY-MM-DD')
         and not exists(select 1 from public.observatory_journal j
           where j.journal_path='data/' || day_text || '/public-status.jsonl') then
        insert into observatory_sync.runs values(started,clock_timestamp(),sha,
          inserted_count,'error','today_not_found:' || day_text,'02000');
        return;
      end if;
      if response.status is distinct from 200 then
        raise exception using errcode='22023',message='journal fetch failed';
      end if;
      inserted_count := inserted_count + observatory_sync.import_day(day_text,sha,response.content);
    end loop;
    insert into observatory_sync.runs values(started,clock_timestamp(),sha,inserted_count,'verified','complete',null);
  exception when others then
    -- The exception block rolls back both day's imports. Keep only a bounded diagnostic.
    insert into observatory_sync.runs values(started,clock_timestamp(),sha,0,'error',stage,sqlstate);
  end;
end;
$$;

