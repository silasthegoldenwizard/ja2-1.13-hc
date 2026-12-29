use ja2_core::save::map_nested;
use ja2_core::save::object_write::{self, Host};
use ja2_core::save::placement;
use ja2_core::save::placement_links;
use ja2_core::save::placement_order;
use ja2_core::save::preserved_count;
use ja2_core::save::{
    map_apply, map_cache, map_corpses, map_doors, map_items, map_record, map_replay, map_revealed,
    map_rewrite, map_transfers, npc_temp, pool_access, pool_graphic, pool_insert, pool_locator,
    pool_move, pool_query, pool_visibility, sector_flow, sector_transfer, world_bombs, world_map,
    world_map_load, world_slots, world_store, IoAbort,
};
#[repr(C)]
pub struct Ja2ObjectWriteReply {
    pub status: u32,
    pub value: u32,
}
#[repr(C)]
pub struct Ja2ObjectWriteHost {
    pub context: *mut core::ffi::c_void,
    pub event:
        Option<unsafe extern "C" fn(*mut core::ffi::c_void, u8, u32, u8) -> Ja2ObjectWriteReply>,
}
struct Callback(Ja2ObjectWriteHost);
impl Host for Callback {
    fn event(&mut self, action: u8, value: u32, map: bool) -> Result<u32, IoAbort> {
        // SAFETY: Exklusiver synchroner Host; C++ sichert jede Ausnahme lokal.
        let reply =
            unsafe { (self.0.event.ok_or(IoAbort)?)(self.0.context, action, value, map as u8) };
        if reply.status != 0 {
            Err(IoAbort)
        } else {
            Ok(reply.value)
        }
    }
}
/// # Safety
/// Kontext und Callback sind exklusiv bis zur Rückkehr gültig. Kein Unwinding
/// über die ABI; keine Speicherung oder zusätzliche Leihe der Engineobjekte.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_object_write(host: Ja2ObjectWriteHost, kind: u8, map: u8) -> u32 {
    if host.context.is_null() || host.event.is_none() || kind > 3 || map > 1 {
        return 2;
    }
    match object_write::write(&mut Callback(host), kind, map != 0) {
        Ok(true) => 1,
        Ok(false) => 0,
        Err(IoAbort) => 2,
    }
}

