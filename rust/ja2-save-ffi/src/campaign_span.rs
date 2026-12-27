use ja2_core::save;

/// Extent before campaign statistics, or zero. The briefing flag describes
/// the reader build, not a byte in the save.
fn campaign_extent_187(remaining: usize, briefing: u8) -> usize {
    if briefing > 1 {
        return 0;
    }
    save::campaign_span::span_187(remaining, briefing != 0).unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reader_configuration() {
        for (flag, expected) in [(0, 75216), (1, 99696), (2, 0), (255, 0)] {
            assert_eq!(ja2_save_campaign_span_187(99696, flag), expected);
        }
    }
}

/// Compatibility extent ABI.
#[no_mangle]
pub extern "C" fn ja2_save_campaign_span_187(remaining: usize, briefing: u8) -> usize {
    // SAFETY: the synchronous borrowed input contract is forwarded unchanged.
    campaign_extent_187(remaining, briefing)
}

/// Redundant extent from the existing parser, computed exactly once.
#[no_mangle]
pub extern "C" fn ja2_save_campaign_prefix_checked_187(
    remaining: usize,
    briefing: u8,
) -> crate::object_prefix::Ja2SaveObjectPrefix187 {
    // SAFETY: the synchronous borrowed input contract is forwarded unchanged.
    crate::object_prefix::Ja2SaveObjectPrefix187::new(campaign_extent_187(remaining, briefing))
}

#[cfg(test)]
#[test]
fn checked_configurations_and_large_size_t() {
    for (flag, size) in [(0, 75216), (1, 99696)] {
        for remaining in [0, size - 1, size, size + 1, usize::MAX] {
            let expected = if remaining >= size { size } else { 0 };
            assert_eq!(ja2_save_campaign_span_187(remaining, flag), expected);
            assert_eq!(
                ja2_save_campaign_prefix_checked_187(remaining, flag),
                crate::object_prefix::Ja2SaveObjectPrefix187::new(expected)
            );
        }
    }
    for flag in [2, 255] {
        assert_eq!(
            ja2_save_campaign_prefix_checked_187(usize::MAX, flag),
            crate::object_prefix::Ja2SaveObjectPrefix187::new(0)
        );
    }
}
