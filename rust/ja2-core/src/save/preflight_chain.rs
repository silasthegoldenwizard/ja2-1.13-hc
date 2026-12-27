//! Pre-teardown order. Zero starts the chain; response 0 rejects, 21 finishes.
//! The host reports whether the last reader supplied a bounded nonempty span.
pub fn step(version: u32, previous: u8, accepted: bool) -> u8 {
    if !accepted {
        return 0;
    }
    match (version, previous) {
        (187, 0..=20) => previous + 1,
        (_, 0) => 21,
        _ => 0,
    }
}

/// Index zero starts the graph. The native reader and its subsequent
/// buffer check share a failure edge. The laptop has no return-value edge.
pub fn event_prefix_plan() -> [u8; 25] {
    #[repr(u8)]
    enum Action {
        Done = 0,
        Ambience = 1,
        Attributes = 2,
        Color = 3,
        Create = 4,
        EventBuffer = 5,
        EventDiagnostic = 6,
        EventPosition = 7,
        EventProgress = 8,
        Events = 9,
        Laptop = 10,
        LaptopBuffer = 11,
        LaptopDiagnostic = 12,
        LaptopPosition = 13,
        LaptopProgress = 14,
        LaptopTiming = 15,
        ProfileBuffer = 16,
        ProfileDiagnostic = 17,
        ProfilePosition = 18,
        ProfileProgress = 19,
        Profiles = 20,
        TextDisplay = 21,
        Release = 22,
    }
    use Action::*;
    let path = [
        Done,
        Create,
        Color,
        Attributes,
        TextDisplay,
        EventProgress,
        Events,
        EventBuffer,
        EventPosition,
        Ambience,
        LaptopProgress,
        Laptop,
        LaptopBuffer,
        LaptopPosition,
        LaptopTiming,
        ProfileProgress,
        Profiles,
        ProfileBuffer,
        ProfilePosition,
        Done,
    ]
    .map(|action| action as u8);
    let mut next = [0; 25];
    for pair in path.windows(2) {
        next[pair[0] as usize] = pair[1];
    }
    for (failure, message) in [
        (22, EventDiagnostic),
        (23, LaptopDiagnostic),
        (24, ProfileDiagnostic),
    ] {
        let diagnostic = message as u8;
        next[failure] = diagnostic;
        next[diagnostic as usize] = Release as u8;
    }
    next
}

#[test]
fn event_prefix_plan_matches_original_edges() {
    assert_eq!(
        event_prefix_plan(),
        [
            4, 14, 21, 2, 3, 7, 22, 1, 9, 5, 11, 13, 22, 15, 10, 19, 18, 22, 0, 20, 16, 8, 6, 12,
            17
        ]
    );
}

/// Four bits per edge, indexed by the completed action or failure event.
/// Slot zero starts the graph; reaching Done or Release ends it.
pub fn tactical_clock_plan() -> u64 {
    #[repr(u8)]
    enum Action {
        Done = 0,
        Clock = 1,
        ClockBuffer = 2,
        ClockDiagnostic = 3,
        ClockPosition = 4,
        Enter = 5,
        LoadingFlag = 6,
        Screen = 7,
        Tactical = 8,
        TacticalBuffer = 9,
        TacticalDiagnostic = 10,
        TacticalPosition = 11,
        TacticalTiming = 12,
        Release = 13,
    }
    use Action::*;
    let edges = [
        (0, Screen),
        (Screen as u8, Tactical),
        (Tactical as u8, TacticalBuffer),
        (TacticalBuffer as u8, TacticalPosition),
        (TacticalPosition as u8, TacticalTiming),
        (TacticalTiming as u8, LoadingFlag),
        (LoadingFlag as u8, Clock),
        (Clock as u8, ClockBuffer),
        (ClockBuffer as u8, ClockPosition),
        (ClockPosition as u8, Enter),
        (Enter as u8, Done),
        (13, TacticalDiagnostic), // reader returned false or its buffer failed
        (14, ClockDiagnostic),    // only the buffer matters for the clock
        (15, Release),            // world entry failed
        (TacticalDiagnostic as u8, Release),
        (ClockDiagnostic as u8, Release),
    ];
    edges.into_iter().fold(0, |plan, (event, next)| {
        plan | ((next as u64) << (4 * event))
    })
}

#[test]
fn tactical_clock_plan_matches_original_edges() {
    assert_eq!(tactical_clock_plan(), 0xd3a6_cdb9_8105_d427);
}

/// Low half: old inventory. High half: new inventory. Each half is read
/// least significant nibble first, after the map has chosen the live mode.
pub fn inventory_init_plan() -> u32 {
    #[repr(u8)]
    enum Action {
        InventoryNew = 1,
        InventoryOld = 2,
        InvPanelNew = 3,
        InvPanelOld = 4,
        SystemNew = 5,
        SystemOld = 6,
        SmPanelNew = 7,
        SmPanelOld = 8,
    }
    use Action::*;
    [
        [InventoryOld, SystemOld, SmPanelOld, InvPanelOld],
        [InventoryNew, SystemNew, SmPanelNew, InvPanelNew],
    ]
    .into_iter()
    .flatten()
    .rev()
    .fold(0, |plan, action| (plan << 4) | action as u32)
}

