//! The fixed campaign tables preceding the statistics in a version 187 Linux save.

/// The early mail list is paired by position with this many version records.
pub(super) const EMAIL_VERSIONS: u32 = 4_000;

pub fn span_187(remaining: usize, briefing: bool) -> Option<usize> {
    let merc_lua_slots = 255 * 12 + 1_000 * 8 + 5;
    let versions_and_towns = EMAIL_VERSIONS as usize * 12 + 3 * 50;
    let missions = if briefing { 2 * 1_020 * 12 } else { 0 };
    let bytes = merc_lua_slots + versions_and_towns + missions + 16_001;
    (remaining >= bytes).then_some(bytes)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn optional_mission_tables() {
        for (enabled, end) in [(true, 99_696), (false, 75_216)] {
            for n in 0..end {
                assert_eq!(span_187(n, enabled), None);
            }
            for n in [end, end + 1, usize::MAX] {
                assert_eq!(span_187(n, enabled), Some(end));
            }
        }
    }
}
