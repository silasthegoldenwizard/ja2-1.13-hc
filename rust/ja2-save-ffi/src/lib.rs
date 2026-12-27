#![deny(unsafe_op_in_unsafe_fn)]

mod buffer;
mod campaign_span;
mod candidate;
mod cursor_span;
mod dealer_span;
mod delivery_span;
mod dialogue;
mod pool_capture;
pub use pool_capture::*;
mod read_header;
pub use read_header::*;
mod scan;
pub use scan::*;
mod display;
mod division_span;
mod dossier;
mod explosion_span;
mod file_mail;
mod finance;
mod flight_span;
mod general_span;
mod groups;
mod history_span;
mod inventory;
mod laptop_span;
mod ledger;
mod mail;
mod map_knowledge;
mod messages;
mod militia_span;
mod movement;
mod pages;
mod patrol;
mod postal_span;
mod posting;
mod preflight;
mod preflight_chain;
mod rebel_span;
mod roster;
mod route;
mod schedule;
mod scroll;
mod sector;
mod soldier_span;
mod squads;
mod strategic_ai_span;
mod strategic_span;
mod turn_span;
mod vehicle;
mod world_item;

use ja2_core::save::{self, FileName};

#[repr(C)]
#[derive(Copy, Clone)]
pub struct Ja2SaveName {
    pub kind: u32,
    pub number: u32,
}

#[repr(C)]
#[derive(Copy, Clone)]
pub struct Ja2SaveVersion {
    pub bytes: [u8; 16],
}

#[repr(C)]
#[derive(Copy, Clone)]
pub struct Ja2SaveDescription {
    pub wide: [i32; 128],
}

#[repr(C)]
#[derive(Copy, Clone)]
pub struct Ja2SaveHint {
    pub kind: u32,
    pub number: i32,
    pub show_date: u32,
    pub enabled: u32,
}

#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2SaveLayout {
    pub rows: u8,
    pub height: u8,
    pub step: u8,
    pub text_y: u8,
    pub selected: u8,
    pub normal: u8,
}

#[no_mangle]
pub extern "C" fn ja2_save_layout(option: u8) -> Ja2SaveLayout {
    let layout = save::slot_layout(option);
    Ja2SaveLayout {
        rows: layout.rows,
        height: layout.height,
        step: layout.step,
        text_y: layout.text_y,
        selected: layout.selected,
        normal: layout.normal,
    }
}

#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2SaveTurn {
    pub page: u16,
    pub start: u16,
    pub previous: u16,
    pub next: u16,
}

