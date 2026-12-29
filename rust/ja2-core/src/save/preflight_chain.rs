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

/// Source index, low and high byte of the length. The two BMP_RANDOM
/// sources follow the three unconditional sources in the native array.
pub fn writer_tables_plan() -> [u8; 15] {
    let mut pieces = [0; 15];
    let sources = [(0, 2040u16), (3, 4), (4, 1024), (1, 1300), (2, 16124)];
    for (piece, (index, length)) in pieces.chunks_exact_mut(3).zip(sources) {
        let [low, high] = length.to_le_bytes();
        piece.copy_from_slice(&[index, low, high]);
    }
    pieces
}

#[test]
fn writer_tables_native_spans() {
    let sizes = [255 * 8, 50 * 26, 16124, 4, 256 * 4];
    let plan = writer_tables_plan();
    for (piece, source) in plan.chunks_exact(3).zip([0, 3, 4, 1, 2]) {
        assert_eq!(piece[0], source);
        assert_eq!(
            u16::from_le_bytes([piece[1], piece[2]]),
            sizes[source as usize]
        );
    }
}

/// Triples: native source index and byte count (low, high). The three
/// callers consume four tactical, four watched and one meanwhile piece.
pub fn writer_fixed_plan() -> [u8; 27] {
    const WATCHED: u16 = 1284 * 3;
    // The historical writer takes a contiguous half of the i32 array.
    let lengths = [756, 2, 2, 1, WATCHED * 2, WATCHED, WATCHED, WATCHED, 136];
    let mut pieces = [0; 27];
    for (index, length) in lengths.into_iter().enumerate() {
        let [low, high] = length.to_le_bytes();
        pieces[index * 3..][..3].copy_from_slice(&[index as u8, low, high]);
    }
    pieces
}

#[test]
fn writer_fixed_native_spans() {
    let plan = writer_fixed_plan();
    let mut total = 0;
    let expected_lengths = [756, 2, 2, 1, 7704, 3852, 3852, 3852, 136];
    for (i, expected) in expected_lengths.iter().enumerate() {
        let piece = &plan[i * 3..];
        assert_eq!(piece[0] as usize, i);
        assert_eq!(u16::from_le_bytes([piece[1], piece[2]]), *expected);
        total += expected;
    }
    assert_eq!(total, 20157);
}

/// Header, marker, unchecked options, top message, tactical status, marker,
/// timing, clock and marker. Zero hands off to the strategic event writer.
/// Only header count, tactical status and clock have failure edges (10..=12).
pub fn writer_prefix_plan() -> [u8; 13] {
    [1, 2, 3, 4, 5, 6, 7, 8, 9, 0, 10, 11, 12]
}

#[test]
fn writer_prefix_stops_before_the_failed_writers_marker() {
    let plan = writer_prefix_plan();
    for (failed, error) in [(1, 10), (5, 11), (8, 12), (0, 0)] {
        let mut action = plan[0];
        for expected in 1..=9 {
            assert_eq!(action, expected);
            if action == failed {
                action = plan[error];
                break;
            }
            action = plan[action as usize];
        }
        assert_eq!(action as usize, error);
    }
}

/// Events through strategic map. Success leads to beta markers 10..=18;
/// markers for laptop, soldiers and strategy precede timing actions 19..=21.
/// Failure takes edge 21 + writer to its own error action.
pub fn writer_laptop_plan() -> [u8; 31] {
    let mut next = [0; 31];
    next[0] = 1;
    for writer in 1u8..=9 {
        let marker = writer + 9;
        next[writer as usize] = marker;
        next[marker as usize] = match writer {
            2 => 19,
            4 => 20,
            9 => 21,
            _ => writer + 1,
        };
        next[21 + writer as usize] = 21 + writer;
    }
    next[19] = 3;
    next[20] = 5;
    next
}

