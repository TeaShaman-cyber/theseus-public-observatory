-- Offline fixture, never run in production.
begin;
create or replace function observatory_sync.http_get(varchar)
returns observatory_sync.http_response language plpgsql as $$
declare r observatory_sync.http_response;
begin
 if $1 <> 'https://www.nmdb.eu/rt/realtime.txt' then raise exception 'unexpected URL'; end if;
 select status,content into r from observatory_sync.fixture_http where day='nmdb';
 if r.status is null then raise exception using errcode='08006',message='fixture transport'; end if;
 return r;
end $$;
do $$
declare
 t timestamptz:=date_trunc('minute',clock_timestamp())-interval '2 minutes';
 tag text:=to_char(t at time zone 'UTC','YYYY-MM-DD HH24:MI:SS');
 old_tag text:=to_char((t-interval '30 minutes') at time zone 'UTC','YYYY-MM-DD HH24:MI:SS');
 future_tag text:=to_char((t+interval '1 day') at time zone 'UTC','YYYY-MM-DD HH24:MI:SS');
 sample text;
 r observatory_sync.nmdb_attempts%rowtype;
begin
 sample:='# fixture'||chr(10)||tag||';OULU;100.1'||chr(10)||tag||';SOPO;0'||chr(10)||tag||';ROME;120'||chr(10)||tag||';JUNG;None';
 insert into observatory_sync.fixture_http values('nmdb',200,sample);
 perform observatory_sync.collect_nmdb();
 select * into r from observatory_sync.nmdb_attempts order by started_at desc limit 1;
 if r.outcome is distinct from 'available' or r.selected_rows<>2 or r.inserted_rows<>2
 or r.stations#>>'{NEWK,count}' is distinct from '0'
 or r.stations#>>'{OULU,count}' is distinct from '1'
 or r.stations#>>'{JUNG,count}' is distinct from '0'
 or r.payload_sha256<>encode(sha256(convert_to(sample,'UTF8')),'hex') then raise exception 'first capture incorrect'; end if;
 perform observatory_sync.collect_nmdb();
 select * into r from observatory_sync.nmdb_attempts order by started_at desc limit 1;
 if r.inserted_rows<>0 or (select count(*) from observatory_sync.nmdb_measurements)<>2 then raise exception 'replay duplicated'; end if;
 update observatory_sync.fixture_http set content=replace(sample,'100.1','101.2') where day='nmdb';
 perform observatory_sync.collect_nmdb();
 update observatory_sync.fixture_http set content=sample where day='nmdb';
 perform observatory_sync.collect_nmdb();
 if (select count(*) from observatory_sync.nmdb_measurements where station='OULU')<>3 then raise exception 'revision or reversion lost'; end if;
 update observatory_sync.fixture_http set content=sample||chr(10)||tag||';OULU;103' where day='nmdb';
 perform observatory_sync.collect_nmdb();
 select * into r from observatory_sync.nmdb_attempts order by started_at desc limit 1;
 if r.outcome<>'invalid_payload' or r.inserted_rows<>0 then raise exception 'duplicate source timestamp accepted'; end if;
 update observatory_sync.fixture_http set content=future_tag||';OULU;99' where day='nmdb';
 perform observatory_sync.collect_nmdb();
 select * into r from observatory_sync.nmdb_attempts order by started_at desc limit 1;
 if r.outcome<>'invalid_payload' then raise exception 'future timestamp accepted'; end if;
 update observatory_sync.fixture_http set content=tag||';OULU;NaN' where day='nmdb';
 perform observatory_sync.collect_nmdb();
 select * into r from observatory_sync.nmdb_attempts order by started_at desc limit 1;
 if r.outcome<>'invalid_payload' then raise exception 'invalid numeric accepted'; end if;
 update observatory_sync.fixture_http set content=old_tag||';APTY;150' where day='nmdb';
 perform observatory_sync.collect_nmdb();
 select * into r from observatory_sync.nmdb_attempts order by started_at desc limit 1;
 if r.outcome<>'stale' or r.inserted_rows<>1 then raise exception 'stale source masked'; end if;
 update observatory_sync.fixture_http set content=tag||';ROME;120' where day='nmdb';
 perform observatory_sync.collect_nmdb();
 select * into r from observatory_sync.nmdb_attempts order by started_at desc limit 1;
 if r.outcome<>'no_selected_data' or r.selected_rows<>0 then raise exception 'empty selection masked'; end if;
 update observatory_sync.fixture_http set content=tag||';JUNG;None' where day='nmdb';
 perform observatory_sync.collect_nmdb();
 select * into r from observatory_sync.nmdb_attempts order by started_at desc limit 1;
 if r.outcome<>'no_selected_data' or r.selected_rows<>0 then raise exception 'missing marker became a measurement'; end if;
 update observatory_sync.fixture_http set content=future_tag||';JUNG;None' where day='nmdb';
 perform observatory_sync.collect_nmdb();
 select * into r from observatory_sync.nmdb_attempts order by started_at desc limit 1;
 if r.outcome<>'invalid_payload' then raise exception 'future missing-marker timestamp accepted'; end if;
 update observatory_sync.fixture_http set status=503 where day='nmdb';
 perform observatory_sync.collect_nmdb();
 select * into r from observatory_sync.nmdb_attempts order by started_at desc limit 1;
 if r.outcome<>'http_error' then raise exception 'HTTP failure masked'; end if;
 update observatory_sync.fixture_http set status=200,content=repeat('x',131073) where day='nmdb';
 perform observatory_sync.collect_nmdb();
 select * into r from observatory_sync.nmdb_attempts order by started_at desc limit 1;
 if r.outcome<>'invalid_size' then raise exception 'size cap ignored'; end if;
 update observatory_sync.fixture_http set status=null where day='nmdb';
 perform observatory_sync.collect_nmdb();
 select * into r from observatory_sync.nmdb_attempts order by started_at desc limit 1;
 if r.outcome<>'transport_error' or r.error_code<>'08006' then raise exception 'transport failure lost'; end if;
 if (select count(*) from observatory_sync.nmdb_measurements)<>5 then raise exception 'unexpected measurements'; end if;
 if has_table_privilege('anon','observatory_sync.nmdb_measurements','select')
 or has_function_privilege('service_role','observatory_sync.collect_nmdb()','execute') then raise exception 'unexpected grant'; end if;
end $$;
rollback;
