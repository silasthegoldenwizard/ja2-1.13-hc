use crate::candidate::Ja2SaveBytes;
use ja2_core::save;

/// Returns the postal extent or zero. The table view contains the destination
/// bitmap followed by one little-endian u32 row count per delivery method.
///
/// # Safety
/// Both views must be initialized, readable, and unchanged until return.
/// Each nonempty view must be inside one live allocation. They may overlap.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_postal_span_187(
    input: Ja2SaveBytes,
    tables: Ja2SaveBytes,
) -> usize {
    // SAFETY: Both views are immutable byte slices for this call only.
    let (Some(data), Some(rows)) = (unsafe { input.borrow() }, unsafe { tables.borrow() }) else {
        return 0;
    };
    save::postal_span::span_187(data, rows).unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn complete_and_short_views() {
        let data = [0; 9217];
        let view = |len| Ja2SaveBytes {
            data: data.as_ptr(),
            len,
        };
        for (n, m, expected) in [(12, 9216, 12), (11, 9216, 0), (12, 9215, 0), (13, 9217, 0)] {
            // SAFETY: Both byte views lie inside data, which remains live and unchanged.
            assert_eq!(
                unsafe { ja2_save_postal_span_187(view(n), view(m)) },
                expected
            );
        }
    }
}