#[test]
fn writer_laptop_times_three_successes_after_their_markers() {
    let plan = writer_laptop_plan();
    for mask in 0u16..512 {
        let mut action = plan[0];
        for id in 1..=9 {
            assert_eq!(action, id);
            if mask & (1 << (id - 1)) != 0 {
                assert_eq!(plan[21 + id as usize], 21 + id);
                break;
            }
            let marker = plan[action as usize];
            assert_eq!(marker, 9 + id);
            action = plan[marker as usize];
            if let Some(timing) = [2, 4, 9].iter().position(|&writer| writer == id) {
                assert_eq!(action as usize, 19 + timing);
                action = plan[action as usize];
            }
        }
        if mask == 0 {
            assert_eq!(action, 0);
        }
    }
}

/// Writers 1..=9 lead to beta markers 10..=18 on success. Markers for
/// movement groups and map files precede timing actions 19 and 20.
/// A failed writer takes edge 20 + id to its own error action.
pub fn writer_quest_plan() -> [u8; 30] {
    let mut next = [0; 30];
    next[0] = 1;
    for writer in 1u8..=9 {
        let marker = writer + 9;
        next[writer as usize] = marker;
        next[marker as usize] = match writer {
            3 => 19,
            4 => 20,
            9 => 0,
            _ => writer + 1,
        };
        next[20 + writer as usize] = 20 + writer;
    }
    next[19] = 4;
    next[20] = 5;
    next
}

#[test]
fn writer_quest_times_groups_and_temp_files_after_their_markers() {
    let plan = writer_quest_plan();
    for mask in 0u16..512 {
        let mut action = plan[0];
        for id in 1..=9 {
            assert_eq!(action, id);
            if mask & (1 << (id - 1)) != 0 {
                assert_eq!(plan[20 + id as usize], 20 + id);
                break;
            }
            let marker = plan[action as usize];
            assert_eq!(marker, 9 + id);
            action = plan[marker as usize];
            if matches!(id, 3 | 4) {
                assert_eq!(action, 16 + id);
                action = plan[action as usize];
            }
        }
        if mask == 0 {
            assert_eq!(action, 0);
        }
    }
}

/// Edge 0 starts at the key table. Successful writers 1..=10 reach
/// beta markers 11..=20; failures follow edge 21 + id to their error.
/// Marker 20 precedes timing action 21, then zero enters the bullet section.
pub fn writer_militia_plan() -> [u8; 32] {
    let mut next = [0; 32];
    next[0] = 1;
    for writer in 1u8..=10 {
        let marker = writer + 10;
        next[writer as usize] = marker;
        next[marker as usize] = if writer == 10 { 21 } else { writer + 1 };
        next[21 + writer as usize] = 21 + writer;
    }
    next
}

#[test]
fn writer_militia_times_only_after_the_last_success_marker() {
    let plan = writer_militia_plan();
    for mask in 0u16..1024 {
        let mut action = plan[0];
        for id in 1..=10 {
            assert_eq!(action, id);
            if mask & (1 << (id - 1)) != 0 {
                assert_eq!(plan[21 + id as usize], 21 + id);
                break;
            }
            let marker = plan[action as usize];
            assert_eq!(marker, 10 + id);
            action = plan[marker as usize];
        }
        if mask == 0 {
            assert_eq!(action, 21);
            assert_eq!(plan[action as usize], 0);
        }
    }
}

/// Edge 0 starts at bullets. Each successful writer (1..=10) reaches
/// its beta position (11..=20); failure takes edge 20 + id to its error.
/// After the watched locations marker, zero transfers to the cursor.
pub fn writer_combat_plan() -> [u8; 31] {
    let mut next = [0; 31];
    next[0] = 1;
    for writer in 1u8..=10 {
        let position = writer + 10;
        next[writer as usize] = position;
        if writer < 10 {
            next[position as usize] = writer + 1;
        }
        next[20 + writer as usize] = 20 + writer;
    }
    next
}

