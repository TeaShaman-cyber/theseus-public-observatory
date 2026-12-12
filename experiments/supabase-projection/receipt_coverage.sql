-- Derived, bounded coverage; no new evidence tables or API grants.
begin;
create function observatory_sync.receipt_coverage(
  p_start timestamptz, p_end timestamptz, p_as_of timestamptz
) returns jsonb language plpgsql stable security invoker
set search_path = '' set timezone = 'UTC' as $$
declare
  result jsonb;
  epoch constant timestamptz := '2000-01-01 00:00Z';
begin
  if p_start is null or p_end is null or p_as_of is null
     or not isfinite(p_start) or not isfinite(p_end) or not isfinite(p_as_of)
     or p_start >= p_end or p_end-p_start > interval '31 days'
     or p_end > p_as_of or p_as_of > statement_timestamp()
     or p_start <> date_bin(interval '1 hour',p_start,epoch)
     or p_end <> date_bin(interval '1 hour',p_end,epoch) then
    raise exception using errcode='22023',message='require complete UTC-hour bounds, at most 31 days, end <= as_of <= now';
  end if;

  with streams(stream_id,source_id,kind,width) as (
    select 'git:'||id,id,'git_source',interval '1 hour'
    from unnest(array[
      'openai_status','github_status','huggingface_status',
      'noaa_planetary_k_index','noaa_scales',
      'usno_sun_moon','usno_moon_phases','usno_solar_eclipses',
      'radar_amazon_requests','radar_amazon_connection_failures',
      'radar_google_requests','radar_google_connection_failures',
      'radar_microsoft_requests','radar_microsoft_connection_failures',
      'radar_oracle_requests','radar_oracle_connection_failures'
    ]) as ids(id)
    union all select 'git:journal',null,'git_journal',interval '1 hour'
    union all select 'probe:'||id,id,'status_probe',interval '5 minutes'
      from unnest(array['openai_status','github_status']) as ids(id)
  ), journal as (
    select receipt,(receipt->>'collected_at')::timestamptz as at
    from public.observatory_journal
    where (receipt->>'collected_at')::timestamptz >= p_start
      and (receipt->>'collected_at')::timestamptz < p_end
  ), evidence as (
    select 'git:journal' as stream_id,at as bin_time,at as observed_at,
      'not_applicable' as verdict from journal
    union all
    select s.stream_id,j.at,j.at,
      case when j.receipt->'schema_version'='1'::jsonb
        and sensor->'schema_version'='1'::jsonb and sensor->'ok'='true'::jsonb
        and sensor#>>'{transport,status}'='ok'
        and sensor#>>'{parser,status}'='ok'
        and sensor#>>'{semantic,status}'='available'
        and jsonb_typeof(sensor->'http_status')='number'
        and sensor->>'http_status' ~ '^2[0-9]{2}$'
        and sensor->>'payload_sha256' ~ '^[0-9a-f]{64}$'
        then 'usable'
        when sensor->'ok'='false'::jsonb then 'failed'
        else 'unknown' end
    from journal j cross join lateral jsonb_array_elements(j.receipt->'sources') as x(sensor)
    join streams s on s.kind='git_source' and s.source_id=sensor->>'id'
    union all
    select 'probe:'||source_id,run_started_at,observed_at,
      case when outcome='available' then 'usable' else 'failed' end
    from public.observatory_status_probes
    where run_started_at>=p_start and run_started_at<p_end and observed_at<=p_as_of
  ), by_bin as (
    select e.stream_id,date_bin(s.width,e.bin_time,epoch) as bin,
      count(*) as receipts,
      count(*) filter(where verdict='failed') as failed_receipts,
      count(*) filter(where verdict='unknown') as unknown_receipts,
      bool_or(verdict='usable') as usable,
      bool_or(verdict='failed') as failed,
      max(observed_at) as latest,
      max(observed_at) filter(where verdict='usable') as latest_usable
    from evidence e join streams s using(stream_id)
    group by e.stream_id,date_bin(s.width,e.bin_time,epoch)
  ), bins as (
    select s.stream_id,s.kind,s.width,g.bin,
      b.receipts,b.failed_receipts,b.unknown_receipts,b.usable,b.failed,b.latest,b.latest_usable
    from streams s cross join lateral generate_series(p_start,p_end-s.width,s.width) as g(bin)
    left join by_bin b on b.stream_id=s.stream_id and b.bin=g.bin
  ), summary as (
    select stream_id,kind,width,count(*) as expected_bins,
      count(receipts) as recorded_bins,count(*) filter(where receipts is null) as missing_bins,
      count(*) filter(where usable) as usable_bins,
      count(*) filter(where receipts is not null and not usable) as nonusable_bins,
      count(*) filter(where not usable and failed) as failed_only_bins,
      count(*) filter(where not usable and not failed and receipts is not null) as unknown_only_bins,
      coalesce(sum(receipts),0) as receipts,
      coalesce(sum(failed_receipts),0) as failed_receipts,
      coalesce(sum(unknown_receipts),0) as unknown_receipts,
      max(latest) as latest_receipt_at,max(latest_usable) as latest_usable_at,
      range_agg(tstzrange(bin,bin+width,'[)')) filter(where receipts is null) as gaps
    from bins group by stream_id,kind,width
  )
  select jsonb_build_object(
    'schema_version',1,'start',p_start,'end',p_end,'as_of',p_as_of,
    'scope','nominal UTC receipt bins; not scheduled trigger identities or historical publication availability',
    'activation_history','unknown; caller selects applicable period',
    'streams',jsonb_agg(jsonb_build_object(
      'stream_id',s.stream_id,'bin_seconds',extract(epoch from s.width),
      'basis',case when kind='status_probe' then 'run_started_at' else 'collected_at' end,
      'expected_bins',expected_bins,'recorded_bins',recorded_bins,'missing_bins',missing_bins,
      'usable_bins',case when kind<>'git_journal' then usable_bins end,
      'nonusable_bins',case when kind<>'git_journal' then nonusable_bins end,
      'failed_only_bins',case when kind<>'git_journal' then failed_only_bins end,
      'unknown_only_bins',case when kind<>'git_journal' then unknown_only_bins end,
      'receipts',receipts,'failed_receipts',case when kind<>'git_journal' then failed_receipts end,
      'unknown_receipts',case when kind<>'git_journal' then unknown_receipts end,
      'latest_receipt_at',latest_receipt_at,'latest_usable_at',latest_usable_at,
      'missing_ranges',coalesce((select jsonb_agg(jsonb_build_object('start',lower(r),'end',upper(r)) order by lower(r))
        from unnest(s.gaps) as ranges(r)),'[]'::jsonb)
    ) order by s.stream_id)
  ) into result from summary s;
  return result;
end $$;
revoke all on function observatory_sync.receipt_coverage(timestamptz,timestamptz,timestamptz) from public,anon,authenticated,service_role;
commit;
