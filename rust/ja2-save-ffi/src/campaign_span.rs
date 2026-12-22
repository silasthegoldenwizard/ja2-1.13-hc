use ja2_core::save;

/// Extent before campaign statistics, or zero. The briefing flag describes
/// the reader build, not a byte in the save.
#[no_mangle]
pub extern "C" fn ja2_save_campaign_span_187(remaining: usize, briefing: u8) -> usize {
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