#[test]
fn writer_combat_marks_every_success_and_stops_at_first_failure() {
    let plan = writer_combat_plan();
    for mask in 0u16..1024 {
        let mut action = plan[0];
        for id in 1..=10 {
            assert_eq!(action, id);
            if mask & (1 << (id - 1)) != 0 {
                assert_eq!(plan[20 + id as usize], 20 + id);
                break;
            }
            let marker = plan[action as usize];
            assert_eq!(marker, 10 + id);
            action = plan[marker as usize];
        }
        if mask == 0 {
            assert_eq!(action, 0);
        }
    }
}

/// Edge 0 starts at the item cursor. Writers 1..=10 follow their own
/// edge on success and edge 19 + id on failure. Actions 11..=19 mark
/// positions in beta builds, 20..=28 report errors. Zero leaves before UB.
pub fn writer_postal_plan() -> [u8; 30] {
    let mut next = [0; 30];
    next[0] = 1;
    for writer in 1u8..=9 {
        let position = writer + 10;
        next[writer as usize] = position;
        next[position as usize] = writer + 1;
        next[19 + writer as usize] = 19 + writer;
    }
    // Shipment list has no position marker and shares the mail order error.
    next[29] = next[28];
    next
}

#[test]
fn writer_postal_marks_only_the_first_nine_successes() {
    let plan = writer_postal_plan();
    for mask in 0u16..1024 {
        let mut action = plan[0];
        for id in 1..=10 {
            assert_eq!(action, id);
            if mask & (1 << (id - 1)) != 0 {
                assert_eq!(plan[19 + id as usize], (19 + id).min(28));
                break;
            }
            action = plan[id as usize];
            if id < 10 {
                assert_eq!(action, 10 + id);
                action = plan[action as usize];
            }
        }
        if mask == 0 {
            assert_eq!(action, 0);
        }
    }
}

/// Edge 0 starts the section. Actions 1..=9 write, 10..=12 mark positions
/// or time, 13..=19 report errors. A failed writer follows edge 12 + id.
pub fn writer_campaign_plan() -> [u8; 22] {
    let [profiles, lua, data, mail, towns, briefing, encyclopedia, stats, incident] =
        [1, 2, 3, 4, 5, 6, 7, 8, 9];
    let [profile_position, lua_position, lua_time] = [10, 11, 12];
    let [profile_error, lua_error, data_error, town_error, briefing_error, item_error, stats_error] =
        [13, 14, 15, 16, 17, 18, 19];
    [
        profiles,
        profile_position,
        lua_position,
        mail,
        towns,
        briefing,
        encyclopedia,
        stats,
        incident,
        0,
        lua,
        lua_time,
        data,
        profile_error,
        lua_error,
        data_error,
        data_error,
        town_error,
        briefing_error,
        item_error,
        stats_error,
        stats_error,
    ]
}

#[test]
fn campaign_stops_before_incident_on_stats_error() {
    let next = writer_campaign_plan();
    for mask in 0u16..512 {
        let mut action = next[0];
        for expected in [1, 10, 2, 11, 12, 3, 4, 5, 6, 7, 8, 9] {
            assert_eq!(action, expected);
            if expected <= 9 && mask & (1 << (expected - 1)) != 0 {
                assert_eq!(
                    next[12 + expected as usize],
                    [13, 14, 15, 15, 16, 17, 18, 19, 19][expected as usize - 1]
                );
                break;
            }
            action = next[action as usize];
        }
        if mask == 0 {
            assert_eq!(action, 0);
        }
    }
}

/// Edge 0 starts after campaign stats and the current incident. Writers 1..=5
/// follow their own edge on nonzero, or edge 5 + writer on zero. Actions
/// 6..=10 report the corresponding error and leave through FAILED_TO_SAVE.
pub fn writer_tail_plan() -> [u8; 11] {
    let [dialogue, pmc, asd, militia, rebel] = [1, 2, 3, 4, 5];
    let mut next = [0; 11];
    next[..6].copy_from_slice(&[dialogue, pmc, asd, militia, rebel, 0]);
    for writer in [dialogue, pmc, asd, militia, rebel] {
        next[5 + writer as usize] = 5 + writer;
    }
    next
}