#[test]
fn inventory_init_plan_matches_both_original_paths() {
    assert_eq!(inventory_init_plan(), 0x3751_4862);
}

/// Stable four-bit opcodes, least significant first. Both queue visits have
/// distinct roles; only the first carries the optional UB hook.
pub fn teardown_plan() -> u64 {
    #[repr(u8)]
    enum Action {
        ClearCallback = 0,
        ClockAndMapTest = 1,
        DisableFastForward = 2,
        EmptyFinal = 3,
        EmptyInitialAndJerry = 4,
        FreeMessages = 5,
        InitTactical = 6,
        MarkLoading = 7,
        PreventTransition = 8,
        SetSlotAndFilePosition = 9,
        ShutdownQuotes = 10,
        ShutdownStrategy = 11,
        StopSpeech = 12,
        TrashSoldiers = 13,
        TrashWorld = 14,
        ZeroSurfaces = 15,
    }
    use Action::*;
    [
        TrashSoldiers,
        EmptyInitialAndJerry,
        StopSpeech,
        ZeroSurfaces,
        ShutdownQuotes,
        DisableFastForward,
        ClockAndMapTest,
        PreventTransition,
        ClearCallback,
        SetSlotAndFilePosition,
        MarkLoading,
        TrashWorld,
        ShutdownStrategy,
        FreeMessages,
        InitTactical,
        EmptyFinal,
    ]
    .into_iter()
    .rev()
    .fold(0, |plan, action| (plan << 4) | action as u64)
}

#[test]
fn teardown_plan_matches_original_visits() {
    assert_eq!(teardown_plan(), 0x365b_e790_812a_fc4d);
}

/// Freeze the late reader before teardown. A selected snapshot also owns
/// absence; an oversized companion was never selected and stays on disk.
pub fn pool_route(selected: u8) -> u8 {
    match selected {
        0 => 1, // file
        1 => 2, // snapshot
        _ => 0,
    }
}

#[test]
fn pool_route_requires_a_selection_bit() {
    assert_eq!(pool_route(0), 1);
    assert_eq!(pool_route(1), 2);
    for selected in 2..=255 {
        assert_eq!(pool_route(selected), 0);
    }
}

/// The initial view stays fixed even when the chain consumes bytes.
/// Request the chain, then early pool selection, then release teardown.
pub fn handoff(total: u64, initial: u64, previous: u8, accepted: u8) -> u8 {
    match (previous, accepted) {
        (0..=2, 1) if initial <= total => previous + 1,
        _ => 0,
    }
}

#[test]
fn handoff_bounds_and_failures() {
    for previous in 0..=u8::MAX {
        for accepted in [0, 1, 2, 255] {
            let expected = match (previous, accepted) {
                (0, 1) => 1,
                (1, 1) => 2,
                (2, 1) => 3,
                _ => 0,
            };
            assert_eq!(handoff(0, 0, previous, accepted), expected);
            assert_eq!(handoff(u64::MAX, 1, previous, accepted), expected);
            assert_eq!(handoff(1, u64::MAX, previous, accepted), 0);
        }
    }
}

/// Before the chain: count, event extent, optional missions, laptop, profiles.
/// Zero starts or rejects; six passes the residual view to the chain.
pub fn prefix(version: u32, previous: u8, accepted: bool) -> u8 {
    if !accepted {
        return 0;
    }
    match (version, previous) {
        (_, 0 | 1 | 4 | 5) | (187, 2 | 3) => previous + 1,
        (_, 2) => 4,
        _ => 0,
    }
}

/// Only an admitted slot can confirm a candidate; rejection has no slot ID.
pub fn confirm_load_slot(id: i32, occupied: u8, candidate: u32) -> bool {
    super::load_slot(id, occupied != 0).is_some_and(|slot| u32::from(slot) == candidate)
}

/// After open: request capacity, allocate, read, then release for publication.
/// The host reports the checked capacity, allocation success and checked
/// signed length (as u32 bits). Zero as a response always stops the load.
pub fn input_flow(previous: u32, value: u32) -> u32 {
    match (previous, value) {
        (0, 0) => 1,
        (1, 1..=0x8000_0000) => 2,
        (2, 1) => 3,
        (3, 0..=0x7fff_ffff) => 4,
        _ => 0,
    }
}

