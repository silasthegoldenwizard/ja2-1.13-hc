use ja2_core::save::preflight::{self, FailureMessage, Rejection};

pub const JA2_SAVE_TACTICAL_TEAM_COUNT: usize = 5;

#[repr(C)]
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Ja2SaveTacticalTeams {
    pub first: [u16; JA2_SAVE_TACTICAL_TEAM_COUNT],
    pub last: [u16; JA2_SAVE_TACTICAL_TEAM_COUNT],
    pub maximum: [u32; JA2_SAVE_TACTICAL_TEAM_COUNT],
    pub total_soldiers: u16,
    pub networked: u8,
    pub reserved: u8,
}

#[repr(C)]
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Ja2SaveTacticalTeamPlan {
    pub status: u32,
    pub last: [u16; JA2_SAVE_TACTICAL_TEAM_COUNT],
    pub reserved: [u8; 2],
}

#[no_mangle]
pub extern "C" fn ja2_save_load_preflight(
    inventory: u8,
    attachment: u8,
    squad: u8,
    version: u32,
    resolution: i32,
    profile_available: u8,
    cheat_enabled: u8,
) -> u32 {
    match preflight::validate(
        inventory,
        attachment,
        squad,
        version,
        resolution,
        profile_available == 1,
        cheat_enabled == 1,
    ) {
        Ok(()) => 0,
        Err(Rejection::Inventory) => 1,
        Err(Rejection::Attachment) => 2,
        Err(Rejection::Squad) => 3,
        Err(Rejection::Version) => 4,
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_retry_schedules(
    has_header: u8,
    version: u32,
    previous: u32,
    retrying: u8,
) -> u32 {
    u32::from(preflight::retry_schedules(
        (has_header != 0).then_some(version),
        previous,
        retrying != 0,
    ))
}

#[repr(C)]
pub struct Ja2SaveFailureRoute {
    pub resume: u32,
    pub source: u32,
}

#[no_mangle]
pub extern "C" fn ja2_save_failure_route(
    preserved: u8,
    options: u8,
    from_game: u8,
    force_generic: u8,
) -> Ja2SaveFailureRoute {
    let route = preflight::failure_route(
        preserved != 0,
        options != 0,
        from_game != 0,
        force_generic != 0,
    );
    Ja2SaveFailureRoute {
        resume: u32::from(route.resume),
        source: match route.source {
            preflight::MessageSource::Generic => 0,
            preflight::MessageSource::Current => 1,
            preflight::MessageSource::Candidate => 2,
        },
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_load_failure_message(
    inventory: u8,
    squad: u8,
    resolution: i32,
    profile_available: u8,
) -> u32 {
    match preflight::failure_message(inventory, squad, resolution, profile_available == 1) {
        FailureMessage::Generic => 0,
        FailureMessage::InventoryResolution => 1,
        FailureMessage::InventoryProfile => 2,
        FailureMessage::SquadResolution => 3,
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_tactical_teams(input: Ja2SaveTacticalTeams) -> Ja2SaveTacticalTeamPlan {
    let plan = preflight::tactical_teams(
        input.first,
        input.last,
        input.maximum,
        input.total_soldiers,
        input.networked == 1,
    );
    Ja2SaveTacticalTeamPlan {
        status: plan.rejection.map_or(0, |team| team as u32 + 1),
        last: plan.last,
        reserved: [0; 2],
    }
}

/// 0: force old inventory, 1: take both header fields, 2: read full options next.
#[no_mangle]
pub extern "C" fn ja2_save_option_source(version: u32) -> u32 {
    use preflight::OptionSource;
    match preflight::option_source(version) {
        OptionSource::OldInventory => 0,
        OptionSource::Header => 1,
        OptionSource::Front => 2,
    }
}

/// Positive physical prefix size for ValidateDataInBuffer, or zero on invalid sizes.
#[no_mangle]
pub extern "C" fn ja2_save_fixed_span(
    version: u32,
    status: usize,
    sector: usize,
    clock: usize,
) -> i32 {
    preflight::fixed_span(version, status, sector, clock).unwrap_or(0)
}

/// Zero denotes rejection; even an empty queue has a four-byte count.
#[no_mangle]
pub extern "C" fn ja2_save_event_span(available: usize, count: u32, width: usize) -> usize {
    preflight::event_span(available, count, width).unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::mem::{align_of, offset_of, size_of};

    #[test]
    fn options_source_uses_full_version() {
        let source: extern "C" fn(u32) -> u32 = ja2_save_option_source;
        assert_eq!(source(101), 0);
        assert_eq!(source(102), 1);
        assert_eq!(source(119), 1);
        assert_eq!(source(120), 2);
        assert_eq!(source(65_536), 2);
    }

    #[test]
    fn tactical_clock_length_fits_the_signed_reader() {
        let span: extern "C" fn(u32, usize, usize, usize) -> i32 = ja2_save_fixed_span;
        assert_eq!(span(109, 756, 5, 62), 819);
        assert_eq!(span(110, 756, 5, 62), 823);
        assert_eq!(span(110, i32::MAX as usize, 5, 62), 0);
    }

    #[test]
    fn strategic_events_return_total_or_zero() {
        let span: extern "C" fn(usize, u32, usize) -> usize = ja2_save_event_span;
        assert_eq!(span(4, 0, 32), 4);
        assert_eq!(span(35, 1, 32), 0);
        assert_eq!(span(36, 1, 32), 36);
        assert_eq!(span(usize::MAX, u32::MAX, usize::MAX), 0);
    }

    #[test]
    fn failure_abi_treats_flags_as_nonzero_and_preserves_full_versions() {
        let retry: extern "C" fn(u8, u32, u32, u8) -> u32 = ja2_save_retry_schedules;
        let route: extern "C" fn(u8, u8, u8, u8) -> Ja2SaveFailureRoute = ja2_save_failure_route;
        assert_eq!(retry(255, 0x1005e, 0, 0), 0);
        assert_eq!(retry(0, 95, 94, 0), 1);
        assert_eq!(retry(255, 0, 0, 2), 0);
        assert_eq!(std::mem::size_of::<Ja2SaveFailureRoute>(), 8);
        for (force, source) in [(0, 2), (255, 0)] {
            let rc = route(2, 7, 255, force);
            assert_eq!((rc.resume, rc.source), (1, source));
        }
        assert_eq!(route(0, 1, 1, 0).source, 1);
    }

    #[test]
    fn abi_rejection_and_message_codes() {
        let validate: extern "C" fn(u8, u8, u8, u32, i32, u8, u8) -> u32 = ja2_save_load_preflight;
        let message: extern "C" fn(u8, u8, i32, u8) -> u32 = ja2_save_load_failure_message;

        assert_eq!(validate(0, 0, 6, 120, 5, 1, 0), 0);
        assert_eq!(validate(1, 0, 6, 120, 5, 0, 0), 1);
        assert_eq!(validate(0, 1, 6, 120, 5, 1, 0), 2);
        assert_eq!(validate(0, 0, 8, 120, 1, 1, 0), 3);
        assert_eq!(validate(0, 0, 6, 64, 5, 1, 0), 4);
        assert_eq!(validate(0, 0, 6, 64, 5, 1, 1), 0);
        assert_eq!(validate(0, 0, 6, 64, 5, 1, 2), 4);
        assert_eq!(validate(1, 0, 6, 120, 5, 2, 0), 1);

        assert_eq!(message(0, 6, 5, 1), 0);
        assert_eq!(message(1, 6, 0, 0), 1);
        assert_eq!(message(1, 6, 5, 0), 2);
        assert_eq!(message(0, 8, 1, 1), 3);
        assert_eq!(message(0, 8, 1, 2), 3);
    }

    #[test]
    fn tactical_team_abi_layout_and_results() {
        assert_eq!(
            JA2_SAVE_TACTICAL_TEAM_COUNT,
            ja2_core::save::preflight::TACTICAL_TEAM_COUNT
        );
        assert_eq!(
            (
                size_of::<Ja2SaveTacticalTeams>(),
                align_of::<Ja2SaveTacticalTeams>()
            ),
            (44, 4)
        );
        assert_eq!(offset_of!(Ja2SaveTacticalTeams, first), 0);
        assert_eq!(offset_of!(Ja2SaveTacticalTeams, last), 10);
        assert_eq!(offset_of!(Ja2SaveTacticalTeams, maximum), 20);
        assert_eq!(offset_of!(Ja2SaveTacticalTeams, total_soldiers), 40);
        assert_eq!(offset_of!(Ja2SaveTacticalTeams, networked), 42);
        assert_eq!(offset_of!(Ja2SaveTacticalTeams, reserved), 43);
        assert_eq!(
            (
                size_of::<Ja2SaveTacticalTeamPlan>(),
                align_of::<Ja2SaveTacticalTeamPlan>()
            ),
            (16, 4)
        );
        assert_eq!(offset_of!(Ja2SaveTacticalTeamPlan, status), 0);
        assert_eq!(offset_of!(Ja2SaveTacticalTeamPlan, last), 4);
        assert_eq!(offset_of!(Ja2SaveTacticalTeamPlan, reserved), 14);

        let call: extern "C" fn(Ja2SaveTacticalTeams) -> Ja2SaveTacticalTeamPlan =
            ja2_save_tactical_teams;
        let input = Ja2SaveTacticalTeams {
            first: [0, 20, 40, 60, 80],
            last: [4, 24, 44, 64, 84],
            maximum: [8, 6, 5, 5, 5],
            total_soldiers: 1284,
            networked: 0,
            reserved: 0,
        };
        assert_eq!(
            call(input),
            Ja2SaveTacticalTeamPlan {
                status: 0,
                last: [7, 25, 44, 64, 84],
                reserved: [0; 2],
            }
        );
        assert_eq!(
            call(Ja2SaveTacticalTeams {
                maximum: [4; 5],
                ..input
            })
            .status,
            1
        );
        assert_eq!(
            call(Ja2SaveTacticalTeams {
                networked: 1,
                reserved: u8::MAX,
                maximum: [0; 5],
                ..input
            }),
            Ja2SaveTacticalTeamPlan {
                status: 0,
                last: input.last,
                reserved: [0; 2],
            }
        );
    }
}