#[test]
fn writer_tail_stops_at_first_zero() {
    let plan = writer_tail_plan();
    for mask in 0u8..32 {
        let mut action = plan[0];
        for id in 1..=5 {
            assert_eq!(action, id);
            if mask & (1 << (id - 1)) != 0 {
                assert_eq!(plan[5 + id as usize], 5 + id);
                break;
            }
            action = plan[id as usize];
        }
        if mask == 0 {
            assert_eq!(action, 0);
        }
    }
}

// Terminal actions return immediately and never follow a successor. Their
// slots carry the screen excluded from the respective pause operation.
const SAVE_LOAD_SCREEN: u8 = 17;

/// Enter at 0 after music or 11 after closing a failed save. Only success
/// clears the loading flag. Failure resumes only a pause taken by SaveGame.
pub fn save_return_plan() -> [u8; 25] {
    #[derive(Clone, Copy)]
    #[repr(u8)]
    enum Action {
        Success,
        ClearLoading,
        Resume,
        FinishMapTest,
        ValidateLinks,
        CheckSpace,
        Release,
        LogUpdate,
        LogTotal,
        StopLog,
        ReturnTrue,
        Failure,
        CheckPause,
        ResumeFailure,
        Message,
        FinishFailedMapTest,
        CheckFailedSpace,
        CheckLock,
        ReportLock,
        AssertVersion,
        ResetVersion,
        ReleaseFailure,
        ReturnFalse,
    }
    use Action::*;
    let mut next = [0; 25];
    for path in [
        &[
            Success,
            ClearLoading,
            Resume,
            FinishMapTest,
            ValidateLinks,
            CheckSpace,
            Release,
            LogUpdate,
            LogTotal,
            StopLog,
            ReturnTrue,
        ][..],
        &[
            Failure,
            CheckPause,
            ResumeFailure,
            Message,
            FinishFailedMapTest,
            CheckFailedSpace,
            CheckLock,
            ReportLock,
            AssertVersion,
            ResetVersion,
            ReleaseFailure,
            ReturnFalse,
        ][..],
    ] {
        for pair in path.windows(2) {
            next[pair[0] as usize] = pair[1] as u8;
        }
    }
    next[ReturnTrue as usize] = SAVE_LOAD_SCREEN;
    next[ReturnFalse as usize] = SAVE_LOAD_SCREEN;
    next[23] = Message as u8; // No pause taken.
    next[24] = AssertVersion as u8; // No beta lock to report.
    next
}

#[test]
fn save_return_plan_keeps_distinct_cleanup_paths() {
    assert_eq!(
        save_return_plan(),
        [
            1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 17, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 17, 14,
            19
        ]
    );
}

/// SaveGame only. A leader in transit ends the search without writing.
/// The second pass reads fresh team bounds and considers any active soldier.
pub fn header_sector_plan() -> [u8; 27] {
    #[repr(u8)]
    enum Action {
        Done,
        World,
        CopyWorld,
        Squad,
        Leader,
        Assignment,
        CopyLeader,
        StationaryStart,
        StationaryRange,
        StationaryLookup,
        StationaryActive,
        Transit,
        Moving,
        CopySoldier,
        StationaryNext,
        ActiveStart,
        ActiveRange,
        ActiveLookup,
        Active,
        ActiveNext,
    }
    use Action::*;
    [
        World,
        CopyWorld,
        Done,
        Leader,
        Assignment,
        CopyLeader,
        Done,
        StationaryRange,
        StationaryLookup,
        StationaryActive,
        Transit,
        Moving,
        CopySoldier,
        Done,
        StationaryRange,
        ActiveRange,
        ActiveLookup,
        Active,
        CopySoldier,
        ActiveRange,
        // Events 20..26: world absent, no leader, leader in transit,
        // first pass exhausted/skip, second pass exhausted/skip.
        Squad,
        StationaryStart,
        Done,
        ActiveStart,
        StationaryNext,
        CopyWorld,
        ActiveNext,
    ]
    .map(|action| action as u8)
}