#[no_mangle]
pub extern "C" fn ja2_save_turn(page: u16, forward: u8) -> Ja2SaveTurn {
    let action = |enabled| match enabled {
        None => 0,
        Some(true) => 1,
        Some(false) => 2,
    };
    match save::turn_page(page, forward != 0) {
        Some(turn) => Ja2SaveTurn {
            page: turn.page,
            start: turn.start,
            previous: action(turn.previous),
            next: action(turn.next),
        },
        None => Ja2SaveTurn {
            page: u16::MAX,
            start: 0,
            previous: 0,
            next: 0,
        },
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_select(current: i32, requested: u8, saving: u8, occupied: u8) -> u32 {
    match save::select_slot(current, requested, saving != 0, occupied != 0) {
        save::Selection::Ignore => 0,
        save::Selection::Select => 1,
        save::Selection::EditDescription => 2,
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_shortcut(key: u32) -> u32 {
    save::slot_shortcut(key).map_or(u32::MAX, u32::from)
}

#[no_mangle]
pub extern "C" fn ja2_save_navigate(
    page: u16,
    width: u16,
    current: i32,
    saving: u8,
    up: u8,
    occupied: u32,
) -> u32 {
    save::navigate_slot(page, width, current, saving != 0, up != 0, occupied)
        .map_or(u32::MAX, u32::from)
}

#[no_mangle]
pub extern "C" fn ja2_save_hint(
    page: u16,
    start: u16,
    row: u8,
    saving: u8,
    occupied: u8,
    time_valid: u8,
) -> Ja2SaveHint {
    use save::SlotLabel;
    let hint = save::slot_hint(
        page,
        start,
        row,
        saving != 0,
        occupied != 0,
        time_valid != 0,
    );
    let (kind, number) = match hint.label {
        SlotLabel::Quick => (0, 0),
        SlotLabel::Timed(n) => (1, n),
        SlotLabel::EndTurn(n) => (2, n),
        SlotLabel::Regular(n) => (3, n),
    };
    Ja2SaveHint {
        kind,
        number,
        show_date: u32::from(hint.show_date),
        enabled: u32::from(hint.enabled),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_delivery_action(step: u8, version: u32, header: u32) -> u8 {
    use save::{DeliveryAction::*, DeliveryStep::*};
    let part = match step {
        1 => VehicleMovement,
        2 => PlayerKnowledge,
        3 => Contracts,
        4 => LeftItems,
        5 => Fuel,
        6 => Orders,
        7 => LegacyOrders,
        8 => Shipments,
        _ => return u8::MAX,
    };
    match part.action(version, header) {
        Skip => 0,
        ReadOldGroups => 1,
        ReadGroups => 2,
        ResetKnowledge => 3,
        ReadContracts => 4,
        ReadLeftItems => 5,
        AddFuel => 6,
        ReadOrders => 7,
        TransferOrders => 8,
        ReadShipments => 9,
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_campaign_block(block: u8, version: u32) -> u8 {
    campaign_block(block, version)
}

#[no_mangle]
pub extern "C" fn ja2_save_campaign_block_confirm(block: u8, version: u32, action: u8) -> u8 {
    u8::from(action <= 1 && action == campaign_block(block, version))
}

fn campaign_block(block: u8, version: u32) -> u8 {
    use save::CampaignBlock::*;
    let part = match block {
        1 => MercProfiles,
        2 => LegacyProfileTypes,
        3 => LuaGlobals,
        4 => LegacyVehicles,
        5 => SaveData,
        6 => Email,
        7 => HiddenTowns,
        8 => Briefing,
        9 => ItemVisibility,
        10 => StatisticsAndIncident,
        11 => Dialogue,
        _ => return u8::MAX,
    };
    u8::from(part.is_present(version))
}

#[no_mangle]
pub extern "C" fn ja2_save_final_action(step: u8, version: u32) -> u8 {
    final_action(step, version)
}

#[no_mangle]
pub extern "C" fn ja2_save_final_action_confirm(step: u8, version: u32, action: u8) -> u8 {
    u8::from(action != u8::MAX && action == final_action(step, version))
}

fn final_action(step: u8, version: u32) -> u8 {
    use save::{FinalLoadAction::*, FinalLoadStep::*};
    let part = match step {
        1 => SpecialDivision,
        2 => DivisionUpdate,
        3 => IndividualMilitia,
        _ => return u8::MAX,
    };
    match part.action(version) {
        Initialize | KeepUpdates => 0,
        Load => 1,
        ReplaceUpdates { minutes } => minutes,
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_merc_intro(all: u8, day: u32, bookmarked: u8, sent: u8) -> u8 {
    u8::from(save::send_merc_intro(all, day, bookmarked != 0, sent != 0))
}

#[no_mangle]
pub extern "C" fn ja2_save_cancel_orders(version: u32) -> u8 {
    u8::from(save::cancel_legacy_orders(version))
}

#[no_mangle]
pub extern "C" fn ja2_save_tixa_map(version: u32, sci_fi: u8, crepitus: u8) -> u8 {
    u8::from(save::use_alternate_tixa_map(
        version,
        sci_fi != 0,
        crepitus != 0,
    ))
}

#[no_mangle]
pub extern "C" fn ja2_save_merc_day(version: u32, last_index: u8) -> u8 {
    u8::from(save::check_merc_day(version, last_index))
}

#[repr(C)]
pub struct Ja2MercOffers {
    pub rows: [[u8; 3]; 255],
}

#[no_mangle]
pub extern "C" fn ja2_save_merc_index(day: u32, offers: Ja2MercOffers) -> u8 {
    save::repaired_merc_index(day, &offers.rows).unwrap_or(u8::MAX)
}

#[no_mangle]
pub extern "C" fn ja2_save_merc_intro_confirm(
    all: u8,
    day: u32,
    bookmarked: u8,
    sent: u8,
    action: u8,
) -> u8 {
    u8::from(action == ja2_save_merc_intro(all, day, bookmarked, sent))
}

#[no_mangle]
pub extern "C" fn ja2_save_cancel_orders_confirm(version: u32, action: u8) -> u8 {
    u8::from(action == ja2_save_cancel_orders(version))
}

#[no_mangle]
pub extern "C" fn ja2_save_tixa_map_confirm(
    version: u32,
    sci_fi: u8,
    crepitus: u8,
    action: u8,
) -> u8 {
    u8::from(action == ja2_save_tixa_map(version, sci_fi, crepitus))
}

#[no_mangle]
pub extern "C" fn ja2_save_merc_day_confirm(version: u32, last_index: u8, action: u8) -> u8 {
    u8::from(action == ja2_save_merc_day(version, last_index))
}

#[no_mangle]
pub extern "C" fn ja2_save_merc_index_confirm(day: u32, offers: Ja2MercOffers, action: u8) -> u8 {
    u8::from(action == ja2_save_merc_index(day, offers))
}

#[no_mangle]
pub extern "C" fn ja2_save_entry_alternate(alternate: u8) -> u8 {
    u8::from(save::entry_alternate(alternate))
}

#[no_mangle]
pub extern "C" fn ja2_save_entry_alternate_confirm(alternate: u8, candidate: u8) -> u8 {
    u8::from(candidate == ja2_save_entry_alternate(alternate))
}

#[no_mangle]
pub extern "C" fn ja2_save_entry_world(version: u32, world_loaded: u8) -> u8 {
    u8::from(save::restore_sector(version, world_loaded != 0))
}

#[no_mangle]
pub extern "C" fn ja2_save_entry_world_confirm(
    version: u32,
    world_loaded: u8,
    candidate: u8,
) -> u8 {
    u8::from(candidate == ja2_save_entry_world(version, world_loaded))
}

#[no_mangle]
pub extern "C" fn ja2_save_entry_sector(x: i16, y: i16) -> u8 {
    u8::from(save::entry_sector(x, y))
}

#[no_mangle]
pub extern "C" fn ja2_save_entry_sector_confirm(x: i16, y: i16, candidate: u8) -> u8 {
    u8::from(candidate == ja2_save_entry_sector(x, y))
}

#[no_mangle]
pub extern "C" fn ja2_save_entry_heli(coordinate: i16) -> u8 {
    u8::from(save::entry_heli(coordinate))
}

#[no_mangle]
pub extern "C" fn ja2_save_entry_heli_confirm(coordinate: i16, candidate: u8) -> u8 {
    u8::from(candidate == ja2_save_entry_heli(coordinate))
}

#[test]
fn world_entry() {
    assert_eq!(ja2_save_entry_alternate(2), 1);
    assert_eq!(ja2_save_entry_alternate_confirm(2, 1), 1);
    assert_eq!(ja2_save_entry_alternate_confirm(2, 129), 0);
    assert_eq!(ja2_save_entry_world(50, 255), 1);
    assert_eq!(ja2_save_entry_world_confirm(50, 255, 1), 1);
    assert_eq!(ja2_save_entry_world_confirm(50, 255, 129), 0);
    assert_eq!(ja2_save_entry_sector(-256, 32767), 1);
    assert_eq!(ja2_save_entry_sector_confirm(-256, 32767, 1), 1);
    assert_eq!(ja2_save_entry_sector_confirm(-256, 32767, 129), 0);
    assert_eq!(ja2_save_entry_heli(-1), 1);
    assert_eq!(ja2_save_entry_heli_confirm(-1, 1), 1);
    assert_eq!(ja2_save_entry_heli_confirm(-1, 129), 0);
}

#[no_mangle]
pub extern "C" fn ja2_save_restore_sector(version: u32, world_loaded: u8) -> u8 {
    u8::from(save::restore_sector(version, world_loaded != 0))
}

#[no_mangle]
pub extern "C" fn ja2_save_restore_light(level: i8) -> u8 {
    u8::from(save::restore_ambient_light(level))
}

#[no_mangle]
pub extern "C" fn ja2_save_end_load(flags: u32) -> u32 {
    save::end_tactical_load(flags)
}

#[no_mangle]
pub extern "C" fn ja2_save_restore_lock(attack_count: u8) -> u8 {
    u8::from(save::restore_ui_lock(attack_count))
}

#[no_mangle]
pub extern "C" fn ja2_save_restore_visibility(flags: u32) -> u32 {
    save::restore_visibility(flags)
}

#[no_mangle]
pub extern "C" fn ja2_save_pending_teams(flags: u32) -> u8 {
    u8::from(save::reset_pending_teams(flags))
}

#[no_mangle]
pub extern "C" fn ja2_save_restore_sector_confirm(
    version: u32,
    world_loaded: u8,
    action: u8,
) -> u8 {
    u8::from(action == ja2_save_restore_sector(version, world_loaded))
}

#[no_mangle]
pub extern "C" fn ja2_save_restore_light_confirm(level: i8, action: u8) -> u8 {
    u8::from(action == ja2_save_restore_light(level))
}

#[no_mangle]
pub extern "C" fn ja2_save_end_load_confirm(flags: u32, action: u32) -> u8 {
    u8::from(action == ja2_save_end_load(flags))
}

#[no_mangle]
pub extern "C" fn ja2_save_restore_lock_confirm(attack_count: u8, action: u8) -> u8 {
    u8::from(action == ja2_save_restore_lock(attack_count))
}

#[no_mangle]
pub extern "C" fn ja2_save_restore_visibility_confirm(flags: u32, action: u32) -> u8 {
    u8::from(action == ja2_save_restore_visibility(flags))
}

#[no_mangle]
pub extern "C" fn ja2_save_pending_teams_confirm(flags: u32, action: u8) -> u8 {
    u8::from(action == ja2_save_pending_teams(flags))
}

#[no_mangle]
pub extern "C" fn ja2_save_relocate_pilot_confirm(version: u32, set_up: u8, action: u8) -> u8 {
    u8::from(action == ja2_save_relocate_pilot(version, set_up))
}

#[no_mangle]
pub extern "C" fn ja2_save_pilot_location_confirm(draw: u32, action: u16) -> u8 {
    u8::from(action == ja2_save_pilot_location(draw))
}

#[no_mangle]
pub extern "C" fn ja2_save_legacy_mercs_confirm(
    version: u32,
    site_went_down: u8,
    action: u8,
) -> u8 {
    u8::from(action == ja2_save_legacy_mercs(version, site_went_down))
}

#[no_mangle]
pub extern "C" fn ja2_save_refuel_sites_confirm(version: u32, action: u8) -> u8 {
    u8::from(action == ja2_save_refuel_sites(version))
}

#[no_mangle]
pub extern "C" fn ja2_save_speck_payments_confirm(version: u32, action: u8) -> u8 {
    u8::from(action == ja2_save_speck_payments(version))
}

#[no_mangle]
pub extern "C" fn ja2_save_raid_start_confirm(version: u32, action: u16) -> u8 {
    u8::from(action == ja2_save_raid_start(version))
}

#[no_mangle]
pub extern "C" fn ja2_save_relocate_pilot(version: u32, set_up: u8) -> u8 {
    u8::from(save::relocate_pilot(version, set_up != 0))
}

/// Low byte: column. High byte: row. Zero keeps the current location.
#[no_mangle]
pub extern "C" fn ja2_save_pilot_location(draw: u32) -> u16 {
    save::pilot_location(draw).map_or(0, |(x, y)| u16::from_le_bytes([x, y]))
}

#[no_mangle]
pub extern "C" fn ja2_save_legacy_mercs(version: u32, site_went_down: u8) -> u8 {
    let repairs = save::legacy_merc_repairs(version, site_went_down != 0);
    u8::from(repairs.clear_vehicle_repairs)
        | (u8::from(repairs.mark_first_visit) << 1)
        | (u8::from(repairs.transfer_contracts) << 2)
}

#[no_mangle]
pub extern "C" fn ja2_save_refuel_sites(version: u32) -> u8 {
    u8::from(save::refresh_refuel_sites(version))
}

#[no_mangle]
pub extern "C" fn ja2_save_speck_payments(version: u32) -> u8 {
    u8::from(save::estimate_speck_payments(version))
}

#[no_mangle]
pub extern "C" fn ja2_save_raid_start(version: u32) -> u16 {
    save::legacy_raid_start(version).unwrap_or(u16::MAX)
}

#[no_mangle]
pub extern "C" fn ja2_save_resume_plan_confirm(phase: u8, value: u32, candidate: u64) -> u8 {
    u8::from(candidate != 0 && candidate == ja2_save_resume_plan(phase, value))
}

/// Up to five actions, first action in the low byte. Zero rejects the phase.
#[no_mangle]
pub extern "C" fn ja2_save_resume_plan(phase: u8, value: u32) -> u64 {
    use save::{ResumeAction::*, ResumePhase::*};
    let plan = match phase {
        1 => FinishProgress,
        2 => RestoreScreen { screen: value },
        3 => ConfigureCheats {
            enabled: value != 0,
        },
        4 => RestoreTeams { flags: value },
        _ => return 0,
    };
    plan.actions().iter().rev().fold(0, |rest, action| {
        let code = match action {
            MarkLoaded => 1,
            CompleteProgress => 2,
            RemoveProgress => 3,
            InitializePanel => 4,
            SelectSoldier => 5,
            ResetSound => 6,
            PlayMusic => 7,
            EnableCheats => 8,
            DisableCheats => 9,
            ClearBusy => 10,
            CheckSquads => 11,
            RefreshDetection => 12,
            RefreshCosts => 13,
            RefreshLighting => 14,
        };
        (rest << 8) | code
    })
}

#[no_mangle]
pub extern "C" fn ja2_save_inventory_load(enabled: u8, completed: u8, result: u8) -> u8 {
    use save::InventoryLoad::*;
    let read = (completed != 0).then_some(result != 0);
    match save::inventory_load(enabled != 0, read) {
        Continue => 0,
        Read => 1,
        Reject => 2,
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_reinforcement_bound(pending: u32, spread: u16) -> u32 {
    save::reinforcement_bound(pending, spread).unwrap_or(0)
}

#[no_mangle]
pub extern "C" fn ja2_save_reinforcement_turn(turn: u32, minimum: u16, draw: u32) -> u32 {
    save::reinforcement_turn(turn, minimum, draw)
}

#[no_mangle]
pub extern "C" fn ja2_save_player_control(boxing: i8, status: u32) -> u64 {
    save::player_control_after_load(boxing, status).map_or(0, |flags| (1 << 32) | u64::from(flags))
}

#[no_mangle]
pub extern "C" fn ja2_save_drop_disguise(status: u32, flags: u32, new_traits: u8) -> u8 {
    u8::from(save::drop_loaded_disguise(status, flags, new_traits != 0))
}

#[no_mangle]
pub extern "C" fn ja2_save_inventory_load_confirm(
    enabled: u8,
    completed: u8,
    result: u8,
    candidate: u8,
) -> u8 {
    u8::from(candidate == ja2_save_inventory_load(enabled, completed, result))
}

#[no_mangle]
pub extern "C" fn ja2_save_reinforcement_bound_confirm(
    pending: u32,
    spread: u16,
    candidate: u32,
) -> u8 {
    u8::from(candidate == ja2_save_reinforcement_bound(pending, spread))
}

#[no_mangle]
pub extern "C" fn ja2_save_reinforcement_turn_confirm(
    turn: u32,
    minimum: u16,
    draw: u32,
    candidate: u32,
) -> u8 {
    u8::from(candidate == ja2_save_reinforcement_turn(turn, minimum, draw))
}

#[no_mangle]
pub extern "C" fn ja2_save_player_control_confirm(boxing: i8, status: u32, candidate: u64) -> u8 {
    u8::from(candidate == ja2_save_player_control(boxing, status))
}

#[no_mangle]
pub extern "C" fn ja2_save_drop_disguise_confirm(
    status: u32,
    flags: u32,
    new_traits: u8,
    candidate: u8,
) -> u8 {
    u8::from(candidate == ja2_save_drop_disguise(status, flags, new_traits))
}

#[no_mangle]
pub extern "C" fn ja2_save_section_action(section: u8, version: u32) -> u8 {
    section_action(section, version)
}

#[no_mangle]
pub extern "C" fn ja2_save_section_action_confirm(section: u8, version: u32, candidate: u8) -> u8 {
    u8::from(candidate != u8::MAX && candidate == section_action(section, version))
}

fn section_action(section: u8, version: u32) -> u8 {
    use save::{SectionAction::*, StrategicSection::*};
    let part = match section {
        1 => Loyalty,
        2 => Vehicles,
        3 => Militia,
        4 => Bullets,
        5 => Physics,
        6 => AirRaid,
        7 => TeamTurns,
        8 => Explosions,
        9 => Creatures,
        10 => Status,
        11 => Strategy,
        12 => Lights,
        13 => Watched,
        14 => Cursor,
        15 => Quotes,
        16 => Backup,
        17 => Meanwhile,
        18 => Schedules,
        _ => return u8::MAX,
    };
    match part.action(version) {
        Skip => 0,
        Read => 1,
        ReadChecked => 2,
        CopyCurrentMeanwhile => 3,
        ReplaceSchedules => 4,
    }
}

#[repr(C)]
#[derive(Copy, Clone)]
pub struct Ja2SaveMineRecords {
    pub count: u32,
    pub bytes_per_record: u16,
    pub next_table: u16,
}

#[no_mangle]
pub extern "C" fn ja2_save_mine_records(table: u16, count: i32) -> Ja2SaveMineRecords {
    use save::MineTable;
    let list = match table {
        1 => MineTable::Mines,
        2 => MineTable::Sectors,
        3 => MineTable::HeadMiners,
        _ => {
            return Ja2SaveMineRecords {
                count: 0,
                bytes_per_record: 0,
                next_table: 0,
            }
        }
    };
    let plan = list.records(count);
    Ja2SaveMineRecords {
        count: plan.count,
        bytes_per_record: plan.bytes_per_record.into(),
        next_table: match plan.next {
            Some(MineTable::Mines) => 1,
            Some(MineTable::Sectors) => 2,
            Some(MineTable::HeadMiners) => 3,
            None => 0,
        },
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_mine_records_confirm(
    table: u16,
    count: i32,
    records: u32,
    width: u16,
    next: u16,
) -> u8 {
    let plan = ja2_save_mine_records(table, count);
    u8::from(
        plan.bytes_per_record != 0
            && (plan.count, plan.bytes_per_record, plan.next_table) == (records, width, next),
    )
}

#[repr(C)]
#[derive(Copy, Clone)]
pub struct Ja2SaveGeneralLayout {
    pub extended: u8,
    pub refuel_sites: u8,
    pub logical_gap: u8,
}

#[no_mangle]
pub extern "C" fn ja2_save_general_layout(version: u32) -> Ja2SaveGeneralLayout {
    let plan = save::general_layout(version);
    Ja2SaveGeneralLayout {
        extended: u8::from(plan.extended),
        refuel_sites: plan.refuel_sites,
        logical_gap: plan.logical_gap,
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_general_layout_confirm(
    version: u32,
    candidate: Ja2SaveGeneralLayout,
) -> u8 {
    let plan = save::general_layout(version);
    u8::from(
        candidate.extended == u8::from(plan.extended)
            && candidate.refuel_sites == plan.refuel_sites
            && candidate.logical_gap == plan.logical_gap,
    )
}

#[repr(C)]
#[derive(Copy, Clone)]
pub struct Ja2SaveGeneralRestore {
    pub screen: u32,
    pub meanwhile_flags: u32,
}

#[no_mangle]
pub extern "C" fn ja2_save_general_restore(
    version: u32,
    screen: u32,
    old_flags: u16,
    flags: u32,
) -> Ja2SaveGeneralRestore {
    let (screen, meanwhile_flags) = save::general_restore(version, screen, old_flags, flags);
    Ja2SaveGeneralRestore {
        screen,
        meanwhile_flags,
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_general_restore_confirm(
    version: u32,
    screen: u32,
    old_flags: u16,
    flags: u32,
    candidate: Ja2SaveGeneralRestore,
) -> u8 {
    u8::from(
        (candidate.screen, candidate.meanwhile_flags)
            == save::general_restore(version, screen, old_flags, flags),
    )
}

#[no_mangle]
pub extern "C" fn ja2_save_dealer_status_count(version: u32) -> u8 {
    save::dealer_status_count(version)
}

#[no_mangle]
pub extern "C" fn ja2_save_dealer_status_count_confirm(version: u32, candidate: u8) -> u8 {
    u8::from(candidate == save::dealer_status_count(version))
}

#[repr(C)]
#[derive(Copy, Clone)]
pub struct Ja2SaveTableLayout {
    pub limit: u16,
    pub fixed: u16,
}

#[no_mangle]
pub extern "C" fn ja2_save_table_layout(version: u32, table: u8) -> Ja2SaveTableLayout {
    table_layout(version, table)
}

#[no_mangle]
pub extern "C" fn ja2_save_table_layout_confirm(
    version: u32,
    table: u8,
    candidate: Ja2SaveTableLayout,
) -> u8 {
    let expected = table_layout(version, table);
    u8::from(table <= 2 && candidate.limit == expected.limit && candidate.fixed == expected.fixed)
}

fn table_layout(version: u32, table: u8) -> Ja2SaveTableLayout {
    use save::{SavedTable, TableLayout};
    let layout = match table {
        0 => SavedTable::Keys.layout(version),
        1 => SavedTable::Smoke.layout(version),
        2 => SavedTable::Lights.layout(version),
        _ => TableLayout::Absent,
    };
    let (limit, fixed) = match layout {
        TableLayout::Absent => (0, 0),
        TableLayout::Fixed(n) => (n, n),
        TableLayout::Counted {
            limit,
            alignment_record,
        } => (limit, u16::from(alignment_record)),
    };
    Ja2SaveTableLayout { limit, fixed }
}

#[repr(C)]
#[derive(Copy, Clone)]
pub struct Ja2LegacyNpcScript {
    pub bytes: [u8; 28],
}

#[repr(C)]
#[derive(Copy, Clone)]
pub struct Ja2NpcScript {
    pub bytes: [u8; 40],
}

#[no_mangle]
pub extern "C" fn ja2_save_expand_npc_script(old: Ja2LegacyNpcScript) -> Ja2NpcScript {
    Ja2NpcScript {
        bytes: save::expand_npc_script(old.bytes),
    }
}

#[repr(C)]
#[derive(Copy, Clone, PartialEq, Eq)]
pub struct Ja2SaveNpcQuotes {
    pub profiles: u16,
    pub sectors: u8,
    pub first_refresh: u8,
}

#[no_mangle]
pub extern "C" fn ja2_save_npc_quotes(version: u32, backup: u8) -> Ja2SaveNpcQuotes {
    npc_quotes(version, backup)
}

#[no_mangle]
pub extern "C" fn ja2_save_npc_quotes_confirm(
    version: u32,
    backup: u8,
    candidate: Ja2SaveNpcQuotes,
) -> u8 {
    u8::from(candidate == npc_quotes(version, backup))
}

fn npc_quotes(version: u32, backup: u8) -> Ja2SaveNpcQuotes {
    let plan = save::npc_quotes(version, backup != 0);
    Ja2SaveNpcQuotes {
        profiles: plan.profiles,
        sectors: plan.sectors,
        first_refresh: plan.first_refresh,
    }
}

/// 0: keep all, 1: profiles, 2: profiles and civilians, 3: backup.
#[no_mangle]
pub extern "C" fn ja2_save_npc_replacement(
    version: u32,
    backup: u8,
    profiles: u32,
    sectors: u32,
) -> u8 {
    npc_replacement(version, backup, profiles, sectors)
}

#[no_mangle]
pub extern "C" fn ja2_save_npc_replacement_confirm(
    version: u32,
    backup: u8,
    profiles: u32,
    sectors: u32,
    candidate: u8,
) -> u8 {
    u8::from(candidate == npc_replacement(version, backup, profiles, sectors))
}

fn npc_replacement(version: u32, backup: u8, profiles: u32, sectors: u32) -> u8 {
    use save::QuoteReplacement::*;
    match save::quote_replacement(version, backup != 0, profiles, sectors) {
        None => 0,
        Some(Profiles) => 1,
        Some(ProfilesAndCivilians) => 2,
        Some(Backup) => 3,
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_knowledge_bytes(field: u8, version: u32) -> u32 {
    knowledge_bytes(field, version)
}

#[no_mangle]
pub extern "C" fn ja2_save_knowledge_bytes_confirm(field: u8, version: u32, candidate: u32) -> u8 {
    u8::from(candidate != u32::MAX && candidate == knowledge_bytes(field, version))
}

fn knowledge_bytes(field: u8, version: u32) -> u32 {
    use save::KnowledgeField::*;
    match field {
        0 => Quests,
        1 => Facts,
        2 => Lua,
        3 => PublicList,
        4 => Seen,
        5 => Location,
        6 => Level,
        7 => PublicLocation,
        8 => PublicLevel,
        9 => Volume,
        10 => NoiseGrid,
        _ => return u32::MAX,
    }
    .wire_bytes(version)
}

/// 0 aborts, 2 and 3 select the next laptop file, 6 completes this group.
#[no_mangle]
pub extern "C" fn ja2_save_file_next(file: u8, restored: u8, buffer_failed: u8) -> u8 {
    file_action(file, restored, buffer_failed)
}

#[no_mangle]
pub extern "C" fn ja2_save_file_next_confirm(
    file: u8,
    restored: u8,
    buffer_failed: u8,
    candidate: u8,
) -> u8 {
    u8::from((1..=5).contains(&file) && candidate == file_action(file, restored, buffer_failed))
}

fn file_action(file: u8, restored: u8, buffer_failed: u8) -> u8 {
    use save::{AfterTransfer::*, FileTransfer::*};
    let transfer = match file {
        1 => Finances,
        2 => History,
        3 => Files,
        4 => Maps,
        5 => Quotes,
        _ => return 0,
    };
    match transfer.after(restored != 0, buffer_failed != 0) {
        Abort => 0,
        ReadHistory => 2,
        ReadFiles => 3,
        Done => 6,
    }
}

#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Ja2SaveEmbeddedDecision {
    pub value: u32,
    pub complement: u32,
    pub copy: u32,
}

fn embedded_decision(value: u32) -> Ja2SaveEmbeddedDecision {
    Ja2SaveEmbeddedDecision {
        value,
        complement: !value,
        copy: value,
    }
}

/// 0 reject, 1 read, 2 write, 3 close, 4 accept. No borrowed handles.
fn restore_next(phase: u8, size: u32, success: u8) -> u8 {
    use save::{RestoreAction::*, RestorePhase::*};
    let phase = match phase {
        0 => Prefix,
        1 => Payload,
        2 => Write,
        3 => Close,
        _ => return 0,
    };
    match phase.after(size, success != 0) {
        Reject => 0,
        ReadPayload => 1,
        WritePayload => 2,
        CloseTarget => 3,
        Accept => 4,
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_restore_next(phase: u8, size: u32, success: u8) -> u8 {
    restore_next(phase, size, success)
}

#[no_mangle]
pub extern "C" fn ja2_save_restore_next_checked(
    phase: u8,
    size: u32,
    success: u8,
) -> Ja2SaveEmbeddedDecision {
    embedded_decision(restore_next(phase, size, success).into())
}

fn embedded_step(event: u8, size: u32, transferred: u32) -> u32 {
    use save::{EmbeddedEvent::*, EmbeddedStep::*};
    let event = match event {
        0 => Source,
        1 => PrefixWritten(transferred),
        2 => PrefixRead,
        3 => SourceRead(transferred),
        4 => DataWritten(transferred),
        _ => return 0,
    };
    match save::embedded_step(event, size) {
        Fail => 0,
        WriteSize => 1,
        Allocate => 2,
        WriteData => 3,
        Done => 4,
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_embedded_step(event: u8, size: u32, transferred: u32) -> u32 {
    embedded_step(event, size, transferred)
}

#[no_mangle]
pub extern "C" fn ja2_save_embedded_step_checked(
    event: u8,
    size: u32,
    transferred: u32,
) -> Ja2SaveEmbeddedDecision {
    embedded_decision(embedded_step(event, size, transferred))
}

#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Ja2SaveSoldierDecision {
    pub value: u32,
    pub complement: u32,
    pub copy: u32,
}

fn soldier_decision(value: u32) -> Ja2SaveSoldierDecision {
    Ja2SaveSoldierDecision {
        value,
        complement: !value,
        copy: value,
    }
}

fn soldier_slot(version: u32, active: u8) -> u32 {
    let Some(repairs) = save::soldier_slot(version, active) else {
        return 0;
    };
    1 | (u32::from(repairs.recover_cost) << 1)
        | (u32::from(repairs.fix_german_neutral) << 2)
        | (u32::from(repairs.reset_attacker) << 3)
}

#[no_mangle]
pub extern "C" fn ja2_save_soldier_slot(version: u32, active: u8) -> u32 {
    soldier_slot(version, active)
}

#[no_mangle]
pub extern "C" fn ja2_save_soldier_slot_checked(
    version: u32,
    active: u8,
) -> Ja2SaveSoldierDecision {
    soldier_decision(soldier_slot(version, active))
}

#[no_mangle]
pub extern "C" fn ja2_save_soldier_keys_checked(
    version: u32,
    present: u8,
) -> Ja2SaveSoldierDecision {
    soldier_decision(save::soldier_keys(version, present).into())
}

#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Ja2SavePathCount {
    pub bytes: [u8; 4],
}

#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Ja2SaveWaypointBytes {
    pub bytes: [u8; 9],
}

#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Ja2SaveWaypoint {
    pub sector: u32,
    pub eta: u32,
    pub speed: u8,
}

#[no_mangle]
pub extern "C" fn ja2_save_soldier_path_count(wire: Ja2SavePathCount) -> u32 {
    save::soldier_path_count(wire.bytes)
}

#[no_mangle]
pub extern "C" fn ja2_save_soldier_waypoint(wire: Ja2SaveWaypointBytes) -> Ja2SaveWaypoint {
    let node = save::soldier_waypoint(wire.bytes);
    Ja2SaveWaypoint {
        sector: node.sector,
        eta: node.eta,
        speed: node.speed,
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_soldier_keys(version: u32, present: u8) -> u32 {
    save::soldier_keys(version, present).into()
}

#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Ja2SaveLegacyOpinion {
    pub words: [u32; 5],
}

#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Ja2SaveOpinion {
    pub words: [u32; 6],
}

fn profile_prefix(version: u32) -> usize {
    save::profile_span::layout(version).map_or(0, |layout| layout.prefix())
}

fn profile_span(version: u32, available: usize, count: i32) -> usize {
    save::profile_span::layout(version)
        .and_then(|layout| layout.span(available, count))
        .unwrap_or(0)
}

/// Redundancy for detecting a damaged result, including a changed rejection (zero).
#[repr(C)]
pub struct Ja2SaveProfileExtent {
    pub value: usize,
    pub complement: usize,
    pub copy: usize,
}

impl Ja2SaveProfileExtent {
    fn new(value: usize) -> Self {
        Self {
            value,
            complement: !value,
            copy: value,
        }
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_profile_prefix(version: u32) -> usize {
    profile_prefix(version)
}

#[no_mangle]
pub extern "C" fn ja2_save_profile_span(version: u32, available: usize, count: i32) -> usize {
    profile_span(version, available, count)
}

#[no_mangle]
pub extern "C" fn ja2_save_profile_prefix_checked(version: u32) -> Ja2SaveProfileExtent {
    Ja2SaveProfileExtent::new(profile_prefix(version))
}

#[no_mangle]
pub extern "C" fn ja2_save_profile_span_checked(
    version: u32,
    available: usize,
    count: i32,
) -> Ja2SaveProfileExtent {
    Ja2SaveProfileExtent::new(profile_span(version, available, count))
}

#[no_mangle]
pub extern "C" fn ja2_save_opinion_columns(version: u32) -> u8 {
    save::opinion_columns(version)
}

#[no_mangle]
pub extern "C" fn ja2_save_expand_opinion(
    columns: u8,
    row: Ja2SaveLegacyOpinion,
) -> Ja2SaveOpinion {
    Ja2SaveOpinion {
        words: save::expand_opinion(columns, row.words),
    }
}

#[repr(C)]
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Ja2SaveProfileDecision {
    pub value: u32,
    pub complement: u32,
    pub copy: u32,
}

fn profile_decision(value: u32) -> Ja2SaveProfileDecision {
    Ja2SaveProfileDecision {
        value,
        complement: !value,
        copy: value,
    }
}

fn profile_count(version: u32) -> u32 {
    save::profile_count(version).into()
}

fn profile_action(version: u32, life: i8) -> u32 {
    let action = save::profile_action(version, life);
    u32::from(action.restore_body)
        | (u32::from(action.voice_from_slot) << 1)
        | (u32::from(action.type_from_table) << 2)
}

#[no_mangle]
pub extern "C" fn ja2_save_profile_count(version: u32) -> u32 {
    profile_count(version)
}

#[no_mangle]
pub extern "C" fn ja2_save_profile_action(version: u32, life: i8) -> u32 {
    profile_action(version, life)
}

#[no_mangle]
pub extern "C" fn ja2_save_profile_count_checked(version: u32) -> Ja2SaveProfileDecision {
    profile_decision(profile_count(version))
}

#[no_mangle]
pub extern "C" fn ja2_save_profile_action_checked(
    version: u32,
    life: i8,
) -> Ja2SaveProfileDecision {
    profile_decision(profile_action(version, life))
}

#[no_mangle]
pub extern "C" fn ja2_save_header_route(warning: u8, value: u8, tactical: u8) -> u32 {
    use save::{LoadEvent, LoadStep};
    let event = if warning == 0 {
        LoadEvent::Header(value)
    } else {
        LoadEvent::WarningAnswered {
            accepted: value == 2,
        }
    };
    match save::header_route(event, tactical != 0) {
        LoadStep::Fade => 0,
        LoadStep::ResumeAndFade => 1,
        LoadStep::WarnSaveVersion => 2,
        LoadStep::WarnGameVersion => 3,
        LoadStep::WarnBoth => 4,
        LoadStep::ReadError => 5,
        LoadStep::AskDelete => 6,
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_quick_load(occupied: u8, tactical: u8) -> u32 {
    match save::quick_load(occupied != 0, tactical != 0) {
        save::QuickLoad::Reject => 0,
        save::QuickLoad::Start => 1,
        save::QuickLoad::ResumeTimer => 2,
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_fade_pause(map: u8, paused: u8) -> u32 {
    match save::fade_pause(map != 0, paused != 0) {
        save::FadePause::Keep => 0,
        save::FadePause::ResumeMap => 1,
        save::FadePause::ToggleTwice => 2,
    }
}

#[repr(C)]
pub struct Ja2SaveCompletion {
    pub highlight: i32,
    pub message: u32,
}

#[no_mangle]
pub extern "C" fn ja2_save_completion(id: i32, last: u32) -> Ja2SaveCompletion {
    let (slot, notice) = save::completion(id, last);
    Ja2SaveCompletion {
        highlight: slot.unwrap_or(-1),
        message: match notice {
            save::SaveNotice::Silent => 0,
            save::SaveNotice::Quick => 1,
            save::SaveNotice::Regular => 2,
        },
    }
}

/// The accepted file number, or UINT32_MAX before any filename lookup.
#[no_mangle]
pub extern "C" fn ja2_save_load_slot(id: i32, occupied: u8) -> u32 {
    save::load_slot(id, occupied != 0).map_or(u32::MAX, u32::from)
}

#[no_mangle]
pub extern "C" fn ja2_save_slot(start: u16, relative: i32) -> u32 {
    save::slot(start, relative).map_or(u32::MAX, u32::from)
}

#[no_mangle]
pub extern "C" fn ja2_save_filename(slot: u8, last: u32, quick: u32) -> Ja2SaveName {
    let (kind, number) = match save::filename(slot, last, quick) {
        FileName::Quick => (0, 0),
        FileName::QuickNumber(number) => (1, number),
        FileName::Timed(number) => (2, number),
        FileName::EndTurn(number) => (3, number),
        FileName::Regular(number) => (4, number),
    };
    Ja2SaveName { kind, number }
}

#[no_mangle]
pub extern "C" fn ja2_save_header(description: Ja2SaveDescription, version: Ja2SaveVersion) -> u32 {
    u32::from(save::header(&description.wide, &version.bytes))
}

#[no_mangle]
pub extern "C" fn ja2_save_version(
    saved: u32,
    current: u32,
    actual: Ja2SaveVersion,
    expected: Ja2SaveVersion,
) -> u32 {
    save::version(saved, current, &actual.bytes, &expected.bytes)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::mem::{align_of, offset_of, size_of};

    #[test]
    fn abi_layouts() {
        assert_eq!(
            (size_of::<Ja2SaveName>(), align_of::<Ja2SaveName>()),
            (8, 4)
        );
        assert_eq!(offset_of!(Ja2SaveName, kind), 0);
        assert_eq!(offset_of!(Ja2SaveName, number), 4);
        assert_eq!(
            (size_of::<Ja2SaveVersion>(), align_of::<Ja2SaveVersion>()),
            (16, 1)
        );
        assert_eq!(offset_of!(Ja2SaveVersion, bytes), 0);
        assert_eq!(
            (
                size_of::<Ja2SaveDescription>(),
                align_of::<Ja2SaveDescription>()
            ),
            (512, 4)
        );
        assert_eq!(offset_of!(Ja2SaveDescription, wide), 0);
    }

    #[test]
    fn abi_slot_layout() {
        assert_eq!(size_of::<Ja2SaveLayout>(), 6);
        assert_eq!(align_of::<Ja2SaveLayout>(), 1);
        let fields = |option| {
            let t = ja2_save_layout(option);
            [t.rows, t.height, t.step, t.text_y, t.selected, t.normal]
        };
        assert_eq!(fields(0), [11, 30, 35, 11, 3, 2]);
        assert_eq!(fields(1), [19, 15, 20, 5, 1, 0]);
        assert_eq!(fields(2), fields(0));
        assert_eq!(fields(255), fields(0));
    }

    #[test]
    fn abi_selection_flags() {
        assert_eq!(ja2_save_select(-1, 0, 0, 0), 0);
        assert_eq!(ja2_save_select(-1, 0, 0, 255), 1);
        assert_eq!(ja2_save_select(7, 7, 2, 0), 1);
        assert_eq!(ja2_save_select(-1, 0, 255, 0), 2);
        assert_eq!(ja2_save_select(256, 0, 1, 1), 2);
    }

    #[test]
    fn abi_page_turn() {
        assert_eq!(
            (size_of::<Ja2SaveTurn>(), align_of::<Ja2SaveTurn>()),
            (8, 2)
        );
        assert_eq!(offset_of!(Ja2SaveTurn, page), 0);
        assert_eq!(offset_of!(Ja2SaveTurn, start), 2);
        assert_eq!(offset_of!(Ja2SaveTurn, previous), 4);
        assert_eq!(offset_of!(Ja2SaveTurn, next), 6);
        let fields = |page, forward| {
            let t = ja2_save_turn(page, forward);
            (t.page, t.start, t.previous, t.next)
        };
        assert_eq!(fields(0, 0), (u16::MAX, 0, 0, 0));
        assert_eq!(fields(11, 255), (12, 228, 1, 2));
        assert_eq!(fields(1, 0), (0, 0, 2, 1));
        assert_eq!(fields(3, 0), (2, 38, 0, 1));
        assert_eq!(fields(12, 1), (u16::MAX, 0, 0, 0));
    }

    #[test]
    fn abi_slot_shortcuts() {
        assert_eq!(ja2_save_shortcut(49), 0);
        assert_eq!(ja2_save_shortcut(48), 9);
        assert_eq!(ja2_save_shortcut(33), 10);
        assert_eq!(ja2_save_shortcut(40), 18);
        assert_eq!(ja2_save_shortcut(41), u32::MAX);
        assert_eq!(ja2_save_shortcut(0x10028), u32::MAX);
    }

    #[test]
    fn abi_arrow_targets() {
        assert_eq!(ja2_save_navigate(0, 19, -1, 255, 0, 0), 1);
        assert_eq!(ja2_save_navigate(0, 19, -1, 0, 0, 0), 0);
        assert_eq!(ja2_save_navigate(1, 19, 18, 0, 2, 1 << 14), 14);
        assert_eq!(ja2_save_navigate(1, 19, 0, 0, 0, 1 << 18), 18);
        assert_eq!(ja2_save_navigate(1, 11, 0, 0, 0, 1 << 11), u32::MAX);
    }

    #[test]
    fn abi_slot_hint() {
        assert_eq!(
            (size_of::<Ja2SaveHint>(), align_of::<Ja2SaveHint>()),
            (16, 4)
        );
        assert_eq!(offset_of!(Ja2SaveHint, kind), 0);
        assert_eq!(offset_of!(Ja2SaveHint, number), 4);
        assert_eq!(offset_of!(Ja2SaveHint, show_date), 8);
        assert_eq!(offset_of!(Ja2SaveHint, enabled), 12);
        for (saving, occupied, valid, date, enabled) in [
            (0, 0, 1, 0, 0),
            (0, 2, 0, 0, 1),
            (0, 255, 7, 1, 1),
            (2, 0, 255, 0, 1),
        ] {
            let hint = ja2_save_hint(1, 0, 3, saving, occupied, valid);
            assert_eq!((hint.kind, hint.number), (3, -4));
            assert_eq!((hint.show_date, hint.enabled), (date, enabled));
        }
    }

    #[test]
    fn delivery_step_codes_and_versions() {
        let choose: extern "C" fn(u8, u32, u32) -> u8 = ja2_save_delivery_action;
        for (version, header, expected) in [
            (0, 106, [0, 3, 0, 0, 6, 0, 8, 9]),
            (61, 105, [1, 3, 0, 0, 6, 0, 8, 0]),
            (73, u32::MAX, [1, 0, 4, 5, 6, 0, 8, 9]),
            (84, 106, [2, 0, 4, 5, 0, 0, 8, 9]),
            (u32::MAX, 0, [2, 0, 4, 5, 0, 7, 0, 0]),
        ] {
            for step in 0..=u8::MAX {
                let code = match step {
                    1..=8 => expected[usize::from(step - 1)],
                    _ => u8::MAX,
                };
                assert_eq!(choose(step, version, header), code);
            }
        }
    }

    #[test]
    fn campaign_block_codes_and_unknown_tags() {
        let choose: extern "C" fn(u8, u32) -> u8 = ja2_save_campaign_block;
        let confirm: extern "C" fn(u8, u32, u8) -> u8 = ja2_save_campaign_block_confirm;
        for (version, expected) in [
            (112, [0; 11]),
            (113, [1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0]),
            (129, [1, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0]),
            (150, [1, 1, 1, 0, 1, 1, 1, 1, 1, 1, 0]),
            (u32::MAX, [1, 0, 1, 0, 1, 1, 1, 1, 1, 1, 1]),
        ] {
            for block in 0..=u8::MAX {
                let code = match block {
                    1..=11 => expected[usize::from(block - 1)],
                    _ => u8::MAX,
                };
                assert_eq!(choose(block, version), code);
                for action in 0..=u8::MAX {
                    assert_eq!(
                        confirm(block, version, action),
                        u8::from(code <= 1 && action == code)
                    );
                }
            }
        }
    }

    #[test]
    fn final_load_codes_include_the_period_in_minutes() {
        let choose: extern "C" fn(u8, u32) -> u8 = ja2_save_final_action;
        let confirm: extern "C" fn(u8, u32, u8) -> u8 = ja2_save_final_action_confirm;
        for step in 0..=u8::MAX {
            for version in (0..=187).chain([u32::MAX]) {
                let expected = match step {
                    1 => u8::from(version >= 164),
                    2 if version >= 168 => 0,
                    2 => 90,
                    3 => u8::from(version >= 166),
                    _ => u8::MAX,
                };
                assert_eq!(choose(step, version), expected);
                for action in 0..=u8::MAX {
                    assert_eq!(
                        confirm(step, version, action),
                        u8::from(expected != u8::MAX && action == expected)
                    );
                }
            }
        }
    }

    #[test]
    fn merc_repair_abi_has_no_padding_or_ambiguous_index() {
        assert_eq!(std::mem::size_of::<Ja2MercOffers>(), 765);
        assert_eq!(ja2_save_merc_intro(1, 3, 0, 0), 1);
        assert_eq!(ja2_save_merc_intro(2, 3, 0, 0), 0);
        assert_eq!(ja2_save_merc_intro(1, 3, 2, 0), 0);
        assert_eq!(ja2_save_merc_intro(1, 3, 0, 2), 0);
        assert_eq!(ja2_save_cancel_orders(40), 1);
        assert_eq!(ja2_save_cancel_orders(41), 0);
        assert_eq!(ja2_save_tixa_map(121, 1, 2), 0);
        assert_eq!(ja2_save_tixa_map(121, 0, 2), 1);
        assert_eq!(ja2_save_merc_day(122, 6), 1);
        assert_eq!(ja2_save_merc_day(123, 6), 0);
        let offers = || Ja2MercOffers {
            rows: [[255, 0, 1]; 255],
        };
        assert_eq!(ja2_save_merc_index(29, offers()), 255);
        assert_eq!(ja2_save_merc_index(30, offers()), 254);
        assert_eq!(ja2_save_merc_intro_confirm(1, 3, 0, 0, 1), 1);
        assert_eq!(ja2_save_merc_intro_confirm(1, 3, 0, 0, 255), 0);
        assert_eq!(ja2_save_cancel_orders_confirm(40, 1), 1);
        assert_eq!(ja2_save_cancel_orders_confirm(40, 255), 0);
        assert_eq!(ja2_save_tixa_map_confirm(121, 0, 2, 1), 1);
        assert_eq!(ja2_save_tixa_map_confirm(121, 0, 2, 255), 0);
        assert_eq!(ja2_save_merc_day_confirm(122, 6, 1), 1);
        assert_eq!(ja2_save_merc_day_confirm(122, 6, 255), 0);
        assert_eq!(ja2_save_merc_index_confirm(30, offers(), 254), 1);
        assert_eq!(ja2_save_merc_index_confirm(30, offers(), 255), 0);
        assert_eq!(ja2_save_merc_index_confirm(29, offers(), 255), 1);
    }

    #[test]
    fn tactical_restore_uses_all_header_and_flag_bits() {
        assert_eq!(ja2_save_restore_sector(50, 0), 0);
        assert_eq!(ja2_save_restore_sector(50, 2), 1);
        assert_eq!(ja2_save_restore_sector(u32::MAX, 255), 1);
        assert_eq!(ja2_save_restore_light(-1), 0);
        assert_eq!(ja2_save_restore_light(0), 1);
        assert_eq!(ja2_save_end_load(0x8100_0050), 0x8000_0050);
        assert_eq!(ja2_save_restore_lock(1), 0);
        assert_eq!(ja2_save_restore_lock(2), 1);
        assert_eq!(ja2_save_restore_visibility(0x8100_0050), 0x8100_0000);
        assert_eq!(ja2_save_pending_teams(0x8004_0000), 1);
        assert_eq!(ja2_save_pending_teams(0x8000_0000), 0);
        assert_eq!(ja2_save_restore_sector_confirm(50, 255, 1), 1);
        assert_eq!(ja2_save_restore_sector_confirm(50, 255, 255), 0);
        assert_eq!(ja2_save_restore_light_confirm(-128, 0), 1);
        assert_eq!(ja2_save_restore_light_confirm(-128, 1), 0);
        assert_eq!(ja2_save_end_load_confirm(0x8100_0050, 0x8000_0050), 1);
        assert_eq!(ja2_save_end_load_confirm(0x8100_0050, 0x50), 0);
        assert_eq!(ja2_save_restore_lock_confirm(2, 1), 1);
        assert_eq!(ja2_save_restore_lock_confirm(2, 2), 0);
        assert_eq!(
            ja2_save_restore_visibility_confirm(0x8100_0050, 0x8100_0000),
            1
        );
        assert_eq!(
            ja2_save_restore_visibility_confirm(0x8100_0050, 0x0100_0000),
            0
        );
        assert_eq!(ja2_save_pending_teams_confirm(0x8004_0000, 1), 1);
        assert_eq!(ja2_save_pending_teams_confirm(0x8004_0000, 255), 0);
    }

    #[test]
    fn pilot_and_legacy_repairs_have_stable_codes() {
        assert_eq!(ja2_save_relocate_pilot(61, 0), 1);
        assert_eq!(ja2_save_relocate_pilot(65, 2), 0);
        assert_eq!(ja2_save_pilot_location(0), 0x020f);
        assert_eq!(ja2_save_pilot_location(3), 0x0310);
        assert_eq!(ja2_save_pilot_location(4), 0);
        assert_eq!(ja2_save_pilot_location(0x1_0000), 0);
        assert_eq!(ja2_save_relocate_pilot(0x1_003d, 0), 0);
        assert_eq!(ja2_save_legacy_mercs(67, 255), 7);
        assert_eq!(ja2_save_legacy_mercs(67, 0), 5);
        assert_eq!(ja2_save_legacy_mercs(68, 1), 6);
        assert_eq!(ja2_save_legacy_mercs(73, 1), 4);
        assert_eq!(ja2_save_legacy_mercs(77, 1), 0);
        assert_eq!(ja2_save_refuel_sites(90), 0);
        assert_eq!(ja2_save_speck_payments(90), 1);
        assert_eq!(ja2_save_raid_start(177), 420);
        assert_eq!(ja2_save_raid_start(178), u16::MAX);
        assert_eq!(ja2_save_relocate_pilot_confirm(65, 255, 0), 1);
        assert_eq!(ja2_save_relocate_pilot_confirm(65, 255, 2), 0);
        assert_eq!(ja2_save_pilot_location_confirm(3, 784), 1);
        assert_eq!(ja2_save_pilot_location_confirm(3, 16), 0);
        assert_eq!(ja2_save_legacy_mercs_confirm(67, 2, 7), 1);
        assert_eq!(ja2_save_legacy_mercs_confirm(67, 2, 3), 0);
        assert_eq!(ja2_save_refuel_sites_confirm(89, 1), 1);
        assert_eq!(ja2_save_refuel_sites_confirm(89, 255), 0);
        assert_eq!(ja2_save_speck_payments_confirm(91, 0), 1);
        assert_eq!(ja2_save_speck_payments_confirm(91, 1), 0);
        assert_eq!(ja2_save_raid_start_confirm(178, u16::MAX), 1);
        assert_eq!(ja2_save_raid_start_confirm(178, 420), 0);
    }

    #[test]
    fn resume_plan_packs_first_action_in_low_byte() {
        let plan: extern "C" fn(u8, u32) -> u64 = ja2_save_resume_plan;
        assert_eq!(plan(1, 0), 0x03_02_01);
        assert_eq!(plan(2, 5), 0x07_06_05_04);
        assert_eq!(plan(2, 261), 0x07_06);
        assert_eq!(plan(3, 0), 9);
        assert_eq!(plan(3, 255), 8);
        assert_eq!(plan(4, 0x40000), 0x0e_0d_0c_0b);
        assert_eq!(plan(4, !0x40000), 0x0e_0d_0c_0b_0a);
        for phase in [0, 5, 255] {
            assert_eq!(plan(phase, 5), 0);
            assert_eq!(ja2_save_resume_plan_confirm(phase, 5, 0), 0);
        }
    }

    #[test]
    fn resume_confirmation_checks_all_bytes() {
        let confirm: extern "C" fn(u8, u32, u64) -> u8 = ja2_save_resume_plan_confirm;
        for (phase, value) in [(1, 0), (2, 5), (2, 261), (3, 0), (3, 255), (4, 0), (4, !0)] {
            let plan = ja2_save_resume_plan(phase, value);
            assert_eq!(confirm(phase, value, plan), 1);
            assert_eq!(confirm(phase, value, 0), 0);
            assert_eq!(confirm(phase + 1, value, plan), 0);
            for bit in 0..64 {
                assert_eq!(confirm(phase, value, plan ^ (1 << bit)), 0);
            }
        }
        assert_eq!(confirm(2, 261, 0x07060504), 0);
        assert_eq!(confirm(3, 0, 8), 0);
        assert_eq!(confirm(4, 0x40000, 0x0e0d0c0b0a), 0);
    }

    #[test]
    fn late_pool_and_team_confirmations_check_full_words() {
        let word = ja2_save_inventory_load(255, 1, 2);
        assert_eq!(ja2_save_inventory_load_confirm(255, 1, 2, word), 1);
        assert_eq!(
            ja2_save_inventory_load_confirm(255, 1, 2, word ^ (1 << (u8::BITS - 1))),
            0
        );
        let word = ja2_save_reinforcement_bound(256, 65535);
        assert_eq!(ja2_save_reinforcement_bound_confirm(256, 65535, word), 1);
        assert_eq!(
            ja2_save_reinforcement_bound_confirm(256, 65535, word ^ (1 << (u32::BITS - 1))),
            0
        );
        let word = ja2_save_reinforcement_turn(u32::MAX, 3, 0);
        assert_eq!(ja2_save_reinforcement_turn_confirm(u32::MAX, 3, 0, word), 1);
        assert_eq!(
            ja2_save_reinforcement_turn_confirm(u32::MAX, 3, 0, word ^ (1 << (u32::BITS - 1))),
            0
        );
        let word = ja2_save_player_control(0, 32);
        assert_eq!(ja2_save_player_control_confirm(0, 32, word), 1);
        assert_eq!(
            ja2_save_player_control_confirm(0, 32, word ^ (1 << (u64::BITS - 1))),
            0
        );
        let word = ja2_save_drop_disguise(4096, 8, 255);
        assert_eq!(ja2_save_drop_disguise_confirm(4096, 8, 255, word), 1);
        assert_eq!(
            ja2_save_drop_disguise_confirm(4096, 8, 255, word ^ (1 << (u8::BITS - 1))),
            0
        );
    }

    #[test]
    fn late_pool_and_team_codes_preserve_input_widths() {
        assert_eq!(ja2_save_inventory_load(0, 0, 0), 0);
        assert_eq!(ja2_save_inventory_load(2, 0, 0), 1);
        assert_eq!(ja2_save_inventory_load(2, 1, 0), 2);
        assert_eq!(ja2_save_inventory_load(2, 1, 255), 0);
        assert_eq!(ja2_save_reinforcement_bound(256, 65535), 65536);
        assert_eq!(ja2_save_reinforcement_turn(u32::MAX, 3, 0), 0);
        assert_eq!(ja2_save_player_control(-1, u32::MAX), 0);
        assert_eq!(ja2_save_player_control(0, 32), 1u64 << 32);
        assert_eq!(ja2_save_drop_disguise(0, 8, 255), 0);
        assert_eq!(ja2_save_drop_disguise(0x1000, 8, 255), 1);
    }

    #[test]
    fn section_codes_are_stable() {
        let choose: extern "C" fn(u8, u32) -> u8 = ja2_save_section_action;
        for id in 0..=u8::MAX {
            let new = match id {
                2..=5 | 8 | 11 | 12 | 14 => 2,
                1..=17 => 1,
                18 => 4,
                _ => 255,
            };
            let old = match id {
                3 => 2,
                17 => 3,
                1..=18 => 0,
                _ => 255,
            };
            assert_eq!(choose(id, 0), old);
            assert_eq!(choose(id, 187), new);
        }
        assert_eq!(choose(17, 57), 3);
        assert_eq!(choose(17, 58), 1);
        let confirm: extern "C" fn(u8, u32, u8) -> u8 = ja2_save_section_action_confirm;
        for id in 0..=u8::MAX {
            for version in [0, 30, 31, 57, 58, 59, u32::MAX] {
                for tag in 0..=u8::MAX {
                    let valid = (1..=18).contains(&id) && tag == choose(id, version);
                    assert_eq!(confirm(id, version, tag), u8::from(valid));
                }
            }
        }
    }

    #[test]
    fn mine_tables_abi() {
        let records: extern "C" fn(u16, i32) -> Ja2SaveMineRecords = ja2_save_mine_records;
        let confirm: extern "C" fn(u16, i32, u32, u16, u16) -> u8 = ja2_save_mine_records_confirm;
        assert_eq!(std::mem::size_of::<Ja2SaveMineRecords>(), 8);
        for (table, size, next) in [
            (0, 0, 0),
            (1, 52, 2),
            (2, 4, 3),
            (3, 8, 0),
            (4, 0, 0),
            (65535, 0, 0),
        ] {
            for n in [i32::MIN, -3, 0, 1, 9, 300, i32::MAX] {
                let plan = records(table, n);
                assert_eq!((plan.bytes_per_record, plan.next_table), (size, next));
                assert_eq!(plan.count, if size == 0 || n < 0 { 0 } else { n as u32 });
                assert_eq!(
                    confirm(table, n, plan.count, size, next),
                    u8::from(size != 0)
                );
                assert_eq!(confirm(table, n, plan.count ^ 1, size, next), 0);
                assert_eq!(confirm(table, n, plan.count, size ^ 1, next), 0);
                assert_eq!(confirm(table, n, plan.count, size, next ^ 1), 0);
            }
        }
    }

    #[test]
    fn general_block_abi() {
        let layout: extern "C" fn(u32) -> Ja2SaveGeneralLayout = ja2_save_general_layout;
        let restore: extern "C" fn(u32, u32, u16, u32) -> Ja2SaveGeneralRestore =
            ja2_save_general_restore;
        assert_eq!(std::mem::size_of::<Ja2SaveGeneralLayout>(), 3);
        assert_eq!(std::mem::size_of::<Ja2SaveGeneralRestore>(), 8);
        assert_eq!(std::mem::align_of::<Ja2SaveGeneralLayout>(), 1);
        assert_eq!(std::mem::align_of::<Ja2SaveGeneralRestore>(), 4);
        for (v, e, n, gap) in [
            (115, 0, 2, 28),
            (116, 1, 2, 28),
            (154, 1, 2, 28),
            (155, 1, 30, 0),
        ] {
            let p = layout(v);
            assert_eq!((p.extended, p.refuel_sites, p.logical_gap), (e, n, gap));
            let confirm = |candidate| ja2_save_general_layout_confirm(v, candidate);
            assert_eq!(confirm(p), 1);
            assert_eq!(confirm(Ja2SaveGeneralLayout { extended: 2, ..p }), 0);
            assert_eq!(
                confirm(Ja2SaveGeneralLayout {
                    refuel_sites: 0,
                    ..p
                }),
                0
            );
            assert_eq!(
                confirm(Ja2SaveGeneralLayout {
                    logical_gap: 1,
                    ..p
                }),
                0
            );
        }
        for (v, id, target, bits) in [
            (70, 10, 10, 0xdead),
            (71, 5, 5, 0xaabbccdd),
            (u32::MAX, 0x10005, 9, 0xaabbccdd),
        ] {
            let p = restore(v, id, 0xdead, 0xaabbccdd);
            assert_eq!((p.screen, p.meanwhile_flags), (target, bits));
            let confirm =
                |candidate| ja2_save_general_restore_confirm(v, id, 0xdead, 0xaabbccdd, candidate);
            assert_eq!(confirm(p), 1);
            assert_eq!(confirm(Ja2SaveGeneralRestore { screen: 0, ..p }), 0);
            assert_eq!(
                confirm(Ja2SaveGeneralRestore {
                    meanwhile_flags: 0,
                    ..p
                }),
                0
            );
        }
    }

    #[test]
    fn dealer_status_abi() {
        let count: extern "C" fn(u32) -> u8 = ja2_save_dealer_status_count;
        for (v, n) in [
            (0, 17),
            (53, 17),
            (54, 18),
            (55, 19),
            (101, 19),
            (102, 40),
            (166, 40),
            (167, 80),
            (u32::MAX, 80),
        ] {
            assert_eq!(count(v), n);
            for candidate in 0..=u8::MAX {
                assert_eq!(
                    ja2_save_dealer_status_count_confirm(v, candidate),
                    u8::from(candidate == n)
                );
            }
        }
    }

    #[test]
    fn saved_table_layout_abi() {
        let plan: extern "C" fn(u32, u8) -> Ja2SaveTableLayout = ja2_save_table_layout;
        let confirm: extern "C" fn(u32, u8, Ja2SaveTableLayout) -> u8 =
            ja2_save_table_layout_confirm;
        assert_eq!(std::mem::size_of::<Ja2SaveTableLayout>(), 4);
        for (v, kind, expected) in [
            (152, 0, (64, 64)),
            (153, 0, (255, 255)),
            (0, 1, (25, 1)),
            (36, 1, (25, 1)),
            (37, 1, (25, 0)),
            (74, 1, (25, 0)),
            (75, 1, (0, 0)),
            (0, 2, (500, 0)),
            (75, 2, (500, 0)),
            (76, 2, (0, 0)),
            (0, 3, (0, 0)),
            (0, 255, (0, 0)),
            (u32::MAX, 0, (255, 255)),
        ] {
            let p = plan(v, kind);
            assert_eq!((p.limit, p.fixed), expected);
            assert_eq!(confirm(v, kind, p), u8::from(kind <= 2));
            let mut changed = p;
            changed.limit ^= 1;
            assert_eq!(confirm(v, kind, changed), 0);
            changed = p;
            changed.fixed ^= 1;
            assert_eq!(confirm(v, kind, changed), 0);
        }
    }

    #[test]
    fn expand_npc_script_abi() {
        let expand: extern "C" fn(Ja2LegacyNpcScript) -> Ja2NpcScript = ja2_save_expand_npc_script;
        assert_eq!(std::mem::size_of::<Ja2LegacyNpcScript>(), 28);
        assert_eq!(std::mem::size_of::<Ja2NpcScript>(), 40);
        let mut bytes = std::array::from_fn(|i| (i + 1) as u8);
        bytes[3] = 0xff;
        let out = expand(Ja2LegacyNpcScript { bytes });
        assert_eq!(
            out.bytes,
            [
                1, 2, 0, 0, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 0, 21, 22, 23,
                24, 0, 0, 27, 28, 253, 0, 0, 0, 25, 26, 0, 0, 0, 0, 0, 0,
            ]
        );
    }

    #[test]
    fn npc_confirmations() {
        let plan: extern "C" fn(u32, u8, Ja2SaveNpcQuotes) -> u8 = ja2_save_npc_quotes_confirm;
        let action: extern "C" fn(u32, u8, u32, u32, u8) -> u8 = ja2_save_npc_replacement_confirm;
        for v in 43..=150 {
            for b in [0, 1, 255] {
                let p = ja2_save_npc_quotes(v, b);
                assert_eq!(plan(v, b, p), 1);
                let mut changed = p;
                changed.profiles ^= 1;
                assert_eq!(plan(v, b, changed), 0);
                changed = p;
                changed.sectors ^= 1;
                assert_eq!(plan(v, b, changed), 0);
                changed = p;
                changed.first_refresh ^= 1;
                assert_eq!(plan(v, b, changed), 0);
                let (n, s) = (u32::from(p.profiles), u32::from(p.sectors));
                for (n, s) in [(n, s), (n - 1, s), (n, s ^ 1), (255, 0)] {
                    let expected = ja2_save_npc_replacement(v, b, n, s);
                    for candidate in 0..=255 {
                        assert_eq!(
                            action(v, b, n, s, candidate),
                            u8::from(candidate == expected)
                        );
                    }
                }
            }
        }
    }

    #[test]
    fn npc_replacement_abi() {
        let replace: extern "C" fn(u32, u8, u32, u32) -> u8 = ja2_save_npc_replacement;
        assert_eq!(replace(43, 0, 1284, 0), 0);
        assert_eq!(replace(55, 0, 170, 0), 1);
        assert_eq!(replace(56, 0, 170, 20), 2);
        assert_eq!(replace(111, 255, 255, 0), 3);
        assert_eq!(replace(187, 0, 255, 19), 0);
    }

    #[test]
    fn npc_quote_abi() {
        let plan: extern "C" fn(u32, u8) -> Ja2SaveNpcQuotes = ja2_save_npc_quotes;
        assert_eq!(std::mem::size_of::<Ja2SaveNpcQuotes>(), 4);
        for (v, second, want) in [
            (43, 0, (1284, 0, 0)),
            (43, 255, (170, 0, 11)),
            (97, 0, (170, 20, 9)),
            (111, 1, (255, 0, 11)),
            (u32::MAX, 0, (255, 20, 11)),
        ] {
            let p = plan(v, second);
            assert_eq!((p.profiles, p.sectors, p.first_refresh), want);
        }
    }

    #[test]
    fn knowledge_field_ids() {
        let bytes: extern "C" fn(u8, u32) -> u32 = ja2_save_knowledge_bytes;
        let confirm: extern "C" fn(u8, u32, u32) -> u8 = ja2_save_knowledge_bytes_confirm;
        let widths = [
            255, 500, 4000, 14124, 1648656, 1648656, 1648656, 14124, 14124, 11, 11,
        ];
        for id in 0..=u8::MAX {
            let expected = widths.get(usize::from(id)).copied().unwrap_or(u32::MAX);
            assert_eq!(bytes(id, u32::MAX), expected);
            for version in [124, 125, 170, 171, u32::MAX] {
                let width = match id {
                    0 if version < 125 => 30,
                    2 if version < 171 => 0,
                    _ => expected,
                };
                assert_eq!(bytes(id, version), width);
                assert_eq!(confirm(id, version, width), u8::from(id < 11));
                assert_eq!(confirm(id, version, width ^ 1), 0);
                assert_eq!(confirm(id, version, u32::MAX), 0);
            }
        }
        assert_eq!(bytes(0, 124), 30);
        assert_eq!(bytes(2, 170), 0);
    }

    #[test]
    fn abi_embedded_transfer_boundaries() {
        let next: extern "C" fn(u8, u8, u8) -> u8 = ja2_save_file_next;
        let confirm: extern "C" fn(u8, u8, u8, u8) -> u8 = ja2_save_file_next_confirm;
        for id in 0..=u8::MAX {
            let expected = [0, 2, 3, 6, 6, 6].get(id as usize).copied().unwrap_or(0);
            for value in [1, 2, 255] {
                assert_eq!(next(id, value, 0), expected);
                assert_eq!(next(id, 0, 0), 0);
                assert_eq!(next(id, value, value), 0);
                assert_eq!(next(id, 0, value), 0);
                for candidate in 0..=u8::MAX {
                    let valid = (1..=5).contains(&id);
                    let abort = u8::from(valid && candidate == 0);
                    assert_eq!(
                        confirm(id, value, 0, candidate),
                        u8::from(valid && candidate == expected)
                    );
                    assert_eq!(confirm(id, 0, 0, candidate), abort);
                    assert_eq!(confirm(id, value, value, candidate), abort);
                    assert_eq!(confirm(id, 0, value, candidate), abort);
                }
            }
        }
    }

    #[test]
    fn abi_embedded_checked() {
        let step: extern "C" fn(u8, u32, u32) -> Ja2SaveEmbeddedDecision =
            ja2_save_embedded_step_checked;
        let next: extern "C" fn(u8, u32, u8) -> Ja2SaveEmbeddedDecision =
            ja2_save_restore_next_checked;
        let check = |reply: Ja2SaveEmbeddedDecision, value| {
            assert_eq!(
                (reply.value, !reply.complement, reply.copy),
                (value, value, value)
            );
        };
        for id in 0..=u8::MAX {
            for size in [0u32, 1, 3, 4, 5, 255, 256, 65536, 1 << 31, u32::MAX] {
                for n in [0, 3, 4, 5, size, size.wrapping_sub(1), size.wrapping_add(1)] {
                    check(step(id, size, n), ja2_save_embedded_step(id, size, n));
                }
                for ok in [0, 1, 2, 255] {
                    check(
                        next(id, size, ok),
                        ja2_save_restore_next(id, size, ok).into(),
                    );
                }
            }
        }
    }

    #[test]
    fn abi_embedded_restore() {
        let next: extern "C" fn(u8, u32, u8) -> u8 = ja2_save_restore_next;
        for phase in 0..=u8::MAX {
            for (size, actions) in [
                (0, [3, 0, 0, 4]),
                (1, [1, 2, 3, 4]),
                (u32::MAX, [1, 2, 3, 4]),
            ] {
                assert_eq!(next(phase, size, 0), 0);
                for ok in [1, 2, 255] {
                    assert_eq!(
                        next(phase, size, ok),
                        actions.get(phase as usize).copied().unwrap_or(0)
                    );
                }
            }
        }
    }

    #[test]
    fn abi_embedded_steps() {
        let step: extern "C" fn(u8, u32, u32) -> u32 = ja2_save_embedded_step;
        for event in 5..=255 {
            assert_eq!(step(event, 4, 4), 0);
        }
        for size in [0, 1, 4, 65536, 1 << 31, u32::MAX] {
            assert_eq!(step(0, size, 0), u32::from(size != 0));
            assert_eq!(step(1, size, 4), if size == 0 { 4 } else { 2 });
            assert_eq!(step(1, size, 260), 0);
            assert_eq!(step(2, size, 0), step(1, size, 4));
            assert_eq!(step(3, size, size), 3);
            assert_eq!(step(4, size, size), 4);
            for event in [3, 4] {
                assert_eq!(step(event, size, size ^ (1 << 31)), 0);
            }
        }
    }

    #[test]
    fn abi_soldier_path_has_no_native_links() {
        let count: extern "C" fn(Ja2SavePathCount) -> u32 = ja2_save_soldier_path_count;
        let node: extern "C" fn(Ja2SaveWaypointBytes) -> Ja2SaveWaypoint =
            ja2_save_soldier_waypoint;
        assert_eq!(std::mem::size_of::<Ja2SavePathCount>(), 4);
        assert_eq!(std::mem::size_of::<Ja2SaveWaypointBytes>(), 9);
        for n in [0, 1, 257, 65_537, 1 << 31, u32::MAX] {
            let bytes = n.to_le_bytes();
            assert_eq!(count(Ja2SavePathCount { bytes }), n);
            let mut wire = Ja2SaveWaypointBytes { bytes: [255; 9] };
            wire.bytes[..4].copy_from_slice(&bytes);
            wire.bytes[4..8].copy_from_slice(&(!n).to_le_bytes());
            let decoded = node(wire);
            assert_eq!((decoded.sector, decoded.eta, decoded.speed), (n, !n, 255));
        }
    }

    #[test]
    fn abi_soldier_flags_use_the_whole_byte() {
        let slot: extern "C" fn(u32, u8) -> u32 = ja2_save_soldier_slot;
        let keys: extern "C" fn(u32, u8) -> u32 = ja2_save_soldier_keys;
        type Checked = extern "C" fn(u32, u8) -> Ja2SaveSoldierDecision;
        let checked_slot: Checked = ja2_save_soldier_slot_checked;
        let checked_keys: Checked = ja2_save_soldier_keys_checked;
        assert_eq!(std::mem::size_of::<Ja2SaveSoldierDecision>(), 12);
        for version in (0..=255).chain([256, 65536, u32::MAX]) {
            let plan = match version {
                0..=82 => 15,
                83..=93 => 13,
                94..=98 => 9,
                _ => 1,
            };
            let count = if version < 153 { 64 } else { 255 };
            for flag in 0..=u8::MAX {
                for (legacy, checked, expected) in
                    [(slot, checked_slot, plan), (keys, checked_keys, count)]
                {
                    let value = if flag == 0 { 0 } else { expected };
                    assert_eq!(legacy(version, flag), value);
                    let answer = checked(version, flag);
                    assert_eq!(
                        (answer.value, !answer.complement, answer.copy),
                        (value, value, value)
                    );
                }
            }
        }
    }

    #[test]
    fn abi_opinion_rows_preserve_full_words_and_version() {
        let width: extern "C" fn(u32) -> u8 = ja2_save_opinion_columns;
        let expand: extern "C" fn(u8, Ja2SaveLegacyOpinion) -> Ja2SaveOpinion =
            ja2_save_expand_opinion;
        assert_eq!(std::mem::size_of::<Ja2SaveLegacyOpinion>(), 20);
        assert_eq!(std::mem::size_of::<Ja2SaveOpinion>(), 24);
        for version in (0..256).chain([0x1009c, u32::MAX]) {
            let n = width(version);
            let row = Ja2SaveLegacyOpinion {
                words: [1, 0x80000000, u32::MAX, 0x12345678, 65536],
            };
            let want = if version < 156 {
                0
            } else if version == 156 {
                3
            } else if version < 163 {
                5
            } else {
                6
            };
            assert_eq!(n, want);
            let out = expand(n, row);
            for i in 0..6 {
                assert_eq!(
                    out.words[i],
                    if (n == 3 || n == 5) && i < n as usize {
                        row.words[i]
                    } else {
                        0
                    }
                );
            }
        }
    }

    #[test]
    fn profile_offsets_and_spans_cross_the_abi() {
        let prefix: extern "C" fn(u32) -> usize = ja2_save_profile_prefix;
        let span: extern "C" fn(u32, usize, i32) -> usize = ja2_save_profile_span;
        use std::mem::{align_of, offset_of, size_of};
        assert_eq!(size_of::<Ja2SaveProfileExtent>(), 3 * size_of::<usize>());
        assert_eq!(align_of::<Ja2SaveProfileExtent>(), align_of::<usize>());
        assert_eq!(offset_of!(Ja2SaveProfileExtent, value), 0);
        assert_eq!(
            offset_of!(Ja2SaveProfileExtent, complement),
            size_of::<usize>()
        );
        assert_eq!(
            offset_of!(Ja2SaveProfileExtent, copy),
            2 * size_of::<usize>()
        );
        let checked: extern "C" fn(u32) -> Ja2SaveProfileExtent = ja2_save_profile_prefix_checked;
        let extent: extern "C" fn(u32, usize, i32) -> Ja2SaveProfileExtent =
            ja2_save_profile_span_checked;
        for v in (0..=188).chain([u32::MAX]) {
            let answer = checked(v);
            let expected = prefix(v);
            assert_eq!(
                (answer.value, answer.complement, answer.copy),
                (expected, !expected, expected)
            );
            for count in [i32::MIN, -1, 0, 1, 55, i32::MAX] {
                let full = span(v, usize::MAX, count);
                for available in [0, full.saturating_sub(1), full, usize::MAX] {
                    let expected = span(v, available, count);
                    let answer = extent(v, available, count);
                    assert_eq!(
                        (answer.value, answer.complement, answer.copy),
                        (expected, !expected, expected)
                    );
                }
            }
        }
        assert_eq!(prefix(101), 716);
        assert_eq!(prefix(110), 724);
        assert_eq!(prefix(112), 713);
        assert_eq!(prefix(187), 924);
        assert_eq!(prefix(u32::MAX), 0);
        assert_eq!(span(101, 716, 0), 716);
        assert_eq!(span(102, 723, 0), 0);
        assert_eq!(span(111, 821, 0), 821);
        assert_eq!(span(187, 8088, 55), 0);
        assert_eq!(span(187, 8089, 55), 8089);
        assert_eq!(span(187, usize::MAX, -1), 0);
        assert_eq!(span(188, usize::MAX, 0), 0);
    }

    #[test]
    fn abi_profile_actions_preserve_signed_life_and_full_version() {
        let count: extern "C" fn(u32) -> u32 = ja2_save_profile_count;
        let action: extern "C" fn(u32, i8) -> u32 = ja2_save_profile_action;
        let checked_count: extern "C" fn(u32) -> Ja2SaveProfileDecision =
            ja2_save_profile_count_checked;
        let checked_action: extern "C" fn(u32, i8) -> Ja2SaveProfileDecision =
            ja2_save_profile_action_checked;
        let check = |answer: Ja2SaveProfileDecision, expected| {
            assert_eq!(answer.value, expected);
            assert_eq!(answer.complement, !expected);
            assert_eq!(answer.copy, expected);
        };
        for version in (0..=255).chain([256, 65536, u32::MAX]) {
            check(checked_count(version), count(version));
            assert_eq!(count(version), if version <= 110 { 170 } else { 255 });
            let extensions = match version {
                0..=172 => 6,
                173..=179 => 4,
                _ => 0,
            };
            for life in i8::MIN..=i8::MAX {
                check(checked_action(version, life), action(version, life));
                assert_eq!(action(version, life), extensions + u32::from(life < 1));
            }
        }
    }

    #[test]
    fn abi_header_route_keeps_unknown_replies_distinct_from_unknown_headers() {
        let choose: extern "C" fn(u8, u8, u8) -> u32 = ja2_save_header_route;
        for (tactical, fade) in [(0, 0), (1, 1), (255, 1)] {
            for value in 0..=u8::MAX {
                let expected = [fade, 2, 3, 4, 5].get(value as usize).copied().unwrap_or(4);
                assert_eq!(choose(0, value, tactical), expected);
                for warning in [1, 255] {
                    assert_eq!(
                        choose(warning, value, tactical),
                        if value == 2 { fade } else { 6 }
                    );
                }
            }
        }
    }

    #[test]
    fn abi_quick_load_uses_nonzero_flags() {
        let choose: extern "C" fn(u8, u8) -> u32 = ja2_save_quick_load;
        for flag in 1..=u8::MAX {
            assert_eq!(choose(0, flag), 0);
            assert_eq!(choose(flag, 0), 1);
            assert_eq!(choose(flag, flag), 2);
        }
        assert_eq!(choose(0, 0), 0);
    }

    #[test]
    fn abi_fade_pause_accepts_noncanonical_flags() {
        let choose: extern "C" fn(u8, u8) -> u32 = ja2_save_fade_pause;
        for flag in 1..=u8::MAX {
            assert_eq!(choose(flag, 0), 1);
            assert_eq!(choose(0, flag), 2);
            assert_eq!(choose(flag, flag), 0);
        }
        assert_eq!(choose(0, 0), 0);
    }

    #[test]
    fn abi_save_completion_has_a_signed_slot_and_explicit_message() {
        let choose: extern "C" fn(i32, u32) -> Ja2SaveCompletion = ja2_save_completion;
        assert_eq!(std::mem::size_of::<Ja2SaveCompletion>(), 8);
        for (id, last, expected) in [
            (0, 2, (0, 1)),
            (248, 0, (6, 0)),
            (248, 1, (7, 0)),
            (-1, 0, (-1, 2)),
        ] {
            let choice = choose(id, last);
            assert_eq!((choice.highlight, choice.message), expected);
        }
    }

    #[test]
    fn abi_load_slot_keeps_signed_input_and_nonzero_occupancy() {
        let load: extern "C" fn(i32, u8) -> u32 = ja2_save_load_slot;
        assert_eq!(load(-8, 1), u32::MAX);
        assert_eq!(load(0, 0), u32::MAX);
        assert_eq!(load(247, 255), 247);
        assert_eq!(load(248, 0), 248);
        assert_eq!(load(249, 1), u32::MAX);
    }

    #[test]
    fn abi_slots_and_names() {
        let slot: extern "C" fn(u16, i32) -> u32 = ja2_save_slot;
        assert_eq!(slot(0, 0), 0);
        assert_eq!(slot(200, 54), 254);
        assert_eq!(slot(200, 55), u32::MAX);
        assert_eq!(slot(u16::MAX, i32::MIN), u32::MAX);

        let filename: extern "C" fn(u8, u32, u32) -> Ja2SaveName = ja2_save_filename;
        for (slot, last, quick, expected) in [
            (0, 17, 0, (0, 0)),
            (0, 0, u32::MAX, (1, u32::MAX)),
            (5, 0, 0, (2, 5)),
            (6, 17, 0, (3, 0)),
            (248, u32::MAX, 0, (3, u32::MAX)),
            (255, 0, 0, (4, 248)),
        ] {
            let name = filename(slot, last, quick);
            assert_eq!((name.kind, name.number), expected);
        }
    }

    #[test]
    fn abi_header_and_version() {
        let header: extern "C" fn(Ja2SaveDescription, Ja2SaveVersion) -> u32 = ja2_save_header;
        let version: extern "C" fn(u32, u32, Ja2SaveVersion, Ja2SaveVersion) -> u32 =
            ja2_save_version;
        let mut description = Ja2SaveDescription { wide: [-1; 128] };
        let malformed = Ja2SaveVersion { bytes: [255; 16] };
        let mut actual = malformed;
        actual.bytes[15] = 0;

        assert_eq!(header(description, actual), 0);
        description.wide[127] = 0;
        assert_eq!(header(description, actual), 1);
        assert_eq!(header(description, malformed), 0);

        let mut expected = actual;
        expected.bytes[1] = 0;
        for (saved, other, flags) in [
            (0, actual, 0),
            (1, actual, 1),
            (0, expected, 2),
            (1, expected, 3),
            (1, malformed, 4),
        ] {
            assert_eq!(version(saved, 0, actual, other), flags);
        }

        let mut tail = expected;
        tail.bytes[2] = 7;
        assert_eq!(version(0, 0, expected, tail), 0);
    }
}
mod held_pool;
pub use held_pool::*;

mod late_pool;

mod pool_read;
pub use pool_read::*;

mod pool_write;
pub use pool_write::*;

mod object_write;
pub use object_write::*;

mod object_read;

pub use object_read::*;

mod object_prefix;
