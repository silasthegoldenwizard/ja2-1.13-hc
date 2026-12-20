use ja2_core::save::laptop_span::{span, Attachment};

/// Zero means rejection. A valid header always has positive length.
#[no_mangle]
pub extern "C" fn ja2_save_laptop_span(
    available: usize,
    header: usize,
    order_width: usize,
    payout_width: usize,
    orders_used: u8,
    orders: u8,
    payouts_used: u8,
    payouts: u8,
) -> usize {
    span(
        available,
        header,
        Attachment {
            width: order_width,
            used: orders_used,
            count: orders,
        },
        Attachment {
            width: payout_width,
            used: payouts_used,
            count: payouts,
        },
    )
    .unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn laptop_span_status_and_widths() {
        let measure: extern "C" fn(usize, usize, usize, usize, u8, u8, u8, u8) -> usize =
            ja2_save_laptop_span;
        assert_eq!(measure(7, 8, 5, 2, 0, 7, 0, 9), 0);
        assert_eq!(measure(8, 8, 5, 2, 0, 7, 0, 9), 8);
        assert_eq!(measure(23, 8, 5, 2, 255, 2, 2, 3), 0);
        assert_eq!(measure(24, 8, 5, 2, 255, 2, 2, 3), 24);
        assert_eq!(measure(25, 8, 5, 2, 255, 2, 2, 3), 24);
        assert_eq!(measure(usize::MAX, 1, usize::MAX, 2, 1, 1, 1, 1), 0);
    }
}