#[test]
fn header_sector_plan_matches_original_passes() {
    assert_eq!(
        header_sector_plan(),
        [
            1, 2, 0, 4, 5, 6, 0, 8, 9, 10, 11, 12, 13, 0, 8, 16, 17, 18, 13, 16, 3, 7, 0, 15, 14,
            2, 19
        ]
    );
}

/// The slot is known before saving. Numbering and the caller's current
/// first character are observed later, after the preceding effects.
pub fn description_plan(id: i32) -> [u8; 9] {
    #[repr(u8)]
    enum Action {
        Done,
        Quick,
        Literal,
        Numbered,
        CopyHeader,
        CheckEmpty,
        FillCaller,
    }
    use Action::*;
    [
        if id == 0 { Quick } else { CheckEmpty },
        Literal,
        CopyHeader,
        CopyHeader,
        CheckEmpty,
        FillCaller,
        Done,
        // Events 7 and 8: consecutive beta saves and nonempty caller text.
        Numbered,
        Done,
    ]
    .map(|action| action as u8)
}

#[test]
fn description_plan_only_copies_quick_text_before_fallback() {
    assert_eq!(description_plan(0), [1, 2, 4, 4, 5, 6, 0, 3, 0]);
    for id in [i32::MIN, -256, -1, 1, 247, 248, 255, 256, i32::MAX] {
        assert_eq!(description_plan(id), [5, 2, 4, 4, 5, 6, 0, 3, 0]);
    }
}

/// Start at zero. Clock callbacks run even in multiplayer. Decide the world
/// branch after the sector callback; only three options are refreshed after RNG.
pub fn header_state_plan() -> [u8; 24] {
    #[repr(u8)]
    enum Action {
        Done,
        Day,
        Hour,
        Minute,
        Network,
        Client,
        Clients,
        Mercs,
        Options,
        Team,
        Balance,
        Screen,
        Sector,
        World,
        Loaded,
        LoadScreen,
        Unloaded,
        ClearScreen,
        Draw,
        Inventory,
        Attachment,
        Squad,
    }
    use Action::*;
    [
        Day,
        Hour,
        Minute,
        Network,
        Client,
        Clients,
        Mercs,
        Options,
        Team,
        Balance,
        Screen,
        Sector,
        World,
        Loaded,
        LoadScreen,
        Draw,
        ClearScreen,
        Draw,
        Inventory,
        Attachment,
        Squad,
        Done,
        // Events 22 and 23: local game and unloaded world.
        Options,
        Unloaded,
    ]
    .map(|action| action as u8)
}

#[test]
fn header_state_plan_matches_both_late_branches() {
    assert_eq!(
        header_state_plan(),
        [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 18, 17, 18, 19, 20, 21, 0, 8, 16]
    );
}

/// SaveGame takes a signed int. Its historical gate has no lower bound.
/// The pause state and screen are observed at their original call sites.
pub fn save_entry_plan(id: i32) -> [u8; 45] {
    #[derive(Clone, Copy)]
    #[repr(u8)]
    enum Action {
        Done = 0,
        Reject,
        Begin,
        Timing,
        ClearHeader,
        CheckPause,
        Pause,
        StartMapTest,
        Timed,
        EndTurn,
        Ordinary,
        Prepare,
        Render,
        Invalidate,
        DirtyQueue,
        EndFrame,
        Refresh,
        Remove,
        Screen,
        Game,
        Map,
        SaveLoad,
        Location,
        Position,
        SetFlag,
    }
    use Action::*;
    let popup = match id {
        1..=5 => Timed,
        248 => EndTurn,
        _ => Ordinary,
    };
    let mut next = [Location; 45];
    next[..26].copy_from_slice(&[
        if id > 255 || id == 247 { Reject } else { Begin },
        Done,
        Timing,
        ClearHeader,
        CheckPause,
        Pause,
        StartMapTest,
        popup,
        Prepare,
        Prepare,
        Prepare,
        Render,
        Invalidate,
        DirtyQueue,
        EndFrame,
        Refresh,
        Remove,
        Screen,
        Location,
        Location,
        Location,
        Location,
        Position,
        SetFlag,
        Done,
        // Event 25: already paused.
        StartMapTest,
    ]);
    // Events 26..44: screen after popup removal, with 18 as the catch-all.
    next[26 + 5] = Game;
    next[26 + 9] = Map;
    next[26 + SAVE_LOAD_SCREEN as usize] = SaveLoad;
    let mut plan = next.map(|action| action as u8);
    plan[Reject as usize] = SAVE_LOAD_SCREEN;
    plan
}

