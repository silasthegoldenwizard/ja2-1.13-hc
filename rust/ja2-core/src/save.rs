pub mod buffer;
pub mod campaign_span;
pub mod cursor_span;
pub mod delivery_span;
pub mod dialogue;
pub mod division_span;
pub mod dossier;
pub mod explosion_span;
pub mod file_mail;
pub mod finance;
pub mod general_span;
pub mod groups;
pub mod history_span;
pub mod inventory;
pub mod laptop_span;
pub mod ledger;
pub mod mail;
pub mod map_apply;
pub mod map_cache;
pub mod map_corpses;
pub mod map_doors;
pub mod map_items;
pub mod map_knowledge;
pub mod map_nested;
pub mod map_record;
pub mod map_replay;
pub mod map_revealed;
pub mod map_rewrite;
pub mod map_transfers;
pub mod messages;
pub mod militia_span;
pub mod movement;
mod object_span;
pub mod placement;
pub mod placement_links;
pub mod placement_order;
pub mod pool_access;
pub mod pool_capture;
pub mod pool_graphic;
pub mod pool_insert;
pub mod pool_locator;
pub mod pool_move;
pub mod pool_query;
pub mod pool_visibility;
pub mod read_header;
pub mod scan;
pub mod sector_flow;
pub use object_span::{
    dealer_condition, dealer_span_187, flight_span_187, physics_step, DealerItemId, PhysicsStep,
};
pub mod npc_temp;
pub mod pages;
pub mod patrol;
pub mod postal_span;
pub mod posting;
pub mod preflight;
pub mod preflight_chain;
pub mod preserved_count;
pub mod profile_span;
pub mod rebel_span;
pub mod roster;
pub mod schedule;
pub mod sector;
pub mod sector_transfer;
pub mod soldier_span;
pub mod squads;
pub mod strategic_ai_span;
pub mod strategic_span;
pub mod turn_span;
pub mod vehicle;
pub mod world_bombs;
pub mod world_item;
pub mod world_map;
pub mod world_map_load;
pub mod world_slots;
pub mod world_store;

/// Abbruch durch ungültige Eingaben oder einen Fehler des Hosts.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct IoAbort;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum FileName {
    Quick,
    QuickNumber(u32),
    Timed(u32),
    EndTurn(u32),
    Regular(u32),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum KnowledgeField {
    Quests,
    Facts,
    Lua,
    PublicList,
    Seen,
    Location,
    Level,
    PublicLocation,
    PublicLevel,
    Volume,
    NoiseGrid,
}

