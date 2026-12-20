//! Pure file-manager rules. Backend operations are handled by the caller.

pub mod io;
pub mod opening;
pub mod paths;
pub mod query;
pub mod registry;
pub mod search;
pub mod staging;

use std::cmp::Ordering;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Mode {
    TopmostRead,
    NamedRead,
    FirstWritableProfile,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Transfer {
    Denied,
    Empty,
    Perform,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Count {
    ExceedsRequested,
    Short,
    Exact,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Origin {
    Begin,
    Current,
    End,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Seek {
    pub offset: i64,
    pub origin: Origin,
}

/// The all-ones handle value is reserved. Only the low two option bits
/// matter, and write takes precedence over read and the named profile.
pub fn open(options: u32, next: u64, has_profile: bool) -> Option<Mode> {
    if next >= u64::from(u32::MAX) || options & 3 == 0 {
        None
    } else if options & 2 != 0 {
        Some(Mode::FirstWritableProfile)
    } else if has_profile {
        Some(Mode::NamedRead)
    } else {
        Some(Mode::TopmostRead)
    }
}

/// Even an empty transfer must match the handle direction, but it needs
/// no buffer.
pub fn transfer(write_handle: bool, write_request: bool, has_buffer: bool, bytes: u32) -> Transfer {
    if write_handle != write_request || (bytes != 0 && !has_buffer) {
        Transfer::Denied
    } else if bytes == 0 {
        Transfer::Empty
    } else {
        Transfer::Perform
    }
}

/// Compare at full `usize` width without narrowing the backend count.
pub fn count(requested: u32, actual: usize) -> Count {
    let Ok(requested) = usize::try_from(requested) else {
        return Count::Short;
    };
    match actual.cmp(&requested) {
        Ordering::Greater => Count::ExceedsRequested,
        Ordering::Less => Count::Short,
        Ordering::Equal => Count::Exact,
    }
}

/// Interpret the distance as signed 32-bit bits. Only exact codes 1 and
/// 2 select Begin and End; End converts positive offsets to negative.
pub fn seek(distance: u32, how: u8) -> Seek {
    let offset = i64::from(i32::from_ne_bytes(distance.to_ne_bytes()));
    match how {
        1 => Seek {
            offset,
            origin: Origin::Begin,
        },
        2 => Seek {
            offset: -offset.abs(),
            origin: Origin::End,
        },
        _ => Seek {
            offset,
            origin: Origin::Current,
        },
    }
}

/// Positions above the signed 32-bit limit return -1.
pub fn position(value: u64) -> i32 {
    i32::try_from(value).unwrap_or(-1)
}

/// Sizes above the unsigned 32-bit limit return 0.
pub fn size(value: u64) -> u32 {
    u32::try_from(value).unwrap_or_default()
}

pub fn eof(position: u64, size: u64) -> bool {
    position >= size
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn handle_limit_reserves_all_ones_and_everything_above_it() {
        let limit = u64::from(u32::MAX);
        assert_eq!(open(1, limit - 1, false), Some(Mode::TopmostRead));
        assert_eq!(open(1, limit, false), None);
        assert_eq!(open(2, limit + 1, true), None);
        assert_eq!(open(3, u64::MAX, true), None);
    }

    #[test]
    fn open_ignores_high_option_bits() {
        let high = !3_u32;
        assert_eq!(open(0, 1, false), None);
        assert_eq!(open(high, 1, true), None);
        assert_eq!(open(high | 1, 1, false), Some(Mode::TopmostRead));
        assert_eq!(open(high | 1, 1, true), Some(Mode::NamedRead));
    }

    #[test]
    fn write_wins_even_with_read_and_a_named_profile() {
        for options in [2, 3, u32::MAX] {
            for has_profile in [false, true] {
                assert_eq!(
                    open(options, 1, has_profile),
                    Some(Mode::FirstWritableProfile)
                );
            }
        }
    }

    #[test]
    fn wrong_direction_is_denied_even_when_empty() {
        assert_eq!(transfer(false, true, false, 0), Transfer::Denied);
        assert_eq!(transfer(true, false, true, 1), Transfer::Denied);
    }

    #[test]
    fn empty_transfers_do_not_need_a_buffer() {
        for write in [false, true] {
            assert_eq!(transfer(write, write, false, 0), Transfer::Empty);
            assert_eq!(transfer(write, write, true, 0), Transfer::Empty);
        }
    }

    #[test]
    fn real_transfers_require_a_buffer() {
        assert_eq!(transfer(false, false, false, 1), Transfer::Denied);
        assert_eq!(transfer(false, false, true, 1), Transfer::Perform);
        assert_eq!(transfer(true, true, true, u32::MAX), Transfer::Perform);
    }

    #[test]
    fn count_distinguishes_short_exact_and_excess() {
        assert_eq!(count(5, 4), Count::Short);
        assert_eq!(count(5, 5), Count::Exact);
        assert_eq!(count(5, 6), Count::ExceedsRequested);
        assert_eq!(count(0, 0), Count::Exact);
        assert_eq!(count(0, 1), Count::ExceedsRequested);
    }

    #[cfg(target_pointer_width = "64")]
    #[test]
    fn count_preserves_high_unsigned_bits() {
        let max_request = u32::MAX as usize;
        assert_eq!(count(u32::MAX, max_request - 1), Count::Short);
        assert_eq!(count(u32::MAX, max_request), Count::Exact);
        assert_eq!(count(u32::MAX, max_request + 1), Count::ExceedsRequested);
        assert_eq!(count(u32::MAX, usize::MAX), Count::ExceedsRequested);
    }

    #[test]
    fn all_256_whence_codes_use_exact_matching() {
        for how in u8::MIN..=u8::MAX {
            let (origin, offset) = match how {
                1 => (Origin::Begin, 7),
                2 => (Origin::End, -7),
                _ => (Origin::Current, 7),
            };
            assert_eq!(seek(7, how), Seek { offset, origin }, "how={how}");
        }
    }

    #[test]
    fn seek_sign_extends_at_the_twos_complement_boundary() {
        assert_eq!(seek(0x7fff_ffff, 1).offset, 2_147_483_647);
        assert_eq!(seek(0x8000_0000, 1).offset, -2_147_483_648);
        assert_eq!(seek(u32::MAX, 3).offset, -1);
    }

    #[test]
    fn end_seek_negates_only_positive_offsets() {
        assert_eq!(seek(0, 2).offset, 0);
        assert_eq!(seek(0x7fff_ffff, 2).offset, -2_147_483_647);
        assert_eq!(seek(0x8000_0000, 2).offset, -2_147_483_648);
        assert_eq!(seek(u32::MAX, 2).offset, -1);
    }

    #[test]
    fn position_checks_the_signed_limit() {
        let limit = i32::MAX as u64;
        assert_eq!(position(0), 0);
        assert_eq!(position(limit), i32::MAX);
        assert_eq!(position(limit + 1), -1);
        assert_eq!(position(u64::MAX), -1);
    }

    #[test]
    fn size_checks_the_unsigned_limit() {
        let limit = u64::from(u32::MAX);
        assert_eq!(size(0), 0);
        assert_eq!(size(limit), u32::MAX);
        assert_eq!(size(limit + 1), 0);
        assert_eq!(size(u64::MAX), 0);
    }

    #[test]
    fn eof_includes_equality_and_keeps_full_width() {
        assert!(!eof(u64::MAX - 1, u64::MAX));
        assert!(eof(u64::MAX, u64::MAX));
        assert!(eof(u64::MAX, u64::MAX - 1));
        assert!(eof(0, 0));
    }
}