#[test]
fn save_entry_matches_signed_gate_and_late_screen() {
    for id in [
        i32::MIN,
        -1,
        0,
        1,
        2,
        3,
        4,
        5,
        6,
        246,
        247,
        248,
        249,
        255,
        256,
        i32::MAX,
    ] {
        let mut expected = [
            2, 17, 3, 4, 5, 6, 7, 10, 11, 11, 11, 12, 13, 14, 15, 16, 17, 18, 22, 22, 22, 22, 23,
            24, 0, 7, 22, 22, 22, 22, 22, 19, 22, 22, 22, 20, 22, 22, 22, 22, 22, 22, 22, 21, 22,
        ];
        if id == 247 || id >= 256 {
            expected[0] = 1;
        }
        if (1..=5).contains(&id) {
            expected[7] = 8;
        }
        if id == 248 {
            expected[7] = 9;
        }
        assert_eq!(save_entry_plan(id), expected);
    }
}

/// Start at zero, after final blocks released the input. The exit dialog
/// returns success immediately, without pool access or completion logging.
pub fn load_return_plan() -> [u8; 18] {
    #[repr(u8)]
    enum Action {
        Repairs = 1,
        World,
        Pilot,
        Resume,
        Team,
        Timing,
        Total,
        Stop,
        Debug,
        Success,
        Failure,
    }
    use Action::*;
    [
        Repairs, World, Pilot, Resume, Team, Timing, Total, Stop, Debug, Success,
        // Terminal actions have no successor.
        Success, Failure,
        // Events 12..17: failures in call order, then the exit dialog.
        Failure, Failure, Failure, Failure, Failure, Success,
    ]
    .map(|action| action as u8)
}

#[test]
fn load_return_plan_matches_original_edges() {
    assert_eq!(
        load_return_plan(),
        [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 11, 11, 11, 11, 11, 11, 10]
    );
}

/// Start at zero. Groups own cleanup, including the final successful release.
/// Delivery reports event 20 in builds without the two UB readers.
pub fn section_final_plan() -> [u8; 21] {
    #[repr(u8)]
    enum Action {
        Done = 0,
        Strategic,
        Delivery,
        SaveProgress,
        SaveInfo,
        SaveBuffer,
        SavePosition,
        TacticalProgress,
        TacticalInfo,
        TacticalBuffer,
        TacticalPosition,
        Campaign,
        Final,
        SaveDiagnostic,
        TacticalDiagnostic,
        Free,
        Reject,
    }
    use Action::*;
    [
        Strategic,
        Delivery,
        SaveProgress,
        SaveInfo,
        SaveBuffer,
        SavePosition,
        TacticalProgress,
        TacticalInfo,
        TacticalBuffer,
        TacticalPosition,
        Campaign,
        Final,
        Done,
        Free,
        Free,
        Reject,
        Done,
        // Events 17..20: group failure, UB buffer failures, no UB.
        Reject,
        SaveDiagnostic,
        TacticalDiagnostic,
        Campaign,
    ]
    .map(|action| action as u8)
}