fn dispatch(host: Ja2ObjectWriteHost, write: fn(&mut Callback) -> Result<bool, IoAbort>) -> u32 {
    if host.context.is_null() || host.event.is_none() {
        return 2;
    }
    write(&mut Callback(host)).map_or(2, u32::from)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_sector_flow_save(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, sector_flow::save)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_sector_flow_load(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, sector_flow::load)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_sector_flow_set(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, sector_flow::set)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_sector_flow_set_at(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, sector_flow::set)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_sector_flow_get(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, sector_flow::get)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_sector_flow_get_at(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, sector_flow::get)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_replay_load(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_replay::load)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_replay_roof(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_replay::roof)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_replay_on_roof(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_replay::on_roof)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_rewrite_graphic(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_rewrite::graphic)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_rewrite_openable(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_rewrite::openable)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_record_add_struct(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_record::add_struct)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_record_add_object(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_record::add_object)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_record_remove_object(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_record::remove_object)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_record_remove_struct(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_record::remove_struct)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_record_remove_roof(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_record::remove_roof)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_record_remove_on_roof(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_record::remove_on_roof)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_record_mines(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_record::mines)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_record_remove_mine(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_record::remove_mine)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_record_sector_add_struct(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_record::sector_add_struct)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_record_sector_add_object(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_record::sector_add_object)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_record_sector_remove_struct(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_record::sector_remove_struct)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_record_sector_remove_object(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_record::sector_remove_object)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_record_exit_grid(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_record::exit_grid)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_record_openable(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_record::openable)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_record_window(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_record::window)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_apply_blood(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_apply::blood)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_apply_add_mine(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_apply::add_mine)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_apply_remove_mine(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_apply::remove_mine)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_apply_damage(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_apply::damage)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_apply_decal(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_apply::decal)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_apply_window(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_apply::window)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_apply_openable(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_apply::openable)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_cache_enable(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_cache::enable)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_cache_get(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_cache::get)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_cache_open(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_cache::open)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_cache_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_cache::write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_cache_close(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_cache::close)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_cache_save(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_cache::save)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_revealed_save(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_revealed::save)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_revealed_load(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_revealed::load)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_revealed_set_bit(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_revealed::set_bit)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_revealed_apply(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_revealed::apply)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_revealed_capture(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_revealed::capture)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_corpses_save(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_corpses::save)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_corpses_load(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_corpses::load)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_corpses_append(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_corpses::append)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_corpses_sector_save(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_corpses::sector_save)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_corpses_sector_load(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_corpses::sector_load)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_doors_trash_table(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_doors::trash_table)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_doors_save_table(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_doors::save_table)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_doors_load_table(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_doors::load_table)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_doors_trash_status(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_doors::trash_status)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_doors_save_status(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_doors::save_status)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_doors_load_status(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_doors::load_status)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_items_save(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_items::save)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_items_load(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_items::load)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_items_count(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_items::count)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_items_restore(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_items::restore)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_items_flush(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_items::flush)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_next(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_transfers::next)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_visit(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_transfers::visit)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_load(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_transfers::load)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_add(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_transfers::transfer)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_retrieve(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_transfers::transfer)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_dealer_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::dealer_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_dealer_item_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::dealer_item_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_bullet_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::bullet_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_physics_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::physics_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_real_object_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::real_object_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_explosion_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::explosion_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_team_turn_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::team_turn_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_creature_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::creature_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_strategic_ai_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::strategic_ai_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_renewal_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::renewal_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_leave_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::leave_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_orders_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::orders_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_shipping_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::shipping_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_npc_quotes_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::npc_quotes_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_backup_quotes_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::backup_quotes_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_civ_quotes_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::civ_quotes_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_schedule_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, ja2_core::save::schedule::write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_vehicle_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, ja2_core::save::vehicle::write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_vehicle_movement_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, ja2_core::save::vehicle::write_movement)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_merc_availability_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::merc_availability_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_lua_globals_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::lua_globals_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_autosave_slots_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::autosave_slots_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_email_data_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::email_data_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_hidden_towns_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::hidden_towns_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_briefing_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::briefing_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_encyclopedia_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::encyclopedia_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_campaign_stats_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::campaign_stats_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_incident_stats_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::incident_stats_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_dynamic_dialogue_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::dynamic_dialogue_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pmc_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::pmc_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_knowledge_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::knowledge_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_temp_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::map_temp_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_merc_profiles_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::merc_profiles_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_merc_profile_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::merc_profile_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_soldiers_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::soldiers_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_soldier_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::soldier_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_merc_path_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::merc_path_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_embedded_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::embedded_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_message_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::message_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_opponent_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::opponent_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_lua_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::lua_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_sector_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::sector_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_movement_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::movement_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_patrol_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::patrol_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_mines_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::mines_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_general_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::general_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_rebel_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::rebel_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_asd_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::asd_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_individual_militia_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::individual_militia_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_militia_record_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::militia_record_write)
}