impl KnowledgeField {
    /// A zero Lua width means initialize instead of consuming a field.
    /// Opponent locations use a contiguous prefix, not four bytes per entry.
    pub fn wire_bytes(self, version: u32) -> u32 {
        const TEAMS: u32 = 11;
        const SOLDIERS: u32 = 1284;
        match self {
            Self::Quests if version < 125 => 30,
            Self::Quests => 255,
            Self::Facts => 500,
            Self::Lua if version < 171 => 0,
            Self::Lua => 4000,
            Self::PublicList | Self::PublicLocation | Self::PublicLevel => TEAMS * SOLDIERS,
            Self::Seen | Self::Location | Self::Level => SOLDIERS * SOLDIERS,
            Self::Volume | Self::NoiseGrid => TEAMS,
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum EmbeddedEvent {
    Source,
    PrefixWritten(u32),
    PrefixRead,
    SourceRead(u32),
    DataWritten(u32),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum EmbeddedStep {
    Fail,
    WriteSize,
    Allocate,
    WriteData,
    Done,
}

/// File transfers are interleaved with other readers. Only the laptop files
/// are adjacent; finishing the maps or quotes returns control to the caller.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum FileTransfer {
    Finances,
    History,
    Files,
    Maps,
    Quotes,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AfterTransfer {
    Abort,
    ReadHistory,
    ReadFiles,
    Done,
}

impl FileTransfer {
    /// A failed transfer need not set the buffer flag (e.g. short write).
    pub fn after(self, restored: bool, buffer_failed: bool) -> AfterTransfer {
        use AfterTransfer::*;
        if !restored || buffer_failed {
            return Abort;
        }
        match self {
            Self::Finances => ReadHistory,
            Self::History => ReadFiles,
            Self::Files | Self::Maps | Self::Quotes => Done,
        }
    }
}

/// Restore an opened destination. Counts are checked by `embedded_step`.
/// A completed write (or empty file) is still provisional until close.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RestorePhase {
    Prefix,
    Payload,
    Write,
    Close,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RestoreAction {
    Reject,
    ReadPayload,
    WritePayload,
    CloseTarget,
    Accept,
}

impl RestorePhase {
    pub fn after(self, size: u32, success: bool) -> RestoreAction {
        use RestoreAction::*;
        if !success {
            return Reject;
        }
        match self {
            Self::Prefix if size == 0 => CloseTarget,
            Self::Prefix => ReadPayload,
            Self::Payload | Self::Write if size == 0 => Reject,
            Self::Payload => WritePayload,
            Self::Write => CloseTarget,
            Self::Close => Accept,
        }
    }
}

/// An opened but empty source fails. A missing source skips straight to
/// writing a zero prefix. The original file API checks counts, not status.
pub fn embedded_step(event: EmbeddedEvent, size: u32) -> EmbeddedStep {
    use EmbeddedEvent::*;
    use EmbeddedStep::*;
    match event {
        Source if size != 0 => WriteSize,
        PrefixWritten(4) | PrefixRead if size == 0 => Done,
        PrefixWritten(4) | PrefixRead => Allocate,
        SourceRead(n) if n == size => WriteData,
        DataWritten(n) if n == size => Done,
        _ => Fail,
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct SoldierRepairs {
    pub recover_cost: bool,
    pub fix_german_neutral: bool,
    pub reset_attacker: bool,
}

/// An empty slot has no payload. Apply the version-specific repairs only
/// after the soldier, path and optional keys have all loaded successfully.
pub fn soldier_slot(version: u32, active: u8) -> Option<SoldierRepairs> {
    (active != 0).then_some(SoldierRepairs {
        recover_cost: version < 83,
        fix_german_neutral: version < 94,
        reset_attacker: version < 99,
    })
}

/// The save contains native list links after this prefix. Only the first
/// nine bytes describe a waypoint. Speed is a byte, not a Rust boolean.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct SoldierWaypoint {
    pub sector: u32,
    pub eta: u32,
    pub speed: u8,
}

/// The reader allocates one node at a time; even a very large count does
/// not by itself reject the path or preallocate a list.
pub fn soldier_path_count(bytes: [u8; 4]) -> u32 {
    u32::from_le_bytes(bytes)
}

pub fn soldier_waypoint([a, b, c, d, e, f, g, h, speed]: [u8; 9]) -> SoldierWaypoint {
    SoldierWaypoint {
        sector: u32::from_le_bytes([a, b, c, d]),
        eta: u32::from_le_bytes([e, f, g, h]),
        speed,
    }
}

pub fn soldier_keys(version: u32, present: u8) -> u16 {
    match (present, version) {
        (0, _) => 0,
        (_, 0..=152) => 64,
        _ => 255,
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SectionAction {
    Skip,
    Read,
    ReadChecked,
    CopyCurrentMeanwhile,
    ReplaceSchedules,
}

/// The order reader can change the active version before legacy orders
/// are considered. Only the shipment decision uses the saved header.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum DeliveryStep {
    VehicleMovement,
    PlayerKnowledge,
    Contracts,
    LeftItems,
    Fuel,
    Orders,
    LegacyOrders,
    Shipments,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum DeliveryAction {
    Skip,
    ReadOldGroups,
    ReadGroups,
    ResetKnowledge,
    ReadContracts,
    ReadLeftItems,
    AddFuel,
    ReadOrders,
    TransferOrders,
    ReadShipments,
}

impl DeliveryStep {
    pub fn action(self, version: u32, header: u32) -> DeliveryAction {
        use DeliveryAction::*;
        match self {
            Self::VehicleMovement if version >= 84 => ReadGroups,
            Self::VehicleMovement if version >= 61 => ReadOldGroups,
            Self::PlayerKnowledge if version < 62 => ResetKnowledge,
            Self::Contracts if version >= 67 => ReadContracts,
            Self::LeftItems if version >= 70 => ReadLeftItems,
            Self::Fuel if version <= 73 => AddFuel,
            Self::Orders if version >= 85 => ReadOrders,
            Self::LegacyOrders if version < 85 => TransferOrders,
            Self::Shipments if header >= 106 => ReadShipments,
            _ => Skip,
        }
    }
}

/// Select a block before its progress callback. The incident shares the
/// campaign statistics decision, even if the statistics reader changes version.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CampaignBlock {
    MercProfiles,
    LegacyProfileTypes,
    LuaGlobals,
    LegacyVehicles,
    SaveData,
    Email,
    HiddenTowns,
    Briefing,
    ItemVisibility,
    StatisticsAndIncident,
    Dialogue,
}

impl CampaignBlock {
    pub fn is_present(self, version: u32) -> bool {
        match self {
            Self::MercProfiles => version >= 113,
            Self::LegacyProfileTypes => (113..180).contains(&version),
            Self::LuaGlobals => version >= 114,
            Self::LegacyVehicles => (124..144).contains(&version),
            Self::SaveData => version >= 126,
            Self::Email => version >= 127,
            Self::HiddenTowns => version >= 128,
            Self::Briefing => version > 129,
            Self::ItemVisibility => version >= 148,
            Self::StatisticsAndIncident => version >= 150,
            Self::Dialogue => version >= 157,
        }
    }
}

/// The order here is significant. Installing the periodic update can change
/// the version seen by the militia loader; do not precompute all three actions.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum FinalLoadStep {
    SpecialDivision,
    DivisionUpdate,
    IndividualMilitia,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum FinalLoadAction {
    Initialize,
    Load,
    KeepUpdates,
    ReplaceUpdates { minutes: u8 },
}

impl FinalLoadStep {
    pub fn action(self, version: u32) -> FinalLoadAction {
        use FinalLoadAction::*;
        match self {
            Self::SpecialDivision if version < 164 => Initialize,
            Self::IndividualMilitia if version < 166 => Initialize,
            Self::SpecialDivision | Self::IndividualMilitia => Load,
            Self::DivisionUpdate if version < 168 => ReplaceUpdates { minutes: 90 },
            Self::DivisionUpdate => KeepUpdates,
        }
    }
}

/// Conditions for the M.E.R.C. introduction in the main campaign.
/// The save code compares availability with TRUE, not with nonzero.
pub fn send_merc_intro(all: u8, day: u32, bookmarked: bool, already_sent: bool) -> bool {
    all == 1 && day >= 3 && !bookmarked && !already_sent
}

pub fn cancel_legacy_orders(version: u32) -> bool {
    version <= 40
}

pub fn use_alternate_tixa_map(version: u32, sci_fi: bool, crepitus: bool) -> bool {
    version < 122 && !(sci_fi && crepitus)
}

/// Consult the clock only for affected saves. The version and index at
/// this decision still apply if the clock callback changes either one.
pub fn check_merc_day(version: u32, last_index: u8) -> bool {
    version < 123 && last_index <= 6
}

/// Rebuild the last index, not the number of offers. Duplicate profiles
/// occupy separate slots; a slot with both flags still counts only once.
pub fn repaired_merc_index(day: u32, offers: &[[u8; 3]; 255]) -> Option<u8> {
    if day < 30 {
        return None;
    }
    let count = offers
        .iter()
        .filter(|&&[id, new, initial]| id != 0 && (new == 1 || initial == 1))
        .count();
    Some((count as u8).saturating_sub(1))
}

pub fn entry_alternate(alternate: u8) -> bool {
    alternate != 0
}

pub fn entry_sector(x: i16, y: i16) -> bool {
    x != 0 && y != 0
}

pub fn entry_heli(coordinate: i16) -> bool {
    coordinate == -1
}

#[test]
fn world_entry() {
    assert!(entry_alternate(255));
    assert!(!entry_alternate(0));
    assert!(restore_sector(49, false));
    assert!(!restore_sector(50, false));
    assert!(entry_sector(i16::MIN, -1));
    assert!(!entry_sector(256, 0));
    for value in [i16::MIN, -257, -2, -1, 0, 255, i16::MAX] {
        assert_eq!(entry_heli(value), value == -1);
    }
}

/// Apply temporary sector files after the payload and post-load repairs.
/// Before version 50 the header flag does not affect this decision.
pub fn restore_sector(version: u32, world_loaded: bool) -> bool {
    world_loaded || version < 50
}

/// These decisions do not share a snapshot: progress and engine callbacks
/// can change the level, flags and attack count between them.
pub fn restore_ambient_light(level: i8) -> bool {
    level == 0
}

pub fn end_tactical_load(flags: u32) -> u32 {
    const LOADING_SAVED_GAME: u32 = 0x0100_0000;
    flags & !LOADING_SAVED_GAME
}

pub fn restore_ui_lock(attack_count: u8) -> bool {
    attack_count > 1
}

pub fn restore_visibility(flags: u32) -> u32 {
    const SHOW_ALL_ITEMS: u32 = 0x10;
    const SHOW_ALL_MERCS: u32 = 0x40;
    flags & !(SHOW_ALL_ITEMS | SHOW_ALL_MERCS)
}

/// Query combat after restoring visibility, including any intervening
/// callbacks in a beta build.
pub fn reset_pending_teams(flags: u32) -> bool {
    const IN_COMBAT: u32 = 0x0004_0000;
    flags & IN_COMBAT != 0
}

/// SkyRider was misplaced only in these saves. A nonzero setup flag
/// suppresses the entire repair, including the random draw.
pub fn relocate_pilot(version: u32, set_up: bool) -> bool {
    (61..=65).contains(&version) && !set_up
}

/// The engine supplies the draw after looking up and removing the pilot.
/// No default arm in the original switch: an out-of-range draw does nothing.
pub fn pilot_location(draw: u32) -> Option<(u8, u8)> {
    match draw {
        0 => Some((15, 2)),
        1 => Some((14, 5)),
        2 => Some((12, 4)),
        3 => Some((16, 3)),
        _ => None,
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct LegacyMercRepairs {
    pub clear_vehicle_repairs: bool,
    pub mark_first_visit: bool,
    pub transfer_contracts: bool,
}

/// These fields share a version: no callbacks run between their checks.
pub fn legacy_merc_repairs(version: u32, site_went_down: bool) -> LegacyMercRepairs {
    LegacyMercRepairs {
        clear_vehicle_repairs: version < 68,
        mark_first_visit: version < 73 && site_went_down,
        transfer_contracts: version < 77,
    }
}

pub fn refresh_refuel_sites(version: u32) -> bool {
    version <= 89
}

pub fn estimate_speck_payments(version: u32) -> bool {
    version < 91
}

/// Start time in minutes after midnight, only when missing in the format.
pub fn legacy_raid_start(version: u32) -> Option<u16> {
    (version < 178).then_some(7 * 60)
}

/// Each phase runs to completion before the engine reads the next input.
/// Panel initialization can change the selection, sound reset the music mode,
/// music the cheat option, and conversation reset the combat flags.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ResumePhase {
    FinishProgress,
    RestoreScreen { screen: u32 },
    ConfigureCheats { enabled: bool },
    RestoreTeams { flags: u32 },
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ResumeAction {
    MarkLoaded,
    CompleteProgress,
    RemoveProgress,
    InitializePanel,
    SelectSoldier,
    ResetSound,
    PlayMusic,
    EnableCheats,
    DisableCheats,
    ClearBusy,
    CheckSquads,
    RefreshDetection,
    RefreshCosts,
    RefreshLighting,
}

impl ResumePhase {
    pub fn actions(self) -> &'static [ResumeAction] {
        use ResumeAction::*;
        match self {
            Self::FinishProgress => &[MarkLoaded, CompleteProgress, RemoveProgress],
            Self::RestoreScreen { screen: 5 } => {
                &[InitializePanel, SelectSoldier, ResetSound, PlayMusic]
            }
            Self::RestoreScreen { .. } => &[ResetSound, PlayMusic],
            Self::ConfigureCheats { enabled: true } => &[EnableCheats],
            Self::ConfigureCheats { enabled: false } => &[DisableCheats],
            Self::RestoreTeams { flags } if flags & 0x40000 == 0 => &[
                ClearBusy,
                CheckSquads,
                RefreshDetection,
                RefreshCosts,
                RefreshLighting,
            ],
            Self::RestoreTeams { .. } => {
                &[CheckSquads, RefreshDetection, RefreshCosts, RefreshLighting]
            }
        }
    }
}

/// The companion file is checked only after restoring the UI and lighting.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum InventoryLoad {
    Read,
    Continue,
    Reject,
}

pub fn inventory_load(enabled: bool, result: Option<bool>) -> InventoryLoad {
    match (enabled, result) {
        (false, _) | (true, Some(true)) => InventoryLoad::Continue,
        (true, None) => InventoryLoad::Read,
        (true, Some(false)) => InventoryLoad::Reject,
    }
}

/// A pending reinforcement always consumes a draw, even with zero spread.
pub fn reinforcement_bound(pending: u32, spread: u16) -> Option<u32> {
    (pending != 0).then(|| u32::from(spread) + 1)
}

pub fn reinforcement_turn(turn: u32, minimum: u16, draw: u32) -> u32 {
    turn.wrapping_add(u32::from(minimum / 2)).wrapping_add(draw)
}

/// Outside boxing, clear player AI control before the native boxing callback.
pub fn player_control_after_load(boxing: i8, status: u32) -> Option<u32> {
    (boxing == 0).then_some(status & !0x20)
}

/// Re-evaluate the current soldier after the boxing callback. Dropping a
/// disguise also updates sight, so the engine still performs that operation.
pub fn drop_loaded_disguise(status: u32, flags: u32, new_traits: bool) -> bool {
    const MACHINE: u32 = 0x1000 | 0x8000;
    const DISGUISE: u32 = 4 | 8 | 0x20;
    (status & MACHINE != 0 || !new_traits) && flags & DISGUISE != 0
}

/// Selection happens after the progress callback, using the then current version.
/// Most readers communicate failure via the buffer flag alone. Only some also
/// stop the load on a false return value, even with a clear flag.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum StrategicSection {
    Loyalty,
    Vehicles,
    Militia,
    Bullets,
    Physics,
    AirRaid,
    TeamTurns,
    Explosions,
    Creatures,
    Status,
    Strategy,
    Lights,
    Watched,
    Cursor,
    Quotes,
    Backup,
    Meanwhile,
    Schedules,
}

impl StrategicSection {
    pub fn action(self, version: u32) -> SectionAction {
        use SectionAction::*;
        use StrategicSection::*;
        match self {
            Loyalty if version >= 21 => Read,
            Vehicles if version >= 22 => ReadChecked,
            Militia => ReadChecked,
            Bullets | Physics if version >= 24 => ReadChecked,
            AirRaid | TeamTurns if version >= 24 => Read,
            Explosions if version >= 25 => ReadChecked,
            Creatures if version >= 27 => Read,
            Status if version >= 28 => Read,
            Strategy if version >= 31 => ReadChecked,
            Lights if version >= 37 => ReadChecked,
            Watched if version >= 38 => Read,
            Cursor if version >= 39 => ReadChecked,
            Quotes if version >= 51 => Read,
            Backup if version >= 53 => Read,
            Meanwhile if version < 58 => CopyCurrentMeanwhile,
            Meanwhile => Read,
            Schedules if version >= 59 => ReplaceSchedules,
            _ => Skip,
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum MineTable {
    Mines,
    Sectors,
    HeadMiners,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct MineRecords {
    pub count: u32,
    pub bytes_per_record: u8,
    pub next: Option<MineTable>,
}

impl MineTable {
    /// A signed count precedes each list. Nonpositive counts consume no records.
    /// Read one record at a time: a short read stops at the last complete record.
    pub fn records(self, count: i32) -> MineRecords {
        let (bytes_per_record, next) = match self {
            Self::Mines => (52, Some(Self::Sectors)),
            Self::Sectors => (4, Some(Self::HeadMiners)),
            Self::HeadMiners => (8, None),
        };
        MineRecords {
            count: count.max(0) as u32,
            bytes_per_record,
            next,
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct GeneralLayout {
    pub extended: bool,
    pub refuel_sites: u8,
    pub logical_gap: u8,
}

/// The field reader accounts for missing sites when aligning later fields,
/// but the gap is not part of the old byte stream.
pub fn general_layout(version: u32) -> GeneralLayout {
    let refuel_sites = if version < 155 { 2 } else { 30 };
    GeneralLayout {
        extended: version >= 116,
        refuel_sites,
        logical_gap: 30 - refuel_sites,
    }
}

/// Choose the screen and meanwhile flags only after a complete general block.
pub fn general_restore(version: u32, screen: u32, old_flags: u16, flags: u32) -> (u32, u32) {
    let screen = match screen {
        5 | 9 | 10 => screen,
        _ => 9,
    };
    (
        screen,
        if version < 71 {
            u32::from(old_flags)
        } else {
            flags
        },
    )
}

/// Number of dealer status records on disk. From v102 onward the
/// inventory list count is a separate signed integer in the stream.
pub fn dealer_status_count(version: u32) -> u8 {
    match version {
        0..=53 => 17,
        54 => 18,
        55..=101 => 19,
        102..=166 => 40,
        _ => 80,
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SavedTable {
    Keys,
    Smoke,
    Lights,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TableLayout {
    Absent,
    Fixed(u16),
    Counted { limit: u16, alignment_record: bool },
}

impl SavedTable {
    pub fn layout(self, version: u32) -> TableLayout {
        match self {
            Self::Keys => TableLayout::Fixed(soldier_keys(version, 1)),
            // Before v37 one smoke record follows even a zero count. The
            // saved count still controls how many slots become active.
            Self::Smoke if version < 75 => TableLayout::Counted {
                limit: 25,
                alignment_record: version < 37,
            },
            // The caller gates lights at v37. Direct older reads still work.
            Self::Lights if version < 76 => TableLayout::Counted {
                limit: 500,
                alignment_record: false,
            },
            _ => TableLayout::Absent,
        }
    }
}

/// Expand the defined prefix of one legacy NPC script record into the
/// 40-byte layout used by current saves. The trailing four old bytes are
/// unused and may be absent from the last record after a language shift.
pub fn expand_npc_script(old: [u8; 28]) -> [u8; 40] {
    let mut record = [0; 40];
    record[..19].copy_from_slice(&old[..19]); // skip legacy filler at 19
    record[20..24].copy_from_slice(&old[20..24]); // fact and gift
    record[26..28].copy_from_slice(&old[26..28]); // action

    // Negative item IDs denote locations. Widen before negating i16::MIN.
    let item = i16::from_le_bytes([old[2], old[3]]);
    let required = if item < 0 {
        record[2..4].fill(0);
        -i32::from(item)
    } else {
        -1
    };
    let target = u16::from_le_bytes([old[24], old[25]]);
    let destination = if target < 25_600 {
        i32::from(target)
    } else {
        -1
    };
    record[28..32].copy_from_slice(&required.to_le_bytes());
    record[32..36].copy_from_slice(&destination.to_le_bytes());
    record
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct NpcQuotes {
    pub profiles: u16,
    pub sectors: u8,
    pub first_refresh: u8,
}

/// The backup contains profiles only. The main block before version 44
/// used the soldier limit instead of the roster size. The reader must
/// check the destination capacity even when the file has enough flags.
pub fn npc_quotes(version: u32, backup: bool) -> NpcQuotes {
    const REFRESH_BEFORE: [u32; 11] = [88, 89, 90, 92, 93, 94, 95, 96, 97, 98, 149];
    let profiles = if !backup && version < 44 {
        1284
    } else {
        profile_count(version)
    };
    NpcQuotes {
        profiles,
        sectors: if !backup && version >= 56 { 20 } else { 0 },
        first_refresh: if backup {
            REFRESH_BEFORE.len()
        } else {
            REFRESH_BEFORE.partition_point(|&limit| limit <= version)
        } as u8,
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum QuoteReplacement {
    Profiles,
    ProfilesAndCivilians,
    Backup,
}

/// Count completed slots, including absent quotes. A legacy request for
/// more profiles than the roster can hold is never publishable.
pub fn quote_replacement(
    version: u32,
    backup: bool,
    profiles: u32,
    sectors: u32,
) -> Option<QuoteReplacement> {
    let plan = npc_quotes(version, backup);
    if profiles > 255 || profiles != u32::from(plan.profiles) || sectors != u32::from(plan.sectors)
    {
        return None;
    }
    Some(if backup {
        QuoteReplacement::Backup
    } else if sectors == 0 {
        QuoteReplacement::Profiles
    } else {
        QuoteReplacement::ProfilesAndCivilians
    })
}

/// Number of 32-bit mask words stored per profile. A long-term opinion
/// follows the complete matrix for the five- and six-column formats only.
pub fn opinion_columns(version: u32) -> u8 {
    match version {
        ..156 => 0,
        156 => 3,
        157..=162 => 5,
        _ => 6,
    }
}

/// The old formats contain no flags in the newly added columns.
pub fn expand_opinion(columns: u8, mut row: [u32; 5]) -> [u32; 6] {
    match columns {
        3 => row[3..].fill(0),
        5 => (),
        _ => return [0; 6],
    }
    let [a, b, c, d, e] = row;
    [a, b, c, d, e, 0]
}

/// Number of profiles on disk, not the capacity of the live roster.
pub fn profile_count(version: u32) -> u16 {
    if version < 111 {
        170
    } else {
        255
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ProfileAction {
    pub restore_body: bool,
    pub voice_from_slot: bool,
    pub type_from_table: bool,
}

/// Only for successful reads. Restoring the fixed fields and inventory does
/// not restore the extensions (including the voice and profile type).
pub fn profile_action(version: u32, loaded_life_max: i8) -> ProfileAction {
    ProfileAction {
        restore_body: loaded_life_max <= 0,
        voice_from_slot: version < 173,
        type_from_table: version < 180,
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum LoadEvent {
    Header(u8),
    WarningAnswered { accepted: bool },
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum LoadStep {
    Fade,
    ResumeAndFade,
    WarnSaveVersion,
    WarnGameVersion,
    WarnBoth,
    ReadError,
    AskDelete,
}

/// The second prompt never grants permission to delete a save.
pub fn header_route(event: LoadEvent, tactical: bool) -> LoadStep {
    use LoadEvent::{Header, WarningAnswered};
    match event {
        Header(0) | WarningAnswered { accepted: true } => {
            if tactical {
                LoadStep::ResumeAndFade
            } else {
                LoadStep::Fade
            }
        }
        Header(1) => LoadStep::WarnSaveVersion,
        Header(2) => LoadStep::WarnGameVersion,
        Header(4) => LoadStep::ReadError,
        Header(_) => LoadStep::WarnBoth,
        WarningAnswered { accepted: false } => LoadStep::AskDelete,
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum QuickLoad {
    Reject,
    Start,
    ResumeTimer,
}

/// Start only if slot zero was found during the current page refresh.
pub fn quick_load(occupied: bool, tactical: bool) -> QuickLoad {
    match (occupied, tactical) {
        (false, _) => QuickLoad::Reject,
        (true, false) => QuickLoad::Start,
        (true, true) => QuickLoad::ResumeTimer,
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum FadePause {
    Keep,
    ResumeMap,
    ToggleTwice,
}

/// The map respects a player-requested pause. Other screens refresh a paused game
/// with two consecutive toggles, without reading the clock between them.
pub fn fade_pause(map: bool, paused: bool) -> FadePause {
    match (map, paused) {
        (true, false) => FadePause::ResumeMap,
        (false, true) => FadePause::ToggleTwice,
        _ => FadePause::Keep,
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SaveNotice {
    Silent,
    Quick,
    Regular,
}

/// The slot stored after a save is not necessarily the file number.
pub fn completion(id: i32, last: u32) -> (Option<i32>, SaveNotice) {
    match id {
        248 => (Some(if last == 0 { 6 } else { 7 }), SaveNotice::Silent),
        0 => (Some(0), SaveNotice::Quick),
        247 | ..0 => (None, SaveNotice::Regular),
        _ => (Some(id), SaveNotice::Regular),
    }
}

/// The end-of-turn alias bypasses the screen's occupancy table when loading.
pub fn load_slot(id: i32, occupied: bool) -> Option<u8> {
    match u8::try_from(id).ok()? {
        248 => Some(248),
        slot @ 0..=247 if occupied => Some(slot),
        _ => None,
    }
}

pub fn slot(start: u16, relative: i32) -> Option<u8> {
    if !(0..255).contains(&relative) {
        return None;
    }

    u8::try_from(i32::from(start) + relative)
        .ok()
        .filter(|&sum| sum < u8::MAX)
}

/// The save screen reads the original option byte, not a normalized flag.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct SlotLayout {
    pub rows: u8,
    pub height: u8,
    pub step: u8,
    pub text_y: u8,
    pub selected: u8,
    pub normal: u8,
}

pub fn slot_layout(option: u8) -> SlotLayout {
    if option == 1 {
        SlotLayout {
            rows: 19,
            height: 15,
            step: 20,
            text_y: 5,
            selected: 1,
            normal: 0,
        }
    } else {
        SlotLayout {
            rows: 11,
            height: 30,
            step: 35,
            text_y: 11,
            selected: 3,
            normal: 2,
        }
    }
}

/// Page navigation always steps by 19, unlike restoration of the last slot.
/// Button fields are changes, not final states: `None` leaves a button alone.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct PageTurn {
    pub page: u16,
    pub start: u16,
    pub previous: Option<bool>,
    pub next: Option<bool>,
}

pub fn turn_page(page: u16, forward: bool) -> Option<PageTurn> {
    const LAST: u16 = 12;
    if page > LAST {
        return None;
    }
    let target = if forward {
        (page < LAST).then_some(page + 1)?
    } else {
        page.checked_sub(1)?
    };
    Some(PageTurn {
        page: target,
        start: target * 19,
        previous: if forward {
            Some(true)
        } else {
            (target == 0).then_some(false)
        },
        next: if forward {
            (target == LAST).then_some(false)
        } else {
            Some(true)
        },
    })
}

/// The legacy shortcuts always address 19 rows, even in the 11-row layout.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Selection {
    Ignore,
    Select,
    EditDescription,
}

/// Same-row saving closes the old field but does not open a new one.
pub fn select_slot(current: i32, requested: u8, saving: bool, occupied: bool) -> Selection {
    match (saving, occupied) {
        (false, false) => Selection::Ignore,
        (true, _) if current != i32::from(requested) => Selection::EditDescription,
        _ => Selection::Select,
    }
}

/// A match is a request, not a guarantee that the slot can be loaded.
pub fn slot_shortcut(key: u32) -> Option<u8> {
    let byte = u8::try_from(key).ok()?;
    b"1234567890!@#$%^&*("
        .iter()
        .position(|&candidate| candidate == byte)
        .map(|row| row as u8)
}

/// Target passed to SetSelection, not necessarily the row it accepts.
/// Bit zero describes the first row of the displayed page.
pub fn navigate_slot(
    page: u16,
    width: u16,
    current: i32,
    saving: bool,
    up: bool,
    occupied: u32,
) -> Option<u16> {
    if !matches!(width, 11 | 19) {
        return None;
    }
    let first = u16::from(saving && page == 0);
    if current == -1 {
        // Loading tries row zero even when empty. C++ clears the graphics
        // before SetSelection checks occupancy and may reject that row.
        return (!up).then_some(first);
    }
    let row = u16::try_from(current).ok()?;
    if !(first..width).contains(&row) {
        return None;
    }
    let allowed = |i: &u16| saving || occupied & (1 << *i) != 0;
    if up {
        (first..row).rev().find(allowed)
    } else {
        (row + 1..width).find(allowed)
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum SlotLabel {
    Quick,
    Timed(i32),
    EndTurn(i32),
    Regular(i32),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct SlotHint {
    pub label: SlotLabel,
    pub show_date: bool,
    pub enabled: bool,
}

/// The screen chooses special labels by page and row, not by filename.
/// Restoring a page and paging forward can use different strides.
pub fn slot_hint(
    page: u16,
    start: u16,
    row: u8,
    saving: bool,
    occupied: bool,
    time_valid: bool,
) -> SlotHint {
    let index = i32::from(start) + i32::from(row);
    let label = match (page, row) {
        (0, 0) => SlotLabel::Quick,
        (0, 1..=5) => SlotLabel::Timed(index),
        (0, 6..=7) => SlotLabel::EndTurn(index - 6),
        _ => SlotLabel::Regular(index - 7),
    };
    SlotHint {
        label,
        show_date: occupied && time_valid,
        enabled: saving || occupied,
    }
}

pub fn filename(slot: u8, last: u32, quick: u32) -> FileName {
    match slot {
        0 if quick == 0 => FileName::Quick,
        0 => FileName::QuickNumber(quick),
        1..=5 => FileName::Timed(u32::from(slot)),
        6 => FileName::EndTurn(0),
        7 => FileName::EndTurn(1),
        248 => FileName::EndTurn(last),
        _ => FileName::Regular(u32::from(slot) - 7),
    }
}

pub fn header(description: &[i32; 128], version: &[u8; 16]) -> bool {
    description.contains(&0) && version.contains(&0)
}

/// Returns mismatch bits 0 and 1, or 4 alone if either byte string lacks a NUL.
pub fn version(saved: u32, current: u32, actual: &[u8; 16], expected: &[u8; 16]) -> u32 {
    let (Some(a), Some(e)) = (
        actual.iter().position(|&byte| byte == 0),
        expected.iter().position(|&byte| byte == 0),
    ) else {
        return 4;
    };

    u32::from(saved != current) | (u32::from(actual[..a] != expected[..e]) << 1)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn delivery_steps_use_the_version_at_the_call() {
        use DeliveryAction::*;
        use DeliveryStep::*;
        for (step, first, before, after) in [
            (VehicleMovement, 61, Skip, ReadOldGroups),
            (VehicleMovement, 84, ReadOldGroups, ReadGroups),
            (PlayerKnowledge, 62, ResetKnowledge, Skip),
            (Contracts, 67, Skip, ReadContracts),
            (LeftItems, 70, Skip, ReadLeftItems),
            (Fuel, 74, AddFuel, Skip),
            (Orders, 85, Skip, ReadOrders),
            (LegacyOrders, 85, TransferOrders, Skip),
        ] {
            for header in [0, 105, 106, u32::MAX] {
                assert_eq!(step.action(first - 1, header), before);
                assert_eq!(step.action(first, header), after);
            }
        }
        for version in [0, 105, 106, u32::MAX] {
            assert_eq!(Shipments.action(version, 105), Skip);
            assert_eq!(Shipments.action(version, 106), ReadShipments);
        }
    }

    #[test]
    fn campaign_blocks_cover_only_their_format_versions() {
        use CampaignBlock::*;
        for (block, first, last) in [
            (MercProfiles, 113, u32::MAX),
            (LegacyProfileTypes, 113, 179),
            (LuaGlobals, 114, u32::MAX),
            (LegacyVehicles, 124, 143),
            (SaveData, 126, u32::MAX),
            (Email, 127, u32::MAX),
            (HiddenTowns, 128, u32::MAX),
            (Briefing, 130, u32::MAX),
            (ItemVisibility, 148, u32::MAX),
            (StatisticsAndIncident, 150, u32::MAX),
            (Dialogue, 157, u32::MAX),
        ] {
            assert!(!block.is_present(first - 1));
            assert!(block.is_present(first));
            assert!(block.is_present(last));
            if last < u32::MAX {
                assert!(!block.is_present(last + 1));
            }
        }
    }

    #[test]
    fn final_load_steps_use_the_version_at_each_decision() {
        use FinalLoadAction::*;
        use FinalLoadStep::*;
        let reset = ReplaceUpdates { minutes: 90 };
        let steps = [SpecialDivision, DivisionUpdate, IndividualMilitia];
        for (version, expected) in [
            (0, [Initialize, reset, Initialize]),
            (163, [Initialize, reset, Initialize]),
            (164, [Load, reset, Initialize]),
            (165, [Load, reset, Initialize]),
            (166, [Load, reset, Load]),
            (167, [Load, reset, Load]),
            (168, [Load, KeepUpdates, Load]),
            (u32::MAX, [Load, KeepUpdates, Load]),
        ] {
            assert_eq!(steps.map(|step| step.action(version)), expected);
        }
    }

    #[test]
    fn post_load_repairs_keep_independent_boundaries() {
        assert!(!send_merc_intro(1, 2, false, false));
        assert!(send_merc_intro(1, 3, false, false));
        assert!(!send_merc_intro(2, 3, false, false));
        assert!(!send_merc_intro(1, 3, true, false));
        assert!(!send_merc_intro(1, 3, false, true));
        assert!(cancel_legacy_orders(40));
        assert!(!cancel_legacy_orders(41));
        assert!(use_alternate_tixa_map(121, false, true));
        assert!(use_alternate_tixa_map(121, true, false));
        assert!(!use_alternate_tixa_map(121, true, true));
        assert!(!use_alternate_tixa_map(122, false, false));
        assert!(check_merc_day(122, 6));
        assert!(!check_merc_day(123, 6));
        assert!(!check_merc_day(122, 7));
    }

    #[test]
    fn last_merc_index_counts_slots_with_exact_flags() {
        let mut offers = [[0, 1, 1]; 255];
        assert_eq!(repaired_merc_index(29, &offers), None);
        assert_eq!(repaired_merc_index(30, &offers), Some(0));
        offers[0] = [255, 1, 1];
        offers[1] = [2, 2, 255];
        assert_eq!(repaired_merc_index(30, &offers), Some(0));
        offers[254] = [255, 0, 1];
        assert_eq!(repaired_merc_index(30, &offers), Some(1));
        assert_eq!(repaired_merc_index(u32::MAX, &[[1, 1, 0]; 255]), Some(254));
    }

    #[test]
    fn sector_restore_and_tactical_boundaries() {
        assert!(restore_sector(49, false));
        assert!(!restore_sector(50, false));
        assert!(restore_sector(u32::MAX, true));
        for byte in u8::MIN..=u8::MAX {
            assert_eq!(restore_ambient_light(byte as i8), byte == 0);
            assert_eq!(restore_ui_lock(byte), byte >= 2);
        }
        for bit in 0..32 {
            let flag = 1u32 << bit;
            assert_eq!(end_tactical_load(flag) == 0, bit == 24);
            assert_eq!(restore_visibility(flag) == 0, matches!(bit, 4 | 6));
            assert_eq!(reset_pending_teams(flag), bit == 18);
        }
        assert_eq!(end_tactical_load(u32::MAX), 0xfeff_ffff);
        assert_eq!(restore_visibility(u32::MAX), 0xffff_ffaf);
    }

    #[test]
    fn pilot_and_old_campaign_corrections() {
        for v in (0..=187).chain([0x1_003d]) {
            assert_eq!(relocate_pilot(v, false), v > 60 && v < 66);
            assert!(!relocate_pilot(v, true));
            let repairs = legacy_merc_repairs(v, true);
            assert_eq!(repairs.clear_vehicle_repairs, v <= 67);
            assert_eq!(repairs.mark_first_visit, v <= 72);
            assert!(!legacy_merc_repairs(v, false).mark_first_visit);
            assert_eq!(repairs.transfer_contracts, v <= 76);
            assert_eq!(refresh_refuel_sites(v), v < 90);
            assert_eq!(estimate_speck_payments(v), v <= 90);
            assert_eq!(legacy_raid_start(v), (v <= 177).then_some(420));
        }
        assert_eq!(pilot_location(0), Some((15, 2)));
        assert_eq!(pilot_location(1), Some((14, 5)));
        assert_eq!(pilot_location(2), Some((12, 4)));
        assert_eq!(pilot_location(3), Some((16, 3)));
        assert_eq!(pilot_location(0x1_0000), None);
        assert_eq!(pilot_location(u32::MAX), None);
        assert_eq!(legacy_raid_start(u32::MAX), None);
    }

    #[test]
    fn resume_actions_are_ordered_per_callback_boundary() {
        use super::{ResumeAction::*, ResumePhase::*};
        assert_eq!(
            FinishProgress.actions(),
            &[MarkLoaded, CompleteProgress, RemoveProgress]
        );
        for screen in [0, 4, 5, 6, 261, u32::MAX] {
            let actions = RestoreScreen { screen }.actions();
            if screen == 5 {
                assert_eq!(
                    actions,
                    &[InitializePanel, SelectSoldier, ResetSound, PlayMusic]
                );
            } else {
                assert_eq!(actions, &[ResetSound, PlayMusic]);
            }
        }
        assert_eq!(ConfigureCheats { enabled: true }.actions(), &[EnableCheats]);
        assert_eq!(
            ConfigureCheats { enabled: false }.actions(),
            &[DisableCheats]
        );
        let all = [
            ClearBusy,
            CheckSquads,
            RefreshDetection,
            RefreshCosts,
            RefreshLighting,
        ];
        for flags in [0, 1 << 18, !(1 << 18), u32::MAX] {
            let skip = usize::from(flags & (1 << 18) != 0);
            assert_eq!(RestoreTeams { flags }.actions(), &all[skip..]);
        }
    }

    #[test]
    fn optional_pool_gates_both_reinforcement_draws() {
        use InventoryLoad::*;
        assert_eq!(inventory_load(false, None), Continue);
        assert_eq!(inventory_load(true, None), Read);
        assert_eq!(inventory_load(true, Some(false)), Reject);
        assert_eq!(inventory_load(true, Some(true)), Continue);
        assert_eq!(reinforcement_bound(0, 65535), None);
        assert_eq!(reinforcement_bound(1, 0), Some(1));
        assert_eq!(reinforcement_bound(u32::MAX, 65535), Some(65536));
        assert_eq!(reinforcement_turn(u32::MAX, 7, 5), 7);
        assert_eq!(reinforcement_turn(0, 65535, 65535), 98302);
    }

    #[test]
    fn boxing_and_disguise_are_separate_checks() {
        for boxing in [i8::MIN, -1, 1, i8::MAX] {
            assert_eq!(player_control_after_load(boxing, u32::MAX), None);
        }
        assert_eq!(player_control_after_load(0, u32::MAX), Some(!32));
        assert_eq!(player_control_after_load(0, 32), Some(0));
        for machine in [0x1000, 0x8000] {
            for covert in [4, 8, 32] {
                assert!(drop_loaded_disguise(machine, covert, true));
                assert!(!drop_loaded_disguise(32, covert, true));
                assert!(drop_loaded_disguise(32, covert, false));
            }
            assert!(!drop_loaded_disguise(machine, !44, false));
        }
    }

    #[test]
    fn section_actions_at_each_boundary() {
        use SectionAction::*;
        use StrategicSection::*;
        for (section, first, action) in [
            (Loyalty, 21, Read),
            (Vehicles, 22, ReadChecked),
            (Bullets, 24, ReadChecked),
            (Physics, 24, ReadChecked),
            (AirRaid, 24, Read),
            (TeamTurns, 24, Read),
            (Explosions, 25, ReadChecked),
            (Creatures, 27, Read),
            (Status, 28, Read),
            (Strategy, 31, ReadChecked),
            (Lights, 37, ReadChecked),
            (Watched, 38, Read),
            (Cursor, 39, ReadChecked),
            (Quotes, 51, Read),
            (Backup, 53, Read),
            (Meanwhile, 58, Read),
            (Schedules, 59, ReplaceSchedules),
        ] {
            assert_eq!(
                section.action(first - 1),
                if section == Meanwhile {
                    CopyCurrentMeanwhile
                } else {
                    Skip
                }
            );
            assert_eq!(section.action(first), action);
            assert_eq!(section.action(u32::MAX), action);
        }
        assert_eq!(Militia.action(0), ReadChecked);
        assert_eq!(Militia.action(u32::MAX), ReadChecked);
    }

    #[test]
    fn mine_tables_walk_the_three_lists_without_a_vanilla_limit() {
        for n in [i32::MIN, -1, 0, 1, 7, 255, 256, i32::MAX] {
            let mut list = Some(MineTable::Mines);
            for size in [52, 4, 8] {
                let plan = list.unwrap().records(n);
                assert_eq!(plan.count, u32::try_from(n).unwrap_or_default());
                assert_eq!(plan.bytes_per_record, size);
                list = plan.next;
            }
            assert_eq!(list, None);
        }
    }

    #[test]
    fn general_block_boundaries() {
        for v in (0..=187).chain([u32::MAX]) {
            let layout = general_layout(v);
            let expected = match v {
                0..=115 => (false, 2, 28),
                116..=154 => (true, 2, 28),
                _ => (true, 30, 0),
            };
            assert_eq!(
                (layout.extended, layout.refuel_sites, layout.logical_gap),
                expected
            );
            for id in (0..=255).chain([65541, u32::MAX]) {
                let selected = if id == 5 || id == 10 { id } else { 9 };
                let chosen = if v <= 70 { 65535 } else { 0x80000007 };
                assert_eq!(
                    general_restore(v, id, 65535, 0x80000007),
                    (selected, chosen)
                );
            }
        }
    }

    #[test]
    fn dealer_status_layouts() {
        for v in (0..=187).chain([u32::MAX]) {
            let expected = if v < 102 {
                19 - u8::from(v < 54) - u8::from(v < 55)
            } else if v < 167 {
                40
            } else {
                80
            };
            assert_eq!(dealer_status_count(v), expected);
        }
    }

    #[test]
    fn saved_table_layouts() {
        use TableLayout::*;
        for v in (0..=187).chain([u32::MAX]) {
            assert_eq!(
                SavedTable::Keys.layout(v),
                Fixed(if v <= 152 { 64 } else { 255 })
            );
            let smoke = match v {
                0..=36 => Counted {
                    limit: 25,
                    alignment_record: true,
                },
                37..=74 => Counted {
                    limit: 25,
                    alignment_record: false,
                },
                _ => Absent,
            };
            assert_eq!(SavedTable::Smoke.layout(v), smoke);
            let light = if v <= 75 {
                Counted {
                    limit: 500,
                    alignment_record: false,
                }
            } else {
                Absent
            };
            assert_eq!(SavedTable::Lights.layout(v), light);
        }
    }

    #[test]
    fn expand_npc_script_values() {
        for bits in 0..=u16::MAX {
            let mut input = [0x95; 28];
            input[2..4].copy_from_slice(&bits.to_le_bytes());
            input[24..26].copy_from_slice(&bits.to_le_bytes());
            let out = expand_npc_script(input);
            let mut expected = [0x95; 40];
            let (item, grid) = if bits < 32768 {
                (bits, -1)
            } else {
                (0, 65536 - i32::from(bits))
            };
            expected[2..4].copy_from_slice(&item.to_le_bytes());
            expected[19] = 0;
            expected[24..26].fill(0);
            expected[28..32].copy_from_slice(&grid.to_le_bytes());
            let dest = if bits <= 25599 { i32::from(bits) } else { -1 };
            expected[32..36].copy_from_slice(&dest.to_le_bytes());
            expected[36..].fill(0);
            assert_eq!(out, expected);
        }
    }

    #[test]
    fn npc_quote_replacement_requires_both_ranges() {
        use super::quote_replacement as replace;
        use super::QuoteReplacement::*;
        for (v, second, n, s, action) in [
            (43, true, 170, 0, Backup),
            (44, false, 170, 0, Profiles),
            (55, false, 170, 0, Profiles),
            (56, false, 170, 20, ProfilesAndCivilians),
            (110, true, 170, 0, Backup),
            (111, false, 255, 20, ProfilesAndCivilians),
            (187, true, 255, 0, Backup),
        ] {
            assert_eq!(replace(v, second, n, s), Some(action));
            for i in [0, n - 1, n + 1, u32::MAX] {
                assert_eq!(replace(v, second, i, s), None);
            }
            for i in [1, 19, 21, u32::MAX] {
                assert_eq!(replace(v, second, n, i), None);
            }
        }
        assert_eq!(replace(43, false, 1284, 0), None);
        assert_eq!(replace(187, false, 255, 0), None);
    }

    #[test]
    fn npc_quote_transitions() {
        for v in (0..=187).chain([u32::MAX]) {
            let main = npc_quotes(v, false);
            let backup = npc_quotes(v, true);
            assert_eq!(main.profiles, if v < 44 { 1284 } else { backup.profiles });
            assert_eq!(backup.profiles, if v < 111 { 170 } else { 255 });
            assert_eq!(main.sectors, if v < 56 { 0 } else { 20 });
            assert_eq!((backup.sectors, backup.first_refresh), (0, 11));
            let group = match v {
                0..=87 => 0,
                88..=89 => v - 87,
                90..=91 => 3,
                92..=97 => v - 88,
                98..=148 => 10,
                _ => 11,
            };
            assert_eq!(u32::from(main.first_refresh), group);
        }
    }

    #[test]
    fn knowledge_layout_transitions() {
        use KnowledgeField::*;
        for (version, quests, lua) in [(124, 30, 0), (125, 255, 0), (170, 255, 0), (171, 255, 4000)]
        {
            assert_eq!(Quests.wire_bytes(version), quests);
            assert_eq!(Facts.wire_bytes(version), 500);
            assert_eq!(Lua.wire_bytes(version), lua);
            assert_eq!(PublicLocation.wire_bytes(version), 14_124);
            assert_eq!(Location.wire_bytes(version), 1_648_656);
            assert_eq!(NoiseGrid.wire_bytes(version), 11);
        }
    }

    #[test]
    fn embedded_transfer_needs_reader_and_buffer_success() {
        use AfterTransfer::*;
        use FileTransfer::*;
        for (file, next) in [
            (Finances, ReadHistory),
            (History, ReadFiles),
            (Files, Done),
            (Maps, Done),
            (Quotes, Done),
        ] {
            assert_eq!(file.after(true, false), next);
            for (result, failed) in [(false, false), (false, true), (true, true)] {
                assert_eq!(file.after(result, failed), Abort);
            }
        }
    }

    #[test]
    fn embedded_restore_accepts_only_after_close() {
        use RestoreAction::*;
        use RestorePhase::*;
        for size in [0, 1, u32::MAX] {
            for phase in [Prefix, Payload, Write, Close] {
                assert_eq!(phase.after(size, false), Reject);
            }
            assert_eq!(
                Prefix.after(size, true),
                if size == 0 { CloseTarget } else { ReadPayload }
            );
            assert_eq!(
                Payload.after(size, true),
                if size == 0 { Reject } else { WritePayload }
            );
            assert_eq!(
                Write.after(size, true),
                if size == 0 { Reject } else { CloseTarget }
            );
            assert_eq!(Close.after(size, true), Accept);
        }
    }

    #[test]
    fn embedded_files_require_exact_counts() {
        use EmbeddedEvent::*;
        use EmbeddedStep::*;
        for size in [0, 1, 4, 255, 65536, i32::MAX as u32, 1 << 31, u32::MAX] {
            let after = if size == 0 { Done } else { Allocate };
            assert_eq!(
                embedded_step(Source, size),
                if size == 0 { Fail } else { WriteSize }
            );
            assert_eq!(embedded_step(PrefixRead, size), after);
            for n in [0, 3, 4, 5, size.wrapping_sub(1), size, size.wrapping_add(1)] {
                assert_eq!(
                    embedded_step(PrefixWritten(n), size),
                    if n == 4 { after } else { Fail }
                );
                assert_eq!(
                    embedded_step(SourceRead(n), size),
                    if n == size { WriteData } else { Fail }
                );
                assert_eq!(
                    embedded_step(DataWritten(n), size),
                    if n == size { Done } else { Fail }
                );
            }
        }
    }

    #[test]
    fn soldier_path_unsigned_fields_and_speed_bytes() {
        assert_eq!(soldier_path_count([0; 4]), 0);
        assert_eq!(soldier_path_count([0xff; 4]), u32::MAX);
        assert_eq!(soldier_path_count([1, 2, 3, 0x80]), 0x80030201);
        for speed in 0..=u8::MAX {
            let node = soldier_waypoint([0, 0x80, 0xfe, 0xff, 5, 6, 7, 8, speed]);
            assert_eq!(node.sector, 0xfffe8000);
            assert_eq!(node.eta, 0x08070605);
            assert_eq!(node.speed, speed);
        }
    }

    #[test]
    fn soldier_flags_and_legacy_repairs() {
        for (version, cost, neutral, attacker) in [
            (82, true, true, true),
            (83, false, true, true),
            (93, false, true, true),
            (94, false, false, true),
            (98, false, false, true),
            (99, false, false, false),
        ] {
            assert_eq!(soldier_slot(version, 0), None);
            let repairs = soldier_slot(version, 255).unwrap();
            assert_eq!(repairs.recover_cost, cost);
            assert_eq!(repairs.fix_german_neutral, neutral);
            assert_eq!(repairs.reset_attacker, attacker);
        }
        assert_eq!(soldier_keys(152, 0), 0);
        assert_eq!(soldier_keys(152, 128), 64);
        assert_eq!(soldier_keys(153, 1), 255);
    }

    #[test]
    fn opinion_formats_and_missing_columns() {
        for (version, columns) in [
            (0, 0),
            (155, 0),
            (156, 3),
            (157, 5),
            (162, 5),
            (163, 6),
            (0x1009c, 6),
            (u32::MAX, 6),
        ] {
            assert_eq!(opinion_columns(version), columns);
        }
        let row = [0x80000000, 2, 0xffffffff, 7, 0x12345678];
        for columns in 0..=u8::MAX {
            let mut expected = [0; 6];
            if matches!(columns, 3 | 5) {
                let n = usize::from(columns);
                expected[..n].copy_from_slice(&row[..n]);
            }
            assert_eq!(expand_opinion(columns, row), expected);
        }
    }

    #[test]
    fn profile_body_and_extensions_have_independent_sources() {
        assert_eq!(profile_count(110), 170);
        assert_eq!(profile_count(111), 255);
        for (version, voice_from_slot, type_from_table) in [
            (172, true, true),
            (173, false, true),
            (179, false, true),
            (180, false, false),
        ] {
            for life in [0, 1, i8::MIN, i8::MAX] {
                assert_eq!(
                    profile_action(version, life),
                    ProfileAction {
                        restore_body: life <= 0,
                        voice_from_slot,
                        type_from_table,
                    }
                );
            }
        }
    }

    #[test]
    fn header_and_warning_use_the_current_screen() {
        use LoadEvent::{Header, WarningAnswered};
        use LoadStep::*;
        for (tactical, fade) in [(true, ResumeAndFade), (false, Fade)] {
            let route = |event| header_route(event, tactical);
            assert_eq!(route(Header(4)), ReadError);
            assert_eq!(route(Header(1)), WarnSaveVersion);
            assert_eq!(route(WarningAnswered { accepted: false }), AskDelete);
            assert_eq!(route(Header(2)), WarnGameVersion);
            assert_eq!(route(WarningAnswered { accepted: true }), fade);
            assert_eq!(route(Header(3)), WarnBoth);
            assert_eq!(route(Header(255)), WarnBoth);
            assert_eq!(route(Header(0)), fade);
        }
    }

    #[test]
    fn only_a_tactical_quick_load_resumes_the_timer() {
        assert_eq!(quick_load(false, false), QuickLoad::Reject);
        assert_eq!(quick_load(false, true), QuickLoad::Reject);
        assert_eq!(quick_load(true, false), QuickLoad::Start);
        assert_eq!(quick_load(true, true), QuickLoad::ResumeTimer);
    }

    #[test]
    fn fade_pause_distinguishes_player_pause_from_clock_pause() {
        assert_eq!(fade_pause(true, true), FadePause::Keep);
        assert_eq!(fade_pause(true, false), FadePause::ResumeMap);
        assert_eq!(fade_pause(false, true), FadePause::ToggleTwice);
        assert_eq!(fade_pause(false, false), FadePause::Keep);
    }

    #[test]
    fn completion_distinguishes_alias_from_its_physical_slots() {
        use SaveNotice::{Quick, Regular, Silent};
        assert_eq!(completion(0, 1), (Some(0), Quick));
        assert_eq!(completion(248, 0), (Some(6), Silent));
        assert_eq!(completion(248, 256), (Some(7), Silent));
        for id in [6, 7, 246, 249, 255] {
            assert_eq!(completion(id, 0), (Some(id), Regular));
        }
        for id in [i32::MIN, -1, 247] {
            assert_eq!(completion(id, 0), (None, Regular));
        }
    }

    #[test]
    fn loading_never_wraps_ids_and_only_the_alias_ignores_occupancy() {
        for id in [i32::MIN, -256, -8, -1, 249, 255, 256, 504, i32::MAX] {
            assert_eq!(load_slot(id, true), None);
            assert_eq!(load_slot(id, false), None);
        }
        for slot in 0..=247u8 {
            assert_eq!(load_slot(slot.into(), true), Some(slot));
            assert_eq!(load_slot(slot.into(), false), None);
        }
        assert_eq!(load_slot(248, false), Some(248));
        assert_eq!(load_slot(248, true), Some(248));
    }

    #[test]
    fn only_a_literal_one_enables_the_compact_layout() {
        let compact = slot_layout(1);
        let original = slot_layout(0);
        assert_eq!((original.rows, compact.rows), (11, 19));
        for option in 2..=u8::MAX {
            assert_eq!(slot_layout(option), original);
        }
        for layout in [compact, original] {
            assert_eq!(layout.step - layout.height, 5);
            assert_eq!(layout.selected, layout.normal + 1);
        }
    }

    #[test]
    fn selection_distinguishes_rejection_from_reselecting_a_save() {
        use Selection::{EditDescription, Ignore, Select};
        for row in 0..=u8::MAX {
            for previous in [-1, 0, 8, 254, 255, 256, i32::MAX] {
                assert_eq!(select_slot(previous, row, false, false), Ignore);
                assert_eq!(select_slot(previous, row, false, true), Select);
                let expected = if previous == i32::from(row) {
                    Select
                } else {
                    EditDescription
                };
                assert_eq!(select_slot(previous, row, true, true), expected);
                assert_eq!(select_slot(previous, row, true, false), expected);
            }
        }
    }

    #[test]
    fn paging_updates_only_the_affected_buttons() {
        assert_eq!(turn_page(0, false), None);
        assert_eq!(turn_page(12, true), None);
        assert_eq!(turn_page(u16::MAX, false), None);
        for page in 0..12 {
            let there = turn_page(page, true).unwrap();
            assert_eq!((there.page, there.start), (page + 1, (page + 1) * 19));
            assert_eq!(there.previous, Some(true));
            assert_eq!(there.next, (page == 11).then_some(false));
            let back = turn_page(there.page, false).unwrap();
            assert_eq!((back.page, back.start), (page, page * 19));
            assert_eq!(back.previous, (page == 0).then_some(false));
            assert_eq!(back.next, Some(true));
        }
    }

    #[test]
    fn shortcuts_follow_the_number_row_without_truncating_keys() {
        for (row, key) in "1234567890!@#$%^&*(".chars().enumerate() {
            assert_eq!(slot_shortcut(key.into()), Some(row as u8));
            assert_eq!(slot_shortcut(u32::from(key) + 256), None);
        }
        for key in [0, 41, 65, 256, u32::MAX] {
            assert_eq!(slot_shortcut(key), None);
        }
    }

    #[test]
    fn arrow_targets_preserve_the_first_attempt_and_gaps() {
        for width in [11, 19] {
            let load = |i, up| navigate_slot(0, width, i, false, up, 0b110100);
            assert_eq!(load(-1, false), Some(0));
            assert_eq!(load(-1, true), None);
            assert_eq!(load(0, false), Some(2));
            assert_eq!(load(2, false), Some(4));
            assert_eq!(load(4, true), Some(2));
            assert_eq!(load(5, false), None);
            for i in [i32::MIN, -2, i32::from(width), i32::MAX] {
                assert_eq!(load(i, true), None);
                assert_eq!(load(i, false), None);
            }
            for page in [0, 1, 12] {
                let save = |i, up| navigate_slot(page, width, i, true, up, 0);
                let first = u16::from(page == 0);
                assert_eq!(save(-1, false), Some(first));
                assert_eq!(save(first.into(), true), None);
                assert_eq!(save(0, false), (page != 0).then_some(1));
                assert_eq!(save(i32::from(width) - 1, false), None);
            }
        }
        for width in [0, 10, 12, 20, 32, u16::MAX] {
            assert_eq!(navigate_slot(0, width, 0, false, false, u32::MAX), None);
        }
    }

    #[test]
    fn slot_hint_labels_are_not_filenames() {
        use SlotLabel::*;
        for (page, start, row, label) in [
            (0, 0, 0, Quick),
            (0, 0, 5, Timed(5)),
            (0, 0, 6, EndTurn(0)),
            (0, 0, 7, EndTurn(1)),
            (0, 0, 8, Regular(1)),
            (1, 11, 0, Regular(4)),
            (1, 19, 0, Regular(12)),
            (22, 242, 6, Regular(241)),
            (1, 0, 0, Regular(-7)),
            (0, 19, 6, EndTurn(19)),
            (u16::MAX, u16::MAX, u8::MAX, Regular(65_783)),
        ] {
            assert_eq!(
                slot_hint(page, start, row, false, false, false).label,
                label
            );
        }
    }

    #[test]
    fn slot_pairs_and_extrema() {
        for start in 0_u16..=255 {
            for relative in -1..=256 {
                let expected = if relative >= 0 && relative < 255 - i32::from(start) {
                    Some(u8::try_from(i32::from(start) + relative).unwrap())
                } else {
                    None
                };
                assert_eq!(slot(start, relative), expected, "{start}, {relative}");
            }

            for relative in [i32::MIN, i32::MAX] {
                assert_eq!(slot(start, relative), None);
            }
        }

        for relative in [i32::MIN, -1, 0, 1, 254, 255, i32::MAX] {
            assert_eq!(slot(u16::MAX, relative), None);
        }
        assert_eq!(slot(256, 0), None);
    }

    #[test]
    fn filename_classes() {
        use FileName::*;

        assert_eq!(filename(0, u32::MAX, 0), Quick);
        assert_eq!(filename(0, 0, u32::MAX), QuickNumber(u32::MAX));
        for n in 1..=5 {
            assert_eq!(filename(n, u32::MAX, u32::MAX), Timed(u32::from(n)));
        }
        assert_eq!(filename(6, u32::MAX, u32::MAX), EndTurn(0));
        assert_eq!(filename(7, u32::MAX, u32::MAX), EndTurn(1));
        for last in [0, 1, 2, u32::MAX] {
            assert_eq!(filename(248, last, u32::MAX), EndTurn(last));
        }
        for n in (8..=247).chain(249..=255) {
            assert_eq!(filename(n, u32::MAX, u32::MAX), Regular(u32::from(n) - 7));
        }
    }

    #[test]
    fn header_checks_raw_terminators_only() {
        let mut description = [i32::MIN; 128];
        let mut bytes = [u8::MAX; 16];
        assert!(!header(&description, &bytes));
        description[127] = 0;
        assert!(!header(&description, &bytes));
        bytes[15] = 0;
        assert!(header(&description, &bytes));
        description[127] = -1;
        assert!(!header(&description, &bytes));
        description[1] = 0;
        bytes[0] = 0;
        bytes[15] = u8::MAX;
        assert!(header(&description, &bytes));
    }

    #[test]
    fn version_flags_and_terminators() {
        let mut actual = [u8::MAX; 16];
        actual[1] = 0;
        let mut expected = actual;
        expected[2] = 42;
        assert_eq!(version(0, 0, &actual, &expected), 0);
        assert_eq!(version(0, u32::MAX, &actual, &expected), 1);
        expected[0] = 254;
        assert_eq!(version(0, 0, &actual, &expected), 2);
        assert_eq!(version(u32::MAX, 0, &actual, &expected), 3);

        expected[0] = 0;
        assert_eq!(version(0, 0, &actual, &expected), 2);
        assert_eq!(version(0, 0, &expected, &[0; 16]), 0);

        let malformed = [u8::MAX; 16];
        assert_eq!(version(0, 1, &malformed, &expected), 4);
        assert_eq!(version(0, 1, &actual, &malformed), 4);
        assert_eq!(version(0, 1, &malformed, &malformed), 4);

        let mut full = malformed;
        full[15] = 0;
        assert_eq!(version(0, 0, &full, &full), 0);
        assert_eq!(version(0, 0, &actual, &full), 2);
    }
}
pub mod held_pool;

pub mod late_pool;

pub mod pool_read;

pub mod pool_write;

pub mod object_write;

pub mod object_read;
