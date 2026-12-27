/// Redundant prefix extent returned by the synchronous object adapters.
#[repr(C)]
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Ja2SaveObjectPrefix187 {
    pub length: u64,
    pub complement: u64,
}

impl Ja2SaveObjectPrefix187 {
    pub(crate) fn new(length: usize) -> Self {
        let length = length as u64;
        Self {
            length,
            complement: !length,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn layout_and_extremes() {
        assert_eq!(std::mem::size_of::<Ja2SaveObjectPrefix187>(), 16);
        assert_eq!(std::mem::offset_of!(Ja2SaveObjectPrefix187, length), 0);
        assert_eq!(std::mem::offset_of!(Ja2SaveObjectPrefix187, complement), 8);
        for n in [0, 1, usize::MAX] {
            let answer = Ja2SaveObjectPrefix187::new(n);
            assert_eq!(answer.length, n as u64);
            assert_eq!(answer.complement, !answer.length);
        }
    }
}
