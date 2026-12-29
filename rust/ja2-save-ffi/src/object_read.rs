use ja2_core::save::object_read::{self, Host};
use ja2_core::save::IoAbort;
use object_read::effects::Effect;

/// # Safety
/// Exclusive synchronous host as in `ja2_save_object_read`; no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_legacy_smoke(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::effects::legacy_smoke)
}

/// # Safety
/// Exclusive synchronous host as in `ja2_save_object_read`; no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_write_map_smoke(host: Ja2ObjectReadHost) -> u32 {
    block(host, |h| Effect::Smoke.write(h))
}

/// # Safety
/// Exclusive synchronous host as in `ja2_save_object_read`; no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_read_map_smoke(host: Ja2ObjectReadHost) -> u32 {
    block(host, |h| Effect::Smoke.read(h))
}

/// # Safety
/// Exclusive synchronous host as in `ja2_save_object_read`; no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_write_map_light(host: Ja2ObjectReadHost) -> u32 {
    block(host, |h| Effect::Light.write(h))
}

/// # Safety
/// Exclusive synchronous host as in `ja2_save_object_read`; no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_read_map_light(host: Ja2ObjectReadHost) -> u32 {
    block(host, |h| Effect::Light.read(h))
}

#[repr(C)]
pub struct Ja2ObjectReadReply {
    pub status: u32,
    pub value: u32,
}
#[repr(C)]
pub struct Ja2ObjectReadHost {
    pub context: *mut core::ffi::c_void,
    pub event: Option<unsafe extern "C" fn(*mut core::ffi::c_void, u8, u32) -> Ja2ObjectReadReply>,
}
struct Callback(Ja2ObjectReadHost);
impl Host for Callback {
    fn event(&mut self, action: u8, value: u32) -> Result<u32, IoAbort> {
        // SAFETY: Exklusiver synchroner Host; C++ sichert jede Ausnahme lokal.
        let reply = unsafe { (self.0.event.ok_or(IoAbort)?)(self.0.context, action, value) };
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
pub unsafe extern "C" fn ja2_save_object_read(host: Ja2ObjectReadHost, kind: u8) -> u32 {
    if host.context.is_null() || host.event.is_none() || kind > 3 {
        return 2;
    }
    match object_read::read(&mut Callback(host), kind) {
        Ok(true) => 1,
        Ok(false) => 0,
        Err(IoAbort) => 2,
    }
}

fn block(host: Ja2ObjectReadHost, run: impl FnOnce(&mut Callback) -> Result<bool, IoAbort>) -> u32 {
    if host.context.is_null() || host.event.is_none() {
        return 2;
    }
    match run(&mut Callback(host)) {
        Ok(done) => u32::from(done),
        Err(IoAbort) => 2,
    }
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_incident_stats_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::history::incident_stats)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_campaign_stats_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::history::campaign_stats)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_dynamic_dialogue_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::history::dynamic_dialogue)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pmc_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::history::pmc)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_asd_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::history::asd)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_quote_block_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::quotes::quote_block)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_quote_slot_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::quotes::quote_slot)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_replace_quotes_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::quotes::replace_quotes)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_main_quotes_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::quotes::main_quotes)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_backup_quotes_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::quotes::backup_quotes)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_schedule_list_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::quotes::schedule_list)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_quests_read(host: Ja2ObjectReadHost, count: u8) -> u32 {
    block(host, |h| object_read::blocks::quests(h, count))
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_opponents_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::blocks::opponents)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_watched_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::blocks::watched)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_prerandom_read(host: Ja2ObjectReadHost, bmp: u8) -> u32 {
    block(host, |h| object_read::blocks::prerandom(h, bmp))
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_meanwhile_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::blocks::meanwhile)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_strategic_status_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::blocks::strategic_status)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_merc_availability_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::campaign::merc_availability)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_profile_types_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::campaign::profile_types)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_lua_globals_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::campaign::lua_globals)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_obsolete_vehicles_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::campaign::obsolete_vehicles)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_autosave_slots_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::campaign::autosave_slots)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_email_versions_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::campaign::email_versions)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_hidden_towns_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::campaign::hidden_towns)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_briefing_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::campaign::briefing)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_encyclopedia_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::campaign::encyclopedia)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_bullets_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::combat::bullets)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_physics_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::combat::physics)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_air_raid_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::combat::air_raid)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_team_turns_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::combat::team_turns)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_explosions_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::combat::explosions)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_town_loyalty_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::strategic::town_loyalty)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_creatures_read(host: Ja2ObjectReadHost, version: u32) -> u32 {
    block(host, |h| object_read::strategic::creatures(h, version))
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_light_effects_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::strategic::light_effects)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_item_cursor_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::strategic::item_cursor)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_civ_quotes_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::strategic::civ_quotes)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_squads_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::groups::squads)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_movement_groups_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::groups::movement_groups)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_player_group_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::groups::player_group)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_enemy_group_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::groups::enemy_group)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_waypoints_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::groups::waypoints)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_merc_path_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::paths::merc_path)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_vehicles_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::paths::vehicles)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_militia_paths_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::paths::militia_paths)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_legacy_vehicle_groups_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::paths::legacy_vehicle_groups)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pending_vehicle_groups_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::paths::pending_vehicle_groups)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_renewals_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::delivery::renewals)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_leave_fields_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::delivery::leave_fields)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_bobby_orders_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::delivery::bobby_orders)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_postal_list_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::delivery::postal_list)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_leave_list_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::delivery::leave_list)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_strategic_events_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::missions::strategic_events)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_militia_record_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::missions::militia_record)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_individual_militia_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::missions::individual_militia)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_refresh_missions_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::missions::refresh_missions)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_rebel_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::missions::rebel)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_strategic_info_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::mapstate::strategic_info)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_underground_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::mapstate::underground)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_mine_list_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::mapstate::mine_list)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_mines_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::mapstate::mines)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_map_messages_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::mapstate::map_messages)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_keys_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::dealers::keys)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_dealer_count_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::dealers::dealer_count)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_dealer_restore_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::dealers::dealer_restore)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_dealer_special_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::dealers::dealer_special)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_dealer_inventory_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::dealers::dealer_inventory)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_object_shell_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::object_shell)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_soldier_table_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::soldiers::table)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_profile_table_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::profiles::table)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_profile_inventory_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::profiles::inventory)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_profile_opinions_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::profiles::opinions)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_tactical_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::prefix::tactical)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_clock_write(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::prefix::clock_write)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_clock_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::prefix::clock_read)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_laptop_write(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::prefix::laptop_write)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_laptop_read(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::prefix::laptop_read)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_restore_file(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::embedded::restore_file)
}