/// # Safety
/// Same exclusive synchronous callback contract as `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_cursor_write(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, object_write::cursor_write)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_preserved_enemy(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, preserved_count::remove)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_preserved_civilian(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, preserved_count::remove)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_preserved_count(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, preserved_count::count)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_links_save(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, placement_links::save)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_links_legacy(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, placement_links::legacy)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_links_enemy(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, placement_links::enemy)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_links_civilian(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, placement_links::civilian)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_links_look(host: Ja2ObjectWriteHost) -> u32 {
    // The historical inspection path also applies enemy links on load.
    dispatch(host, placement_links::enemy)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_order_count(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, placement_order::count)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_order_sort(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, placement_order::sort)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_order_original(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, placement_order::original)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_order_alternate(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, placement_order::alternate)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_order_profile16(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, placement_order::profile)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_order_profile8(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, placement_order::profile)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_placement_init(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, placement::init)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_placement_kill(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, placement::kill)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_placement_add(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, placement::add)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_placement_remove(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, placement::remove)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_placement_basic(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, placement::basic)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_placement_load(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, placement::load)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_nested_lbe(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_nested::lbe)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_nested_placement(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_nested::placement)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_nested_stack(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_nested::stack)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_nested_object(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_nested::object)
}

/// # Safety
/// Synchronous per-call native context as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_nested_inventory(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, map_nested::inventory)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_map_load(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_map_load::load)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_map_item(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_map_load::item)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_map_panic(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_map::panic)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_map_save(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_map::save)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_map_terrorists(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_map::terrorists)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_map_queen(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_map::queen)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_map_refresh(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_map::refresh)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_query_class(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_query::class)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_query_index(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_query::index)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_query_any(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_query::any)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_query_all(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_query::all)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_query_structure(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_query::structure)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_query_height(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_query::height)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_query_lookup(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_query::lookup)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_query_ground(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_query::ground)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_query_roof(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_query::roof)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_move_clear(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_move::clear)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_move_unburied(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_move::unburied)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_move_remove(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_move::remove)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_move_transfer(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_move::transfer)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_move_drag(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_move::drag)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_insert_start(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_insert::start)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_insert_finish(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_insert::finish)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_insert_add(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_insert::add)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_insert_indexed(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_insert::indexed)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_insert_internal(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_insert::internal)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_graphic_add(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_graphic::add)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_graphic_remove(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_graphic::remove)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_graphic_loop(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_graphic::glow_loop)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_graphic_handle(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_graphic::handle)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_graphic_toggle(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_graphic::toggle)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_locator_set(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_locator::set)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_locator_callback(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_locator::set)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_locator_free(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_locator::free)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_locator_recount(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_locator::recount)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_locator_add(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_locator::add)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_locator_remove(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_locator::remove)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_locator_handle(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_locator::handle)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_visibility_look(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_visibility::look)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_visibility_reveal(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_visibility::reveal)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_visibility_loop(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_visibility::loop_nodes)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_visibility_obscured(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_visibility::obscured)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_visibility_on(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_visibility::on)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_visibility_hidden(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_visibility::hidden)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_visibility_adjust(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_visibility::adjust)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_access_exists(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_access::exists)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_access_type(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_access::item_type)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_access_marbles(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_access::marbles)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_access_count(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_access::count)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_access_visible(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_access::visible)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_access_display(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_access::display)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_access_pickup(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, pool_access::pickup)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_npc_temp_profiles(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, npc_temp::profiles)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_npc_temp_init(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, npc_temp::init)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_npc_temp_save(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, npc_temp::save)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_npc_temp_load(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, npc_temp::load)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_npc_temp_change(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, npc_temp::change)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_sector_transfer_movable(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, sector_transfer::movable)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_sector_transfer_world(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, sector_transfer::world)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_sector_transfer_objects(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, sector_transfer::objects)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_sector_transfer_reach(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, sector_transfer::reach)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_sector_transfer_load(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, sector_transfer::load)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_slots_free(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_slots::free)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_slots_used(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_slots::used)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_slots_resize(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_slots::resize)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_slots_add(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_slots::add)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_slots_remove(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_slots::remove)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_bombs_free(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_bombs::free)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_bombs_used(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_bombs::used)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_bombs_add(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_bombs::add)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_bombs_remove(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_bombs::remove)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_bombs_remove_item(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_bombs::remove_item)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_bombs_find(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_bombs::find)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_bombs_buried(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_bombs::buried)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_bombs_tripwire(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_bombs::tripwire)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_store_find(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_store::find)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_store_contains(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_store::contains)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_store_add(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_store::add)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_store_remove(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_store::remove)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_store_update(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_store::update)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_store_clear(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_store::clear)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_store_amount(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_store::amount)
}

