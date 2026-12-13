-- Derived validation evidence, not a second raw-data authority.
begin;
create table observatory_sync.magnetic_validations (
 station text not null,
 window_start timestamptz not null,
 captured_at timestamptz not null,
 payload_sha256 text check(payload_sha256 ~ '^[0-9a-f]{64}$'),
 parser_sha256 text not null check(parser_sha256 ~ '^[0-9a-f]{64}$'),
 verdict text not null check(verdict in ('complete','partial','invalid_payload','not_available')),
 missing integer[],
 validated_at timestamptz not null default clock_timestamp(),
 primary key(station,window_start,captured_at,parser_sha256),
 foreign key(station,window_start,captured_at)
   references observatory_sync.magnetic_attempts(station,window_start,captured_at),
 check((verdict in ('complete','partial'))=(missing is not null)),
 check(missing is null or (
   array_ndims(missing)=1 and array_lower(missing,1)=1 and cardinality(missing)=4
   and array_position(missing,null) is null and 0<=all(missing) and 360>=all(missing)
 )),
 check(verdict<>'complete' or missing=array[0,0,0,0]),
 check(verdict<>'partial' or missing<>array[0,0,0,0])
);
alter table observatory_sync.magnetic_validations enable row level security;
revoke all on observatory_sync.magnetic_validations from public,anon,authenticated,service_role;
create trigger magnetic_validations_append_only before update or delete or truncate
 on observatory_sync.magnetic_validations for each statement execute function observatory_sync.reject_magnetic_mutation();

create function observatory_sync.record_magnetic_validation(
 st text,w timestamptz,c timestamptz,payload text,parser text,result text,gaps integer[]
) returns void language plpgsql security invoker set search_path='' as $$
begin
 if not exists(
   select 1 from observatory_sync.magnetic_attempts a
   where a.station=st and a.window_start=w and a.captured_at=c
     and a.payload_sha256 is not distinct from payload
     and ((a.outcome='received_unvalidated')=(result<>'not_available'))
 ) then
   raise exception using errcode='22023',message='validation input identity or outcome mismatch';
 end if;
 insert into observatory_sync.magnetic_validations(
   station,window_start,captured_at,payload_sha256,parser_sha256,verdict,missing
 ) values(st,w,c,payload,parser,result,gaps) on conflict do nothing;
 if not exists(
   select 1 from observatory_sync.magnetic_validations v
   where v.station=st and v.window_start=w and v.captured_at=c and v.parser_sha256=parser
     and v.payload_sha256 is not distinct from payload
     and v.verdict=result and v.missing is not distinct from gaps
 ) then
   raise exception using errcode='22023',message='conflicting validation receipt';
 end if;
end $$;
revoke all on function observatory_sync.record_magnetic_validation(text,timestamptz,timestamptz,text,text,text,integer[]) from public,anon,authenticated,service_role;
commit;