/// # Safety
/// As for `ja2_save_object_read`: exclusive synchronous callback, no unwinding.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_load_mail(host: Ja2ObjectReadHost) -> u32 {
    block(host, object_read::embedded::load_mail)
}

#[cfg(test)]
mod tests {
    use super::*;
    unsafe extern "C" fn event(_: *mut core::ffi::c_void, _: u8, _: u32) -> Ja2ObjectReadReply {
        panic!("Nullhost darf nicht aufgerufen werden")
    }
    #[test]
    fn readers_reject_missing_host() {
        for read in [
            ja2_save_restore_file,
            ja2_save_load_mail,
            ja2_save_soldier_table_read,
            ja2_save_profile_table_read,
            ja2_save_profile_inventory_read,
            ja2_save_profile_opinions_read,
            ja2_save_strategic_info_read,
            ja2_save_underground_read,
            ja2_save_mine_list_read,
            ja2_save_mines_read,
            ja2_save_map_messages_read,
            ja2_save_strategic_events_read,
            ja2_save_militia_record_read,
            ja2_save_individual_militia_read,
            ja2_save_refresh_missions_read,
            ja2_save_rebel_read,
            ja2_save_incident_stats_read,
            ja2_save_campaign_stats_read,
            ja2_save_dynamic_dialogue_read,
            ja2_save_pmc_read,
            ja2_save_asd_read,
            ja2_save_quote_block_read,
            ja2_save_quote_slot_read,
            ja2_save_replace_quotes_read,
            ja2_save_main_quotes_read,
            ja2_save_backup_quotes_read,
            ja2_save_schedule_list_read,
            ja2_save_renewals_read,
            ja2_save_leave_fields_read,
            ja2_save_leave_list_read,
            ja2_save_bobby_orders_read,
            ja2_save_postal_list_read,
        ] {
            let host = Ja2ObjectReadHost {
                context: core::ptr::null_mut(),
                event: Some(event),
            };
            // SAFETY: Null contexts must be rejected before the first event.
            assert_eq!(unsafe { read(host) }, 2);
        }
    }
    #[test]
    fn invalid_hosts_and_arguments_never_dispatch() {
        let mut byte = 0u8;
        let context = (&mut byte as *mut u8).cast();
        for kind in 0..4 {
            for host in [
                Ja2ObjectReadHost {
                    context: core::ptr::null_mut(),
                    event: Some(event),
                },
                Ja2ObjectReadHost {
                    context,
                    event: None,
                },
                Ja2ObjectReadHost {
                    context: core::ptr::null_mut(),
                    event: None,
                },
            ] {
                // SAFETY: Ungültige Hosts werden vor jedem Callback zurückgewiesen.
                assert_eq!(unsafe { ja2_save_object_read(host, kind) }, 2);
            }
        }
    }
}