/// Read header, prepare once, optionally read front options. The source is
/// already classified by PrepareSaveOptions. Keep the final commit mode.
pub fn header_flow(previous: u32, value: u32) -> u32 {
    match (previous, value) {
        (0, 0) => 1,
        (1, 1) => 2,
        (2, 2) => 3,
        (2, 0 | 1) => 4, // Inventory and attachment only.
        (3, 1) => 5,     // Full options and advanced cursor.
        _ => 0,
    }
}

/// Gate before the event prefix. Start with the inventory byte, then report
/// the preflight status, bounded span, complete fields and team plan status.
/// 0 rejects, 5..=9 and MAX report team errors, 16 reports a version error.
pub fn gate(previous: u32, value: u32) -> u32 {
    match (previous, value) {
        (0, 1) => 10,       // Validate with NIV profile lookup.
        (0, 0..=255) => 11, // Validate without lookup.
        (10 | 11, 0) => 12, // Bound the fixed span.
        (10 | 11, 4) => 16,
        (12, 1) => 13, // Read both tactical fields.
        (13, 1) => 14, // Plan teams.
        (14, 0) => 15, // Continue at the event count.
        (14, 1..=5) => 4 + value,
        (14, _) => u32::MAX,
        _ => 0,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn confirm_load_slot_boundaries() {
        for byte in 0..=u8::MAX {
            for id in 0..=247 {
                assert_eq!(confirm_load_slot(id, byte, id as u32), byte != 0);
                assert!(!confirm_load_slot(id, byte, id as u32 + 256));
            }
            assert!(confirm_load_slot(248, byte, 248));
            for id in [i32::MIN, -1, 249, 256, 504, i32::MAX] {
                assert!(!confirm_load_slot(id, byte, id as u32));
                assert!(!confirm_load_slot(id, byte, u32::MAX));
            }
        }
    }

    #[test]
    fn input_flow_boundaries() {
        for value in [0, 1, 2, 0x7fff_ffff, 0x8000_0000, 0x8000_0001, u32::MAX] {
            assert_eq!(input_flow(0, value), u32::from(value == 0));
            assert_eq!(
                input_flow(1, value),
                2 * u32::from(value.wrapping_sub(1) <= i32::MAX as u32)
            );
            assert_eq!(input_flow(2, value), 3 * u32::from(value == 1));
            assert_eq!(
                input_flow(3, value),
                4 * u32::from(value <= i32::MAX as u32)
            );
            assert_eq!(input_flow(4, value), 0);
        }
    }

    #[test]
    fn header_flow_sources_and_failures() {
        for (previous, row) in [
            [1, 0, 0, 0],
            [0, 2, 0, 0],
            [4, 4, 3, 0],
            [0, 5, 0, 0],
            [0; 4],
            [0; 4],
        ]
        .into_iter()
        .enumerate()
        {
            for (value, expected) in row.into_iter().enumerate() {
                assert_eq!(header_flow(previous as u32, value as u32), expected);
            }
            assert_eq!(header_flow(previous as u32, u32::MAX), 0);
        }
        assert_eq!(header_flow(u32::MAX, 1), 0);
    }

    #[test]
    fn preflight_gate_boundaries() {
        for inventory in 0..=255 {
            assert_eq!(gate(0, inventory), if inventory == 1 { 10 } else { 11 });
        }
        for value in (0..=256).chain([u32::MAX]) {
            for previous in [10, 11] {
                let expected = [12, 0, 0, 0, 16].get(value as usize).copied().unwrap_or(0);
                assert_eq!(gate(previous, value), expected);
            }
            assert_eq!(gate(12, value), if value == 1 { 13 } else { 0 });
            assert_eq!(gate(13, value), if value == 1 { 14 } else { 0 });
            let team = [15, 5, 6, 7, 8, 9]
                .get(value as usize)
                .copied()
                .unwrap_or(u32::MAX);
            assert_eq!(gate(14, value), team);
            for invalid in [1, 5, 9, 15, 16, u32::MAX] {
                assert_eq!(gate(invalid, value), 0);
            }
        }
    }

    #[test]
    fn preflight_prefix_order_and_rejection() {
        for version in [0, 186, 187, 188, u32::MAX] {
            let steps = if version == 187 {
                [1, 2, 3, 4, 5, 6]
            } else {
                [1, 2, 4, 0, 5, 6]
            };
            for previous in 0..=u8::MAX {
                assert_eq!(prefix(version, previous, false), 0);
                let expected = steps.get(usize::from(previous)).copied().unwrap_or(0);
                assert_eq!(prefix(version, previous, true), expected);
            }
        }
    }

    #[test]
    fn preflight_chain_stops_at_first_rejection() {
        for version in [0, 186, 187, 188, u32::MAX] {
            for previous in 0..=u8::MAX {
                assert_eq!(step(version, previous, false), 0);
                let expected = if version == 187 && previous <= 20 {
                    previous + 1
                } else if previous == 0 {
                    21
                } else {
                    0
                };
                assert_eq!(step(version, previous, true), expected);
            }
        }
    }
}
