-- Offline fixture, never execute against deployed data.
begin;
select observatory_sync.record_magnetic_capture('irt','2017-09-08 00:00Z','2017-09-08 07:00Z',200,'fixture',null);
select observatory_sync.record_magnetic_capture('irt','2017-09-08 00:00Z','2017-09-08 08:00Z',400,'error',null);
do $$
declare
 h text := encode(sha256(convert_to('fixture','UTF8')),'hex');
 e text := encode(sha256(convert_to('error','UTF8')),'hex');
 p text := repeat('a',64);
 w timestamptz := '2017-09-08 00:00Z';
 c timestamptz := '2017-09-08 07:00Z';
begin
 perform observatory_sync.record_magnetic_validation('irt',w,c,h,p,'partial',array[0,0,0,360]);
 perform observatory_sync.record_magnetic_validation('irt',w,c,h,p,'partial',array[0,0,0,360]);
 if (select count(*) from observatory_sync.magnetic_validations)<>1 then raise exception 'replay duplicated'; end if;
 begin
  perform observatory_sync.record_magnetic_validation('irt',w,c,h,p,'complete',array[0,0,0,0]);
  raise exception 'conflicting replay accepted';
 exception when data_exception then null; end;
 begin
  perform observatory_sync.record_magnetic_validation('irt',w,c,repeat('b',64),p,'partial',array[0,0,0,360]);
  raise exception 'wrong digest accepted';
 exception when data_exception then null; end;
 begin
  perform observatory_sync.record_magnetic_validation('irt',w,c,h,repeat('c',64),'partial',array[0,0,0,361]);
  raise exception 'impossible missing count accepted';
 exception when check_violation then null; end;
 begin
  perform observatory_sync.record_magnetic_validation('irt',w,c,h,repeat('c',64),'not_available',null);
  raise exception 'received body falsely unavailable';
 exception when data_exception then null; end;
 perform observatory_sync.record_magnetic_validation('irt',w,c+interval '1 hour',e,p,'not_available',null);
 perform observatory_sync.record_magnetic_validation('irt',w,c,h,repeat('d',64),'partial',array[0,0,0,360]);
 if (select count(*) from observatory_sync.magnetic_validations)<>3 then raise exception 'revision or failure lost'; end if;
 begin
  delete from observatory_sync.magnetic_validations where station='irt' and window_start=w;
  raise exception 'delete permitted';
 exception when insufficient_privilege then null; end;
 if has_table_privilege('anon','observatory_sync.magnetic_validations','select')
    or has_function_privilege('service_role','observatory_sync.record_magnetic_validation(text,timestamptz,timestamptz,text,text,text,integer[])','execute') then raise exception 'unexpected access'; end if;
end $$;
rollback;
