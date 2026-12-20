//! Bytegenaue Inhaltskontrolle für eine getrennte Kandidatendatei.
//! Der Aufrufer besitzt den echten Stream; diese Kopie bildet dieselben
//! erfolgreichen Writes und Seeks in einem unabhängigen Ziel nach.

use std::io::{self, Read, Seek, SeekFrom, Write};

use super::Check;

#[derive(Debug)]
pub struct Mirror<W> {
    output: W,
    position: u64,
    rejected: bool,
}

impl<W: Write + Seek> Mirror<W> {
    pub fn new(output: W) -> Self {
        Self {
            output,
            position: 0,
            rejected: false,
        }
    }

    /// Meldet genau einen bereits ausgeführten Write. Ein fehlerhafter oder
    /// kurzer Write sperrt diese Instanz endgültig und wird nie gespiegelt.
    pub fn record_write(&mut self, start: u64, bytes: &[u8], actual: usize, result: Check) -> bool {
        let Some(end) = start.checked_add(bytes.len() as u64) else {
            self.rejected = true;
            return false;
        };
        if self.rejected
            || result != Check::Passed
            || actual != bytes.len()
            || start != self.position
            || self.output.write_all(bytes).is_err()
        {
            self.rejected = true;
            return false;
        }
        self.position = end;
        true
    }

    /// Meldet die vom echten Stream bestätigte neue Position. Ein Seek selbst
    /// vergrößert weder Kandidat noch Spiegel; ein späterer Write erzeugt die
    /// gleiche Lücke. Beliebige Serializer-Seeks bleiben damit nachprüfbar.
    pub fn record_seek(&mut self, start: u64, end: u64, result: Check) -> bool {
        if self.rejected
            || result != Check::Passed
            || start != self.position
            || self.output.seek(SeekFrom::Start(end)).ok() != Some(end)
        {
            self.rejected = true;
            return false;
        }
        self.position = end;
        true
    }

    /// Versiegelt die erwartete Endausgabe. `extent` ist die unabhängig am
    /// Kandidaten gemessene physische Länge, nicht seine Streamposition.
    pub fn seal(mut self, extent: u64) -> io::Result<Sealed<W>> {
        if self.rejected {
            return Err(io::Error::other("rejected candidate trace"));
        }
        self.output.flush()?;
        let actual = self.output.seek(SeekFrom::End(0))?;
        if actual != extent {
            return Err(io::Error::other("mirror extent mismatch"));
        }
        Ok(Sealed {
            output: self.output,
        })
    }
}

#[derive(Debug)]
pub struct Sealed<W> {
    output: W,
}

// Ein kurzer Read ist kein EOF. Nur volle Blöcke oder den tatsächlich
// letzten Teilblock vergleichen, unabhängig von der Portionierung beider Leser.
fn read_block(input: &mut impl Read, buffer: &mut [u8]) -> io::Result<usize> {
    let mut filled = 0;
    while filled < buffer.len() {
        match input.read(&mut buffer[filled..]) {
            Ok(0) => break,
            Ok(n) if n <= buffer.len() - filled => filled += n,
            Ok(_) => return Err(io::Error::other("invalid read count")),
            Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
            Err(e) => return Err(e),
        }
    }
    Ok(filled)
}

impl<W: Read + Seek> Sealed<W> {
    /// Vergleicht den nach Close neu geöffneten Kandidaten vollständig mit
    /// dem unabhängigen Spiegel. Gleiche Länge allein reicht nicht.
    pub fn matches<R: Read + Seek>(&mut self, actual: &mut R) -> io::Result<bool> {
        self.output.seek(SeekFrom::Start(0))?;
        actual.seek(SeekFrom::Start(0))?;
        let mut expected = [0_u8; 8192];
        let mut observed = [0_u8; 8192];
        loop {
            let left = read_block(&mut self.output, &mut expected)?;
            let right = read_block(actual, &mut observed)?;
            if left != right || expected[..left] != observed[..right] {
                return Ok(false);
            }
            if left == 0 {
                return Ok(true);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::io::Cursor;

    #[test]
    fn partial_reads_and_interrupts_do_not_change_equality() {
        struct Chunks(Cursor<Vec<u8>>, usize, bool);
        impl Seek for Chunks {
            fn seek(&mut self, pos: SeekFrom) -> io::Result<u64> {
                self.0.seek(pos)
            }
        }
        impl Read for Chunks {
            fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
                if std::mem::take(&mut self.2) {
                    return Err(io::ErrorKind::Interrupted.into());
                }
                let size = buf.len().min(self.1);
                self.0.read(&mut buf[..size])
            }
        }
        for interrupted in [false, true] {
            let bytes = vec![42; 16385];
            let mut sealed = Sealed {
                output: Chunks(Cursor::new(bytes.clone()), 37, interrupted),
            };
            let mut actual = Chunks(Cursor::new(bytes), 13, interrupted);
            assert!(sealed.matches(&mut actual).unwrap());
            actual.0.get_mut()[16384] = 0;
            assert!(!sealed.matches(&mut actual).unwrap());
            actual.0.get_mut().pop();
            assert!(!sealed.matches(&mut actual).unwrap());
        }
    }

    #[test]
    fn exact_bytes_gaps_and_rewrites_match() {
        let mut mirror = Mirror::new(Cursor::new(Vec::new()));
        assert!(mirror.record_write(0, b"AB", 2, Check::Passed));
        assert!(mirror.record_seek(2, 5, Check::Passed));
        assert!(mirror.record_write(5, b"CD", 2, Check::Passed));
        assert!(mirror.record_seek(7, 1, Check::Passed));
        assert!(mirror.record_write(1, b"Z", 1, Check::Passed));
        let mut sealed = mirror.seal(7).unwrap();
        let expected = b"AZ\0\0\0CD".to_vec();
        assert!(sealed.matches(&mut Cursor::new(expected.clone())).unwrap());

        let mut changed = expected;
        changed[3] = 1;
        assert!(!sealed.matches(&mut Cursor::new(changed)).unwrap());
    }

    #[test]
    fn equal_length_substitution_and_truncation_are_rejected() {
        let make = || {
            let mut mirror = Mirror::new(Cursor::new(Vec::new()));
            assert!(mirror.record_write(0, b"TEST", 4, Check::Passed));
            mirror.seal(4).unwrap()
        };
        assert!(!make().matches(&mut Cursor::new(b"BEST".to_vec())).unwrap());
        assert!(!make().matches(&mut Cursor::new(b"TES".to_vec())).unwrap());
        assert!(!make().matches(&mut Cursor::new(b"TEST!".to_vec())).unwrap());
    }

    #[test]
    fn a_bad_report_permanently_rejects_the_mirror() {
        for (start, actual, check) in [
            (1, 1, Check::Passed),
            (0, 0, Check::Passed),
            (0, 1, Check::Failed),
            (0, 1, Check::Missing),
        ] {
            let mut mirror = Mirror::new(Cursor::new(Vec::new()));
            assert!(!mirror.record_write(start, b"X", actual, check));
            assert!(!mirror.record_write(0, b"X", 1, Check::Passed));
            assert!(mirror.seal(1).is_err());
        }
        let mut mirror = Mirror::new(Cursor::new(Vec::new()));
        assert!(!mirror.record_seek(1, 2, Check::Passed));
        assert!(mirror.seal(0).is_err());
    }
}
