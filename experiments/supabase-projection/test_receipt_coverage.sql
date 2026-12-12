-- Offline fixture, never run against deployed data.
begin;
insert into public.observatory_journal values
('data/2026-01-01/public-status.jsonl',1,repeat('a',64),repeat('a',40),
 '{"schema_version":1,"collected_at":"2026-01-01T00:19:00Z","sources":[{"id":"openai_status","schema_version":1,"ok":true,"transport":{"status":"ok"},"parser":{"status":"ok"},"semantic":{"status":"available"},"http_status":200,"payload_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}]}'::jsonb),
('data/2026-01-01/public-status.jsonl',2,repeat('b',64),repeat('a',40),
 '{"schema_version":1,"collected_at":"2026-01-01T00:45:00Z","sources":[{"id":"openai_status","schema_version":1,"ok":false}]}'::jsonb),
('data/2026-01-01/public-status.jsonl',3,repeat('c',64),repeat('a',40),
 '{"schema_version":1,"collected_at":"2026-01-01T02:03:00Z","sources":[{"id":"openai_status","schema_version":1,"ok":false},{"id":"github_status","ok":true}]}'::jsonb);
insert into public.observatory_status_probes(run_started_at,source_id,observed_at,latency_ms,http_status,outcome,indicator,payload_sha256) values
('2026-01-01 00:00Z','openai_status','2026-01-01 00:00:01Z',1000,200,'available','major',repeat('a',64)),
('2026-01-01 00:01Z','openai_status','2026-01-01 00:01:01Z',1000,503,'http_error',null,null),
('2026-01-01 00:05Z','openai_status','2026-01-01 00:05:01Z',1000,503,'http_error',null,null),
('2026-01-01 02:59:59Z','github_status','2026-01-01 03:00:03Z',4000,200,'available','none',repeat('b',64));
do $$
declare report jsonb; s jsonb;
begin
 perform observatory_sync.receipt_coverage('2026-01-01 00:00Z','2026-01-01 03:00Z',clock_timestamp());
 report := observatory_sync.receipt_coverage('2026-01-01 00:00Z','2026-01-01 03:00Z','2026-01-01 03:00Z');
 if jsonb_array_length(report->'streams')<>19 then raise exception 'stream inventory wrong'; end if;
 select value into s from jsonb_array_elements(report->'streams') where value->>'stream_id'='git:openai_status';
 if not coalesce(s @> '{"expected_bins":3,"recorded_bins":2,"usable_bins":1,"nonusable_bins":1,"failed_only_bins":1,"unknown_only_bins":0,"missing_bins":1,"receipts":3,"failed_receipts":2,"unknown_receipts":0,"missing_ranges":[{"start":"2026-01-01T01:00:00+00:00","end":"2026-01-01T02:00:00+00:00"}]}'::jsonb,false)
    or (s->>'latest_usable_at')::timestamptz is distinct from '2026-01-01 00:19Z'::timestamptz
    or (s->>'latest_receipt_at')::timestamptz is distinct from '2026-01-01 02:03Z'::timestamptz then
   raise exception 'git coverage wrong: %',s;
 end if;
 select value into s from jsonb_array_elements(report->'streams') where value->>'stream_id'='git:github_status';
 if not coalesce(s @> '{"recorded_bins":1,"usable_bins":0,"unknown_only_bins":1,"unknown_receipts":1,"latest_usable_at":null}'::jsonb,false) then raise exception 'legacy data falsely usable: %',s; end if;
 select value into s from jsonb_array_elements(report->'streams') where value->>'stream_id'='probe:openai_status';
 if s is null or (s->>'expected_bins')::int<>36 or (s->>'recorded_bins')::int<>2 or (s->>'usable_bins')::int<>1 or (s->>'nonusable_bins')::int<>1 or (s->>'missing_bins')::int<>34 or (s->>'receipts')::int<>3 then raise exception 'probe coverage wrong: %',s; end if;
 select value into s from jsonb_array_elements(report->'streams') where value->>'stream_id'='probe:github_status';
 if s is null or (s->>'recorded_bins')::int<>0 then raise exception 'future receipt leaked: %',s; end if;
 select value into s from jsonb_array_elements(report->'streams') where value->>'stream_id'='git:journal';
 if s is null or (s->>'recorded_bins')::int<>2 or s->'usable_bins'<>'null'::jsonb then raise exception 'journal counts wrong: %',s; end if;
 if has_function_privilege('anon','observatory_sync.receipt_coverage(timestamptz,timestamptz,timestamptz)','execute') or has_function_privilege('authenticated','observatory_sync.receipt_coverage(timestamptz,timestamptz,timestamptz)','execute') or has_function_privilege('service_role','observatory_sync.receipt_coverage(timestamptz,timestamptz,timestamptz)','execute') then raise exception 'unexpected access'; end if;
 begin perform observatory_sync.receipt_coverage('2026-01-01 00:00Z','2026-02-02 00:00Z','2026-02-02 00:00Z'); raise exception 'accepted >31 days'; exception when invalid_parameter_value then null; end;
 begin perform observatory_sync.receipt_coverage('2026-01-01 00:01Z','2026-01-01 03:00Z','2026-01-01 03:00Z'); raise exception 'accepted unaligned bounds'; exception when invalid_parameter_value then null; end;
 begin perform observatory_sync.receipt_coverage('2026-01-01 00:00Z','2026-01-01 03:00Z','2026-01-01 02:00Z'); raise exception 'accepted incomplete bounds'; exception when invalid_parameter_value then null; end;
end $$;
rollback;