#[test]
fn section_final_plan_matches_original_edges() {
    assert_eq!(
        section_final_plan(),
        [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 0, 15, 15, 16, 0, 16, 13, 14, 11]
    );
}

/// Index zero starts the graph. Quotes already releases the input on failure.
/// Smoke and dealer reads can fail before the buffer check.
pub fn key_mines_plan() -> [u8; 41] {
    #[repr(u8)]
    enum Action {
        Done = 0,
        KeyProgress,
        Keys,
        KeyBuffer,
        KeyPosition,
        Quotes,
        RandomProgress,
        Random,
        RandomBuffer,
        RandomPosition,
        SmokeProgress,
        Smoke,
        SmokeBuffer,
        SmokePosition,
        DealerProgress,
        Dealers,
        DealerBuffer,
        DealerPosition,
        GeneralProgress,
        General,
        GeneralBuffer,
        GeneralPosition,
        MineProgress,
        Mines,
        MineBuffer,
        MinePosition,
        KeyDiagnostic,
        RandomDiagnostic,
        SmokeDiagnostic,
        DealerDiagnostic,
        GeneralDiagnostic,
        MineDiagnostic,
        Free,
        Reject,
    }
    use Action::*;
    [
        KeyProgress,
        Keys,
        KeyBuffer,
        KeyPosition,
        Quotes,
        RandomProgress,
        Random,
        RandomBuffer,
        RandomPosition,
        SmokeProgress,
        Smoke,
        SmokeBuffer,
        SmokePosition,
        DealerProgress,
        Dealers,
        DealerBuffer,
        DealerPosition,
        GeneralProgress,
        General,
        GeneralBuffer,
        GeneralPosition,
        MineProgress,
        Mines,
        MineBuffer,
        MinePosition,
        Done,
        Free,
        Free,
        Free,
        Free,
        Free,
        Free,
        Reject,
        Done,
        // Failure events 34..40 in reader order.
        KeyDiagnostic,
        Reject,
        RandomDiagnostic,
        SmokeDiagnostic,
        DealerDiagnostic,
        GeneralDiagnostic,
        MineDiagnostic,
    ]
    .map(|action| action as u8)
}

#[test]
fn key_mines_plan_matches_original_edges() {
    assert_eq!(
        key_mines_plan(),
        [
            1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24,
            25, 0, 32, 32, 32, 32, 32, 32, 33, 0, 26, 33, 27, 28, 29, 30, 31
        ]
    );
}

/// Index zero starts the graph. Initialized Lua still checks the buffer,
/// but only loaded Lua has a file position to report.
pub fn quest_npc_plan() -> [u8; 35] {
    #[repr(u8)]
    enum Action {
        Done = 0,
        QuestProgress,
        Quests,
        QuestBuffer,
        QuestPosition,
        LuaProgress,
        Lua,
        LoadedBuffer,
        LuaPosition,
        OppProgress,
        OppList,
        OppBuffer,
        OppPosition,
        MessageProgress,
        Messages,
        MessageBuffer,
        MessagePosition,
        NpcProgress,
        Npcs,
        NpcBuffer,
        NpcPosition,
        QuestDiagnostic,
        LuaDiagnostic,
        OppDiagnostic,
        MessageDiagnostic,
        NpcDiagnostic,
        Free,
        Reject,
        InitializedBuffer,
    }
    use Action::*;
    [
        QuestProgress,
        Quests,
        QuestBuffer,
        QuestPosition,
        LuaProgress,
        Lua,
        LoadedBuffer,
        LuaPosition,
        OppProgress,
        OppList,
        OppBuffer,
        OppPosition,
        MessageProgress,
        Messages,
        MessageBuffer,
        MessagePosition,
        NpcProgress,
        Npcs,
        NpcBuffer,
        NpcPosition,
        Done,
        Free,
        Free,
        Free,
        Free,
        Free,
        Reject,
        Done,
        OppProgress,
        // Failure events 29..33, then Lua without a saved block.
        QuestDiagnostic,
        LuaDiagnostic,
        OppDiagnostic,
        MessageDiagnostic,
        NpcDiagnostic,
        InitializedBuffer,
    ]
    .map(|action| action as u8)
}

