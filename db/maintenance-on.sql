CREATE OR REPLACE FUNCTION public.game_action(action text, payload jsonb DEFAULT '{}'::jsonb)
 RETURNS jsonb
 LANGUAGE plpgsql
 SET search_path TO ''
AS $function$
begin
 if action is null or (action not in ('state','maintenance_start','maintenance_status') and left(action,6)<>'admin_') then
 raise exception 'Hukuk Arena bakımda. Oyunlara geçici olarak ara verildi.';
 end if;
 return case when action='admin_ha' then game_private.ha_admin(payload) when action='admin_users' then game_private.admin_users(payload)
 when action='admin_quality_list' then game_private.admin_question_quality('list',payload)
 when action='admin_quality_mark' then game_private.admin_question_quality('mark',payload)
 when action='admin_legislation_list' then game_private.admin_legislation('list',payload)
 when action='admin_legislation_check' then game_private.admin_legislation('check',payload)
 when action='admin_legislation_approve' then game_private.admin_legislation('approve',payload)
 when action='admin_legislation_hold' then game_private.admin_legislation('hold',payload)
 when action='maintenance_start' then jsonb_build_object('maintenance',game_private.maintenance_notice('start'))
 when action='maintenance_status' then jsonb_build_object('maintenance',game_private.maintenance_notice('status'))
 else game_private.group_route(action,payload)||jsonb_build_object('maintenance',game_private.maintenance_notice('status')) end;
end
$function$
;