#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Rejection {
    Inventory,
    Attachment,
    Squad,
    Version,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum FailureMessage {
    Generic,
    InventoryResolution,
    InventoryProfile,
    SquadResolution,
}

/// The old schedule workaround runs once, even when loading failed before the header.
pub fn retry_schedules(header: Option<u32>, previous_version: u32, retrying: bool) -> bool {
    !retrying && header.unwrap_or(previous_version) < 95
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum MessageSource {
    Generic,
    Current,
    Candidate,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct FailureRoute {
    pub resume: bool,
    pub source: MessageSource,
}

/// Determine the callback and which options, if any, to classify for the dialog.
pub fn failure_route(
    preserved: bool,
    options: bool,
    from_game: bool,
    force_generic: bool,
) -> FailureRoute {
    let resume = preserved && from_game;
    let source = if force_generic || (resume && !options) {
        MessageSource::Generic
    } else if preserved && options {
        MessageSource::Candidate
    } else {
        MessageSource::Current
    };
    FailureRoute { resume, source }
}

pub const TACTICAL_TEAM_COUNT: usize = 5;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct TacticalTeamPlan {
    pub rejection: Option<usize>,
    pub last: [u16; TACTICAL_TEAM_COUNT],
}

const INVENTORY_NEW: u8 = 1;
const ATTACHMENT_NEW: u8 = 1;
const RESOLUTION_640X480: i32 = 0;
const RESOLUTION_800X600: i32 = 2;
const RESOLUTION_1280X720: i32 = 4;

fn inventory_resolution_rejected(inventory: u8, resolution: i32) -> bool {
    inventory == INVENTORY_NEW && (RESOLUTION_640X480..RESOLUTION_800X600).contains(&resolution)
}

fn squad_resolution_rejected(squad: u8, resolution: i32) -> bool {
    (squad == 8 && resolution < RESOLUTION_800X600)
        || (squad == 10 && resolution < RESOLUTION_1280X720)
}

/// Location and extent of the options available immediately after the save header.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum OptionSource {
    OldInventory,
    Header,
    Front,
}

pub fn option_source(version: u32) -> OptionSource {
    match version {
        0..=101 => OptionSource::OldInventory,
        102..=119 => OptionSource::Header,
        _ => OptionSource::Front,
    }
}

/// Physical size from the tactical cursor through the end of the clock.
/// Before version 110 the field reader counted, but did not consume, four tail bytes.
pub fn fixed_span(version: u32, status: usize, sector: usize, clock: usize) -> Option<i32> {
    let status = if version < 110 {
        status.checked_sub(4)?
    } else {
        status
    };
    if status == 0 || sector == 0 || clock == 0 {
        return None;
    }
    let bytes = status.checked_add(sector)?.checked_add(clock)?;
    i32::try_from(bytes).ok()
}

/// Includes the count itself. The original loader still owns the cursor and list.
pub fn event_span(available: usize, count: u32, width: usize) -> Option<usize> {
    if width == 0 {
        return None;
    }
    let records = usize::try_from(count).ok()?.checked_mul(width)?;
    let span = std::mem::size_of::<u32>().checked_add(records)?;
    (span <= available).then_some(span)
}

pub fn validate(
    inventory: u8,
    attachment: u8,
    squad: u8,
    version: u32,
    resolution: i32,
    profile_available: bool,
    cheat_enabled: bool,
) -> Result<(), Rejection> {
    if inventory == INVENTORY_NEW {
        if !profile_available || inventory_resolution_rejected(inventory, resolution) {
            return Err(Rejection::Inventory);
        }
    } else if attachment == ATTACHMENT_NEW {
        return Err(Rejection::Attachment);
    }

    if squad_resolution_rejected(squad, resolution) {
        return Err(Rejection::Squad);
    }
    if version < 65 && !cheat_enabled {
        return Err(Rejection::Version);
    }
    Ok(())
}

pub fn failure_message(
    inventory: u8,
    squad: u8,
    resolution: i32,
    profile_available: bool,
) -> FailureMessage {
    if inventory_resolution_rejected(inventory, resolution) {
        FailureMessage::InventoryResolution
    } else if inventory == INVENTORY_NEW && !profile_available {
        FailureMessage::InventoryProfile
    } else if squad_resolution_rejected(squad, resolution) {
        FailureMessage::SquadResolution
    } else {
        FailureMessage::Generic
    }
}

fn legacy_soldier_id(value: u16, total_soldiers: u16) -> u16 {
    value.min(total_soldiers)
}

fn legacy_team_count(first: u16, last: u16, total_soldiers: u16) -> i32 {
    let difference = legacy_soldier_id(last.wrapping_sub(first), total_soldiers);
    i32::from(legacy_soldier_id(
        difference.wrapping_add(1),
        total_soldiers,
    ))
}

fn legacy_last(first: u16, maximum: u32, total_soldiers: u16) -> u16 {
    let sum = legacy_soldier_id(first.wrapping_add(maximum as u16), total_soldiers);
    legacy_soldier_id(sum.wrapping_sub(1), total_soldiers)
}

pub fn tactical_teams(
    first: [u16; TACTICAL_TEAM_COUNT],
    last: [u16; TACTICAL_TEAM_COUNT],
    maximum: [u32; TACTICAL_TEAM_COUNT],
    total_soldiers: u16,
    networked: bool,
) -> TacticalTeamPlan {
    if networked {
        return TacticalTeamPlan {
            rejection: None,
            last,
        };
    }

    let mut grow = false;
    for team in 0..TACTICAL_TEAM_COUNT {
        let count = legacy_team_count(first[team], last[team], total_soldiers);
        let configured = maximum[team] as i32;
        if team != 0 && count < configured {
            grow = true;
        } else if count > configured {
            return TacticalTeamPlan {
                rejection: Some(team),
                last,
            };
        }
    }

    TacticalTeamPlan {
        rejection: None,
        last: if grow {
            std::array::from_fn(|team| legacy_last(first[team], maximum[team], total_soldiers))
        } else {
            last
        },
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn schedules_use_the_last_version_only_without_a_header() {
        assert!(retry_schedules(Some(94), 95, false));
        assert!(!retry_schedules(Some(95), 94, false));
        assert!(retry_schedules(None, 0, false));
        assert!(!retry_schedules(None, 95, false));
        assert!(!retry_schedules(Some(0), 0, true));
    }

    #[test]
    fn a_retry_failure_keeps_the_callback_but_suppresses_classification() {
        use MessageSource::{Candidate, Current, Generic};
        for (kept, options, game, force, resume, source) in [
            (true, true, true, true, true, Generic),
            (true, false, true, false, true, Generic),
            (true, true, false, false, false, Candidate),
            (true, false, false, false, false, Current),
            (false, true, true, false, false, Current),
        ] {
            assert_eq!(
                failure_route(kept, options, game, force),
                FailureRoute { resume, source }
            );
        }
    }

    #[test]
    fn option_location_and_inventory_change_at_different_versions() {
        for version in [0, 64, 65, 101] {
            assert_eq!(option_source(version), OptionSource::OldInventory);
        }
        for version in 102..120 {
            assert_eq!(option_source(version), OptionSource::Header);
        }
        for version in [120, 187, 256, 65_536, 65_638, u32::MAX] {
            assert_eq!(option_source(version), OptionSource::Front);
        }
    }

    #[test]
    fn physical_tactical_tail_and_clock_share_one_checked_span() {
        for version in [0, 64, 109, 110, 120, 187, 65_536, u32::MAX] {
            let expected = if version <= 109 { 819 } else { 823 };
            assert_eq!(fixed_span(version, 756, 5, 62), Some(expected));
            assert_eq!(fixed_span(version, 757, 8, 63), Some(expected + 5));
        }
        assert_eq!(fixed_span(109, 3, 5, 62), None);
        assert_eq!(fixed_span(109, 4, 5, 62), None);
        assert_eq!(fixed_span(110, 0, 5, 62), None);
        assert_eq!(fixed_span(110, 756, 0, 62), None);
        assert_eq!(fixed_span(110, 756, 5, 0), None);
        assert_eq!(fixed_span(109, usize::MAX, 5, 62), None);
        assert_eq!(fixed_span(110, usize::MAX - 5, 5, 62), None);
        let max = i32::MAX as usize;
        assert_eq!(fixed_span(109, max, 1, 3), Some(i32::MAX));
        assert_eq!(fixed_span(110, max, 1, 3), None);
    }

    #[test]
    fn event_span_includes_count_and_rejects_overflow() {
        assert_eq!(event_span(3, 0, 32), None);
        assert_eq!(event_span(4, 0, 32), Some(4));
        assert_eq!(event_span(4, 0, 0), None);
        for width in [1, 3, 32, 127] {
            for count in [1, 2, 255, 65_536] {
                let size = 4 + count as usize * width;
                assert_eq!(event_span(size - 1, count, width), None);
                assert_eq!(event_span(size, count, width), Some(size));
                assert_eq!(event_span(size + 1, count, width), Some(size));
            }
        }
        assert_eq!(event_span(usize::MAX, 1, usize::MAX - 4), Some(usize::MAX));
        assert_eq!(event_span(usize::MAX, 1, usize::MAX - 3), None);
        assert_eq!(event_span(usize::MAX, 2, usize::MAX / 2 + 1), None);
    }

    fn reference(
        inventory: u8,
        attachment: u8,
        squad: u8,
        version: u32,
        resolution: i32,
        profile: bool,
        cheat: bool,
    ) -> Result<(), Rejection> {
        if inventory == 1 {
            if !profile || (0..2).contains(&resolution) {
                return Err(Rejection::Inventory);
            }
        } else if attachment == 1 {
            return Err(Rejection::Attachment);
        }
        if (squad == 8 && resolution < 2) || (squad == 10 && resolution < 4) {
            return Err(Rejection::Squad);
        }
        if version < 65 && !cheat {
            return Err(Rejection::Version);
        }
        Ok(())
    }

    #[test]
    fn validation_matches_original_matrix() {
        for inventory in [0, 1, 2, u8::MAX] {
            for attachment in [0, 1, 2, u8::MAX] {
                for squad in [0, 7, 8, 9, 10, 11, u8::MAX] {
                    for version in [0, 64, 65, 119, 120, u32::MAX] {
                        for resolution in [i32::MIN, -1, 0, 1, 2, 3, 4, 5, i32::MAX] {
                            for profile in [false, true] {
                                for cheat in [false, true] {
                                    assert_eq!(
                                        validate(
                                            inventory, attachment, squad, version, resolution,
                                            profile, cheat,
                                        ),
                                        reference(
                                            inventory, attachment, squad, version, resolution,
                                            profile, cheat,
                                        )
                                    );
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    #[test]
    fn message_priority_is_independent_of_rejection_priority() {
        assert_eq!(
            validate(0, 1, 8, 120, 0, true, true),
            Err(Rejection::Attachment)
        );
        assert_eq!(
            failure_message(0, 8, 0, true),
            FailureMessage::SquadResolution
        );

        assert_eq!(
            validate(1, 0, 10, 120, 0, false, true),
            Err(Rejection::Inventory)
        );
        assert_eq!(
            failure_message(1, 10, 0, false),
            FailureMessage::InventoryResolution
        );
        assert_eq!(
            failure_message(1, 10, 4, false),
            FailureMessage::InventoryProfile
        );
    }

    #[test]
    fn exact_boundaries_and_flags() {
        assert_eq!(validate(1, 0, 6, 65, -1, true, false), Ok(()));
        assert_eq!(
            validate(1, 0, 6, 65, 0, true, false),
            Err(Rejection::Inventory)
        );
        assert_eq!(
            validate(1, 0, 6, 65, 1, true, false),
            Err(Rejection::Inventory)
        );
        assert_eq!(validate(1, 0, 6, 65, 2, true, false), Ok(()));
        assert_eq!(validate(0, 0, 8, 65, 1, true, false), Err(Rejection::Squad));
        assert_eq!(validate(0, 0, 8, 65, 2, true, false), Ok(()));
        assert_eq!(
            validate(0, 0, 10, 65, 3, true, false),
            Err(Rejection::Squad)
        );
        assert_eq!(validate(0, 0, 10, 65, 4, true, false), Ok(()));
        assert_eq!(
            validate(0, 0, 6, 64, 4, true, false),
            Err(Rejection::Version)
        );
        assert_eq!(validate(0, 0, 6, 64, 4, true, true), Ok(()));
    }

    #[test]
    fn tactical_team_rules_keep_original_order_and_player_exception() {
        let first = [0, 20, 40, 60, 80];
        let last = [4, 24, 44, 64, 84];

        assert_eq!(
            tactical_teams(first, last, [8, 5, 5, 5, 5], 1284, false),
            TacticalTeamPlan {
                rejection: None,
                last,
            }
        );
        assert_eq!(
            tactical_teams(first, last, [8, 6, 5, 5, 5], 1284, false),
            TacticalTeamPlan {
                rejection: None,
                last: [7, 25, 44, 64, 84],
            }
        );
        assert_eq!(
            tactical_teams(first, last, [4, 4, 4, 4, 4], 1284, false),
            TacticalTeamPlan {
                rejection: Some(0),
                last,
            }
        );
        assert_eq!(
            tactical_teams(first, last, [5, 6, 4, 4, 4], 1284, false),
            TacticalTeamPlan {
                rejection: Some(2),
                last,
            }
        );
    }

    #[test]
    fn tactical_network_and_legacy_integer_edges_match_the_wire_rules() {
        let first = [0, 20, 40, 60, u16::MAX];
        let last = [4, 24, 44, 64, 0];
        let maximum = [0, u32::MAX, 0x1_0001, 5, 5];
        assert_eq!(
            tactical_teams(first, last, maximum, 1284, true),
            TacticalTeamPlan {
                rejection: None,
                last,
            }
        );
        assert_eq!(
            tactical_teams(first, last, maximum, 1284, false).rejection,
            Some(0)
        );

        assert_eq!(legacy_team_count(10, 9, 1284), 1284);
        assert_eq!(legacy_team_count(0, u16::MAX, 1284), 1284);
        assert_eq!(legacy_last(20, 6, 1284), 25);
        assert_eq!(legacy_last(1280, 20, 1284), 1283);
        assert_eq!(legacy_last(0, 0, 1284), 1284);
        assert_eq!(legacy_last(u16::MAX, 2, 1284), 0);
    }
}
