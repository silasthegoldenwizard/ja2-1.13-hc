//! Explosion queue and live effects in the native version 187 layout.

const QUEUE: usize = 40 * 12;
const EFFECT: usize = 40;

/// The writer emits the entire queue, but only the counted effects. The
/// reader starts every counted effect, even when its allocation byte is zero.
pub fn span_187(input: &[u8]) -> Option<usize> {
    let (word, body) = input.split_first_chunk()?;
    if u32::from_le_bytes(*word) > 40 {
        return None;
    }
    let (word, body) = body.get(QUEUE..)?.split_first_chunk()?;
    let count = u32::from_le_bytes(*word);
    if count > 100 {
        return None;
    }
    let bytes = count as usize * EFFECT;
    for effect in body.get(..bytes)?.chunks_exact(EFFECT) {
        // Only the new world can supply the upper grid bound.
        let grid = i32::from_le_bytes(effect[16..20].try_into().ok()?);
        if effect[6] >= 50 || grid < 0 {
            return None;
        }
    }
    Some(4 + QUEUE + 4 + bytes)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn full_queue_and_table() {
        let mut data = [0; 4489];
        data[..4].copy_from_slice(&40u32.to_le_bytes());
        data[4..484].fill(0xff);
        data[484..488].copy_from_slice(&100u32.to_le_bytes());
        assert_eq!(span_187(&data), Some(4488));
        for cut in 0..4488 {
            assert_eq!(span_187(&data[..cut]), None);
        }
        data[484] = 101;
        assert_eq!(span_187(&data), None);
        data[484] = 0;
        assert_eq!(span_187(&data), Some(488));
        data[1] = 1;
        assert_eq!(span_187(&data), None);
    }

    #[test]
    fn last_effect_is_checked_before_activation() {
        let mut data = [0; 568];
        data[484] = 2;
        data[534] = 49;
        data[544..548].copy_from_slice(&30_000i32.to_le_bytes());
        assert_eq!(span_187(&data), Some(568));
        data[534] = 50;
        assert_eq!(span_187(&data), None);
        data[534] = 0;
        data[544..548].copy_from_slice(&(-1i32).to_le_bytes());
        assert_eq!(span_187(&data), None);
        data[484] = 1;
        assert_eq!(span_187(&data), Some(528));
    }
}
