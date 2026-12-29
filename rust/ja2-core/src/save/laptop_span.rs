//! Length of the legacy laptop record immediately before the first profile.
//! No addresses or saved pointers. Sizes come from the native layout.
#![forbid(unsafe_code)]

pub struct Attachment {
    pub width: usize,
    pub used: u8,
    pub count: u8,
}

impl Attachment {
    pub(super) fn bytes(self) -> Option<usize> {
        if self.width == 0 {
            return None;
        }
        // Used is an enable flag, not the number of records to consume.
        let count = if self.used == 0 { 0 } else { self.count };
        self.width.checked_mul(usize::from(count))
    }
}

/// The returned offset is relative to the laptop header, not to the whole save.
pub fn span(
    available: usize,
    header: usize,
    orders: Attachment,
    payouts: Attachment,
) -> Option<usize> {
    if header == 0 || header > available {
        return None;
    }
    let end = header
        .checked_add(orders.bytes()?)?
        .checked_add(payouts.bytes()?)?;
    (end <= available).then_some(end)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn part(width: usize, used: u8, count: u8) -> Attachment {
        Attachment { width, used, count }
    }

    #[test]
    fn header_and_empty_attachments() {
        for (limit, expected) in [(7, None), (8, Some(8)), (9, Some(8))] {
            assert_eq!(span(limit, 8, part(9, 0, 255), part(4, 1, 0)), expected);
        }
    }

    #[test]
    fn nonzero_flags_do_not_override_counts() {
        for used in 1..=255 {
            for (limit, expected) in [(29, None), (30, Some(30)), (31, Some(30))] {
                assert_eq!(span(limit, 8, part(9, used, 2), part(4, used, 1)), expected);
            }
        }
    }

    #[test]
    fn invalid_layout_or_overflow_is_not_an_offset() {
        let max = usize::MAX;
        assert_eq!(span(7, 0, part(4, 0, 0), part(4, 0, 0)), None);
        assert_eq!(span(7, 1, part(0, 1, 1), part(4, 0, 0)), None);
        assert_eq!(span(7, 1, part(4, 0, 0), part(0, 0, 0)), None);
        assert_eq!(span(max, 1, part(max, 1, 2), part(1, 0, 0)), None);
        assert_eq!(span(max, 1, part(max, 1, 1), part(1, 0, 0)), None);
        assert_eq!(span(max, 1, part(1, 1, 1), part(max - 1, 1, 1)), None);
        assert_eq!(span(max, 1, part(max - 1, 1, 1), part(1, 0, 0)), Some(max));
    }
}
