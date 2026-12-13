-- #114: allow the observed explicit missing-value marker, not arbitrary malformed rows.
begin;
create or replace function observatory_sync.parse_nmdb_realtime(raw_body text, received_at timestamptz)
returns table(station text,measured_at timestamptz,rate numeric)
language plpgsql stable security invoker set search_path='' set timezone='UTC' as $$
declare
 source_line text;
 fields text[];
begin
 for source_line in select btrim(x,E'\r\n\t ') from regexp_split_to_table(raw_body,E'\n') x loop
   if source_line='' or left(source_line,1)='#' then continue; end if;
   fields:=regexp_match(source_line,'^([0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:00);([A-Z0-9]{3,5});(None|[0-9]{1,10}(?:\.[0-9]{1,9})?)$');
   if fields is null then raise exception using errcode='22023',message='unexpected NMDB row'; end if;
   station:=fields[2];
   if station not in ('AATB','APTY','JUNG','NEWK','OULU','SOPO') then continue; end if;
   measured_at:=(fields[1]||'+00')::timestamptz;
   if measured_at>received_at or
      to_char(measured_at,'YYYY-MM-DD HH24:MI:SS')<>fields[1] then
     raise exception using errcode='22023',message='invalid NMDB measurement';
   end if;
   -- NMDB emits the exact token None for missing station/minute values.
   -- Validate the timestamp first; do not turn absence into a zero count.
   if fields[3]='None' then continue; end if;
   rate:=fields[3]::numeric;
   if rate>1000000000 then
     raise exception using errcode='22023',message='invalid NMDB measurement';
   end if;
   return next;
 end loop;
end $$;

revoke all on function observatory_sync.parse_nmdb_realtime(text,timestamptz) from public,anon,authenticated,service_role;
commit;