/// # Safety
/// Synchronous native host as for `ja2_save_object_write`.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_store_prune(host: Ja2ObjectWriteHost) -> u32 {
    dispatch(host, world_store::prune)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn schedule_write_and_other_hosted_writers_reject_invalid_hosts() {
        for write in [
            ja2_save_merc_availability_write,
            ja2_save_lua_globals_write,
            ja2_save_autosave_slots_write,
            ja2_save_email_data_write,
            ja2_save_hidden_towns_write,
            ja2_save_briefing_write,
            ja2_save_encyclopedia_write,
            ja2_save_campaign_stats_write,
            ja2_save_incident_stats_write,
            ja2_save_dynamic_dialogue_write,
            ja2_save_pmc_write,
            ja2_save_knowledge_write,
            ja2_save_merc_profiles_write,
            ja2_save_merc_profile_write,
            ja2_save_soldiers_write,
            ja2_save_soldier_write,
            ja2_save_merc_path_write,
            ja2_save_map_temp_write,
            ja2_save_map_next,
            ja2_save_map_visit,
            ja2_save_map_load,
            ja2_save_map_add,
            ja2_save_map_retrieve,
            ja2_save_map_replay_load,
            ja2_save_map_replay_roof,
            ja2_save_map_replay_on_roof,
            ja2_save_map_rewrite_graphic,
            ja2_save_map_rewrite_openable,
            ja2_save_map_record_add_struct,
            ja2_save_map_record_add_object,
            ja2_save_map_record_remove_object,
            ja2_save_map_record_remove_struct,
            ja2_save_map_record_remove_roof,
            ja2_save_map_record_remove_on_roof,
            ja2_save_map_record_mines,
            ja2_save_map_record_remove_mine,
            ja2_save_map_record_sector_add_struct,
            ja2_save_map_record_sector_add_object,
            ja2_save_map_record_sector_remove_struct,
            ja2_save_map_record_sector_remove_object,
            ja2_save_map_record_exit_grid,
            ja2_save_map_record_openable,
            ja2_save_map_record_window,
            ja2_save_map_apply_blood,
            ja2_save_map_apply_add_mine,
            ja2_save_map_apply_remove_mine,
            ja2_save_map_apply_damage,
            ja2_save_map_apply_decal,
            ja2_save_map_apply_window,
            ja2_save_map_apply_openable,
            ja2_save_map_cache_enable,
            ja2_save_map_cache_get,
            ja2_save_map_cache_open,
            ja2_save_map_cache_write,
            ja2_save_map_cache_close,
            ja2_save_map_cache_save,
            ja2_save_map_revealed_save,
            ja2_save_map_revealed_load,
            ja2_save_map_revealed_set_bit,
            ja2_save_map_revealed_apply,
            ja2_save_map_revealed_capture,
            ja2_save_map_corpses_save,
            ja2_save_map_corpses_load,
            ja2_save_map_corpses_append,
            ja2_save_map_corpses_sector_save,
            ja2_save_map_corpses_sector_load,
            ja2_save_map_doors_trash_table,
            ja2_save_map_doors_save_table,
            ja2_save_map_doors_load_table,
            ja2_save_map_doors_trash_status,
            ja2_save_map_doors_save_status,
            ja2_save_map_doors_load_status,
            ja2_save_map_items_save,
            ja2_save_map_items_load,
            ja2_save_map_items_count,
            ja2_save_map_items_restore,
            ja2_save_map_items_flush,
            ja2_save_embedded_write,
            ja2_save_message_write,
            ja2_save_opponent_write,
            ja2_save_lua_write,
            ja2_save_sector_write,
            ja2_save_movement_write,
            ja2_save_patrol_write,
            ja2_save_mines_write,
            ja2_save_general_write,
            ja2_save_rebel_write,
            ja2_save_asd_write,
            ja2_save_individual_militia_write,
            ja2_save_militia_record_write,
            ja2_save_cursor_write,
            ja2_save_vehicle_write,
            ja2_save_vehicle_movement_write,
            ja2_save_schedule_write,
            ja2_save_npc_quotes_write,
            ja2_save_backup_quotes_write,
            ja2_save_civ_quotes_write,
            ja2_save_orders_write,
            ja2_save_shipping_write,
            ja2_save_renewal_write,
            ja2_save_leave_write,
            ja2_save_strategic_ai_write,
            ja2_save_team_turn_write,
            ja2_save_creature_write,
            ja2_save_explosion_write,
            ja2_save_bullet_write,
            ja2_save_physics_write,
            ja2_save_real_object_write,
        ] {
            let mut byte = 0u8;
            let context = (&mut byte as *mut u8).cast();
            for host in [
                Ja2ObjectWriteHost {
                    context,
                    event: None,
                },
                Ja2ObjectWriteHost {
                    context: core::ptr::null_mut(),
                    event: Some(event),
                },
            ] {
                // SAFETY: rejected before any callback.
                assert_eq!(unsafe { write(host) }, 2);
            }
        }
    }
    #[test]
    fn dealer_write_status() {
        unsafe extern "C" fn reply(
            p: *mut core::ffi::c_void,
            _: u8,
            _: u32,
            _: u8,
        ) -> Ja2ObjectWriteReply {
            // SAFETY: the test lends a live u32 for this synchronous call.
            Ja2ObjectWriteReply {
                status: unsafe { *p.cast::<u32>() },
                value: 0,
            }
        }
        for write in [ja2_save_dealer_write, ja2_save_dealer_item_write] {
            for mut status in [0u32, 1, u32::MAX] {
                let context = (&mut status as *mut u32).cast();
                for (context, event, result) in [
                    (
                        context,
                        Some(reply as unsafe extern "C" fn(_, _, _, _) -> _),
                        if status == 0 { 0 } else { 2 },
                    ),
                    (context, None, 2),
                    (core::ptr::null_mut(), Some(reply), 2),
                ] {
                    // SAFETY: valid test context or rejection before dispatch.
                    assert_eq!(
                        unsafe { write(Ja2ObjectWriteHost { context, event }) },
                        result
                    );
                }
            }
        }
    }
    unsafe extern "C" fn event(
        _: *mut core::ffi::c_void,
        _: u8,
        _: u32,
        _: u8,
    ) -> Ja2ObjectWriteReply {
        panic!("Nullhost darf nicht aufgerufen werden")
    }
    #[test]
    fn invalid_hosts_and_arguments_never_dispatch() {
        let mut byte = 0u8;
        let context = (&mut byte as *mut u8).cast();
        for kind in 0..4 {
            for host in [
                Ja2ObjectWriteHost {
                    context: core::ptr::null_mut(),
                    event: Some(event),
                },
                Ja2ObjectWriteHost {
                    context,
                    event: None,
                },
                Ja2ObjectWriteHost {
                    context: core::ptr::null_mut(),
                    event: None,
                },
            ] {
                // SAFETY: Ungültige Hosts werden vor jedem Callback zurückgewiesen.
                assert_eq!(unsafe { ja2_save_object_write(host, kind, 0) }, 2);
            }
        }
        for (kind, map) in [(4, 0), (255, 0), (0, 2), (0, 255)] {
            assert_eq!(
                unsafe {
                    ja2_save_object_write(
                        Ja2ObjectWriteHost {
                            context,
                            event: Some(event),
                        },
                        kind,
                        map,
                    )
                },
                2
            );
        }
    }
}
