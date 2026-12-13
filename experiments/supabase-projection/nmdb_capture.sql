-- Independent NMDB experimental realtime feed; selected station values, not a raw mirror.
begin;
create table observatory_sync.nmdb_attempts (
 started_at timestamptz primary key,
 observed_at timestamptz not null check(observed_at>=started_at),
 http_status integer check(http_status between 100 and 599),
 outcome text not null check(outcome in ('available','stale','no_selected_data','http_error','transport_error','invalid_size','invalid_payload')),
 response_bytes integer check(response_bytes>=0),
 payload_sha256 text check(payload_sha256 ~ '^[0-9a-f]{64}$'),
 selected_rows integer not null check(selected_rows>=0),
 inserted_rows integer not null default 0 check(inserted_rows between 0 and selected_rows),
 stations jsonb,
 error_code text,
 check((outcome in ('available','stale','no_selected_data'))=(stations is not null)),
 check(outcome not in ('available','stale','no_selected_data') or (http_status=200 and payload_sha256 is not null)),
 check((outcome in ('available','stale'))=(selected_rows>0))
);
create table observatory_sync.nmdb_measurements (
 station text not null check(station in ('AATB','APTY','JUNG','NEWK','OULU','SOPO')),
 measured_at timestamptz not null,
 attempt_at timestamptz not null references observatory_sync.nmdb_attempts(started_at),
 rate numeric not null check(rate between 0 and 1000000000),
 primary key(station,measured_at,attempt_at)
);
alter table observatory_sync.nmdb_attempts enable row level security;
alter table observatory_sync.nmdb_measurements enable row level security;
revoke all on observatory_sync.nmdb_attempts,observatory_sync.nmdb_measurements from public,anon,authenticated,service_role;

create function observatory_sync.parse_nmdb_realtime(raw_body text, received_at timestamptz)
returns table(station text,measured_at timestamptz,rate numeric)
language plpgsql stable security invoker set search_path='' set timezone='UTC' as $$
declare
 source_line text;
 fields text[];
begin
 for source_line in select btrim(x,E'\r\n\t ') from regexp_split_to_table(raw_body,E'\n') x loop
   if source_line='' or left(source_line,1)='#' then continue; end if;
   fields:=regexp_match(source_line,'^([0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:00);([A-Z0-9]{3,5});([0-9]{1,10}(?:\.[0-9]{1,9})?)$');
   if fields is null then raise exception using errcode='22023',message='unexpected NMDB row'; end if;
   station:=fields[2];
   if station not in ('AATB','APTY','JUNG','NEWK','OULU','SOPO') then continue; end if;
   measured_at:=(fields[1]||'+00')::timestamptz;
   rate:=fields[3]::numeric;
   if measured_at>received_at or rate>1000000000 or
      to_char(measured_at,'YYYY-MM-DD HH24:MI:SS')<>fields[1] then
     raise exception using errcode='22023',message='invalid NMDB measurement';
   end if;
   return next;
 end loop;
end $$;

create function observatory_sync.collect_nmdb()
returns void language plpgsql security invoker set search_path='' set timezone='UTC' as $$
declare
 started timestamptz:=clock_timestamp();
 observed timestamptz;
 response observatory_sync.http_response;
 code integer;
 verdict text;
 bytes integer;
 digest text;
 parsed jsonb;
 details jsonb;
 n integer:=0;
 distinct_n integer;
 inserted integer:=0;
 newest timestamptz;
 failure text;
begin
 if not pg_try_advisory_xact_lock(351128,6) then
   raise exception using errcode='55P03',message='NMDB collector already running';
 end if;
 if pg_database_size(current_database())>=262144000 then
   raise exception using errcode='54000',message='observatory capacity guard: database >= 250 MiB';
 end if;
 perform set_config('http.curlopt_timeout_ms','10000',true);
 perform set_config('http.curlopt_connecttimeout_ms','3000',true);
 perform set_config('http.curlopt_followlocation','0',true);
 begin
   select * into response from observatory_sync.http_get('https://www.nmdb.eu/rt/realtime.txt');
 exception when others then
   failure:=sqlstate;
 end;
 observed:=clock_timestamp();
 code:=response.status;
 bytes:=octet_length(response.content);
 if bytes between 1 and 131072 then
   digest:=encode(sha256(convert_to(response.content,'UTF8')),'hex');
 end if;
 if failure is not null or code is null then
   verdict:='transport_error'; failure:=coalesce(failure,'02000');
 elsif code<>200 then verdict:='http_error';
 elsif digest is null then verdict:='invalid_size';
 else
   begin
     select coalesce(jsonb_agg(to_jsonb(p)),'[]'::jsonb),count(*),
            count(distinct (p.station,p.measured_at)),max(p.measured_at)
       into parsed,n,distinct_n,newest
       from observatory_sync.parse_nmdb_realtime(response.content,observed) p;
     if n<>distinct_n or n>1440 then
       raise exception using errcode='22023',message='duplicate or excessive NMDB rows';
     end if;
     select jsonb_object_agg(s.station,jsonb_build_object('count',g.n,'first',g.first_at,'latest',g.latest_at))
       into details
       from unnest(array['AATB','APTY','JUNG','NEWK','OULU','SOPO']) s(station)
       cross join lateral (
         select count(*) n,min(p.measured_at) first_at,max(p.measured_at) latest_at
         from jsonb_to_recordset(parsed) p(station text,measured_at timestamptz,rate numeric)
         where p.station=s.station
       ) g;
     verdict:=case when n=0 then 'no_selected_data'
                   when newest<observed-interval '15 minutes' then 'stale'
                   else 'available' end;
   exception when data_exception then
     verdict:='invalid_payload'; failure:=sqlstate;
     parsed:=null; details:=null; n:=0;
   end;
 end if;
 insert into observatory_sync.nmdb_attempts(started_at,observed_at,http_status,outcome,response_bytes,payload_sha256,selected_rows,stations,error_code)
 values(started,observed,code,verdict,bytes,digest,n,details,failure);
 if n>0 then
   insert into observatory_sync.nmdb_measurements(station,measured_at,attempt_at,rate)
   select p.station,p.measured_at,started,p.rate
   from jsonb_to_recordset(parsed) p(station text,measured_at timestamptz,rate numeric)
   left join lateral (
     select m.rate from observatory_sync.nmdb_measurements m
     where m.station=p.station and m.measured_at=p.measured_at
     order by m.attempt_at desc limit 1
   ) previous on true
   where previous.rate is distinct from p.rate;
   get diagnostics inserted=row_count;
   update observatory_sync.nmdb_attempts set inserted_rows=inserted where started_at=started;
 end if;
end $$;
revoke all on function observatory_sync.parse_nmdb_realtime(text,timestamptz),observatory_sync.collect_nmdb() from public,anon,authenticated,service_role;
commit;