#[test]
fn quest_npc_plan_matches_original_edges() {
    assert_eq!(
        quest_npc_plan(),
        [
            1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 0, 26, 26, 26,
            26, 26, 27, 0, 9, 21, 22, 23, 24, 25, 28
        ]
    );
}

/// Index zero starts the graph. The three readers each share a failure
/// edge with their flag check. The maps transfer owns its failure cleanup.
pub fn group_maps_plan() -> [u8; 30] {
    #[repr(u8)]
    enum Action {
        Done = 0,
        CheckMaps,
        LuaMaps,
        StrategyTiming,
        UndergroundProgress,
        Underground,
        UndergroundBuffer,
        UndergroundPosition,
        Fortifications,
        SquadProgress,
        Squads,
        SquadBuffer,
        SquadPosition,
        GroupProgress,
        Groups,
        GroupBuffer,
        GroupPosition,
        ValidateGroups,
        GroupTiming,
        Maps,
        MapTiming,
        UndergroundDiagnostic,
        SquadDiagnostic,
        GroupDiagnostic,
        Free,
        Reject,
    }
    use Action::*;
    [
        CheckMaps,
        LuaMaps,
        StrategyTiming,
        UndergroundProgress,
        Underground,
        UndergroundBuffer,
        UndergroundPosition,
        Fortifications,
        SquadProgress,
        Squads,
        SquadBuffer,
        SquadPosition,
        GroupProgress,
        Groups,
        GroupBuffer,
        GroupPosition,
        ValidateGroups,
        GroupTiming,
        Maps,
        MapTiming,
        Done,
        Free,
        Free,
        Free,
        Reject,
        Done,
        // Failure events 26..29: underground, squads, groups, maps.
        UndergroundDiagnostic,
        SquadDiagnostic,
        GroupDiagnostic,
        Reject,
    ]
    .map(|action| action as u8)
}

#[test]
fn group_maps_plan_matches_original_edges() {
    assert_eq!(
        group_maps_plan(),
        [
            1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 0, 24, 24, 24,
            25, 0, 21, 22, 23, 25
        ]
    );
}

/// Index zero starts the graph. A failed transfer already released the input.
/// Soldier and mail readers can fail before the buffer flag is inspected.
pub fn soldier_mail_plan() -> [u8; 24] {
    #[repr(u8)]
    enum Action {
        Done = 0,
        SoldierProgress,
        Soldiers,
        SoldierBuffer,
        SoldierPosition,
        SoldierTiming,
        Transfers,
        MailProgress,
        Mail,
        MailBuffer,
        MailPosition,
        StrategyProgress,
        Strategy,
        StrategyBuffer,
        StrategyPosition,
        SoldierDiagnostic,
        MailDiagnostic,
        StrategyDiagnostic,
        Free,
        Reject,
    }
    use Action::*;
    [
        SoldierProgress,
        Soldiers,
        SoldierBuffer,
        SoldierPosition,
        SoldierTiming,
        Transfers,
        MailProgress,
        Mail,
        MailBuffer,
        MailPosition,
        StrategyProgress,
        Strategy,
        StrategyBuffer,
        StrategyPosition,
        Done,
        Free,
        Free,
        Free,
        Reject,
        Done,
        // Failure events 20..23: soldiers, transfers, mail, strategy.
        SoldierDiagnostic,
        Reject,
        MailDiagnostic,
        StrategyDiagnostic,
    ]
    .map(|action| action as u8)
}

#[test]
fn soldier_mail_plan_matches_original_edges() {
    assert_eq!(
        soldier_mail_plan(),
        [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 0, 18, 18, 18, 19, 0, 15, 19, 16, 17]
    );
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
