//! Unveröffentlichte Generation. Weder ein Dateiname noch ein schreibbarer
//! Deskriptor verlässt den Besitzer. Kein Fallback auf benannte Dateien.
#![deny(unsafe_op_in_unsafe_fn)]

use ja2_core::fileman::staging::{
    content::{Mirror, Sealed},
    Check, Completion, OutputEvidence,
};
use std::{
    ffi::OsStr,
    fs::{self, File, OpenOptions},
    io::{self, Seek, SeekFrom, Write},
    os::{
        fd::{AsRawFd, IntoRawFd},
        unix::{
            ffi::OsStrExt,
            fs::{MetadataExt, OpenOptionsExt},
        },
    },
    path::{Path, PathBuf},
    slice,
    sync::Mutex,
};

// Linux-UAPI: asm-generic/fcntl.h bzw. arm64/asm/fcntl.h. Nur auf den
// geprüften ABIs bauen; niemals mit geratenen Flags benannte Dateien öffnen.
#[cfg(not(all(
    target_os = "linux",
    any(
        target_arch = "x86_64",
        target_arch = "riscv64",
        target_arch = "aarch64"
    )
)))]
compile_error!("Linux-ABI der anonymen Kandidatendateien nicht geprüft");
#[cfg(target_arch = "aarch64")]
const DIR_NOFOLLOW: (i32, i32) = (0o40000, 0o100000);
#[cfg(not(target_arch = "aarch64"))]
const DIR_NOFOLLOW: (i32, i32) = (0o200000, 0o400000);
const TMP_EXCLUSIVE: i32 = 0o20000000 | DIR_NOFOLLOW.0 | 0o200; // O_TMPFILE | O_EXCL
const NONBLOCK: i32 = 0o4000;
const PATH_ONLY: i32 = 0o10000000;
unsafe extern "C" {
    fn close(fd: i32) -> i32;
}

#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2SaveBytes {
    pub data: *const u8,
    pub len: usize,
}

impl Ja2SaveBytes {
    // SAFETY: nur ein während des Aufrufs unveränderter, initialisierter
    // Bereich einer lebenden Allokation. Keine Referenz über den Aufruf hinaus.
    pub(crate) unsafe fn borrow(&self) -> Option<&[u8]> {
        if self.len == 0 {
            return Some(&[]);
        }
        if self.data.is_null() || self.len > isize::MAX as usize {
            return None;
        }
        self.data.addr().checked_add(self.len)?;
        // SAFETY: obiger Vertrag; u8 hat Ausrichtung 1, Länge und Ende geprüft.
        Some(unsafe { slice::from_raw_parts(self.data, self.len) })
    }
}

fn descriptor(file: &File) -> PathBuf {
    PathBuf::from(format!("/proc/self/fd/{}", file.as_raw_fd()))
}
fn same(a: &fs::Metadata, b: &fs::Metadata) -> bool {
    a.dev() == b.dev() && a.ino() == b.ino()
}
struct Root {
    path: PathBuf,
    dir: File,
}
impl Root {
    // Pro Öffnung genau eine Komponente: der einzige absichtlich aufgelöste
    // Symlink ist /proc/self/fd zum gehaltenen Elternverzeichnis. O_DIRECTORY
    // schließt auch bei O_PATH das Öffnen des Links selbst aus. Komponenten wie
    // ein abschließendes "/." können NOFOLLOW nicht auf das Ziel verschieben.
    fn resolve(path: &Path) -> io::Result<File> {
        use std::path::Component;
        let mut parts = path.components();
        if parts.next() != Some(Component::RootDir) {
            return Err(io::Error::other("absolute profile root required"));
        }
        let mut options = OpenOptions::new();
        options
            .read(true)
            .custom_flags(PATH_ONLY | DIR_NOFOLLOW.0 | DIR_NOFOLLOW.1);
        let mut dir = options.open("/")?;
        for part in parts {
            let Component::Normal(name) = part else {
                return Err(io::Error::other("ambiguous profile root"));
            };
            dir = options.open(descriptor(&dir).join(name))?;
        }
        Ok(dir)
    }
    fn open(path: &Path) -> io::Result<Self> {
        Ok(Self {
            path: path.to_owned(),
            dir: Self::resolve(path)?,
        })
    }
    fn current(&self) -> bool {
        let now = Self::resolve(&self.path).and_then(|dir| dir.metadata());
        matches!((self.dir.metadata(),now),(Ok(a),Ok(b)) if b.is_dir() && same(&a,&b))
    }
    fn anonymous(&self, mode: u32) -> io::Result<File> {
        // Nur den eigenen lebenden Verzeichnis-FD auflösen. O_EXCL verhindert
        // auch nachträgliches Verlinken. Keine chmod/unlink/rename per Pfad.
        let f = OpenOptions::new()
            .read(true)
            .write(true)
            .mode(mode)
            .custom_flags(TMP_EXCLUSIVE)
            .open(descriptor(&self.dir))?;
        let m = f.metadata()?;
        if !m.is_file()
            || m.nlink() != 0
            || m.len() != 0
            || m.mode() & 0o777 != mode
            || m.dev() != self.dir.metadata()?.dev()
        {
            return Err(io::Error::other("unexpected anonymous file"));
        }
        Ok(f)
    }
}

// Der einzige schreibbare FD gehört Rust. Mode 0400 erlaubt nach dessen
// Close nur das Lesen, selbst über /proc. O_PATH hält nur die Identität fest.
struct Active {
    writer: File,
    pin: File,
    mirror: Mirror<File>,
    position: u64,
    extent: u64,
}
struct Closing {
    writer: File,
    pin: File,
    mirror: Option<Sealed<File>>,
    completion: Completion,
}
struct Closed {
    pin: File,
    mirror: Sealed<File>,
}
#[derive(PartialEq, Eq, Debug)]
struct Stamp(u64, u64, u64, i64, i64, i64, i64);
fn stamp(file: &File) -> Option<Stamp> {
    let m = file.metadata().ok()?;
    (m.is_file() && m.nlink() == 0 && m.mode() & 0o777 == 0o400).then_some(Stamp(
        m.dev(),
        m.ino(),
        m.len(),
        m.mtime(),
        m.mtime_nsec(),
        m.ctime(),
        m.ctime_nsec(),
    ))
}
impl Closed {
    fn matches(&mut self, expected: &Stamp) -> bool {
        let Ok(mut reader) = OpenOptions::new()
            .read(true)
            .custom_flags(NONBLOCK)
            .open(descriptor(&self.pin))
        else {
            return false;
        };
        stamp(&reader).as_ref() == Some(expected)
            && self.mirror.matches(&mut reader).unwrap_or(false)
            && stamp(&reader).as_ref() == Some(expected)
    }
}
enum Candidate {
    Omitted,
    Fresh,
    Active(Active),
    Closing(Closing),
    Closed(Closed),
    Reviewed(Closed, Stamp),
    Spent,
}
struct Generation {
    root: Root,
    files: [Candidate; 2],
}
#[derive(Default)]
struct Owner {
    last: u64,
    current: Option<Generation>,
}
static OWNER: Mutex<Owner> = Mutex::new(Owner {
    last: 0,
    current: None,
});
impl Owner {
    fn active(&mut self, token: u64) -> Option<&mut Generation> {
        if self.last != token {
            return None;
        }
        self.current.as_mut()
    }
}

/// Nur für den laufenden Prozess streng steigende, nicht wiederverwendbare IDs.
/// # Safety
/// `root` bezeichnet für diesen Aufruf einen lesbaren, initialisierten und
/// unveränderten Bytebereich einer Allokation. Keine Zeigerübernahme.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_candidate_begin(
    root: Ja2SaveBytes,
    token: u64,
    required: u8,
) -> u32 {
    let Ok(mut owner) = OWNER.try_lock() else {
        return 0;
    };
    if required > 1 || token <= owner.last || owner.current.is_some() {
        return 0;
    }
    // SAFETY: synchroner Aufruf gemäß obigem Vertrag.
    let Some(raw) = (unsafe { root.borrow() }) else {
        return 0;
    };
    let path = Path::new(OsStr::from_bytes(raw));
    if !path.is_absolute() || raw.contains(&0) {
        return 0;
    }
    let Ok(root) = Root::open(path) else { return 0 };
    if !root.current() {
        return 0;
    }
    owner.last = token;
    owner.current = Some(Generation {
        root,
        files: [
            if required == 0 {
                Candidate::Omitted
            } else {
                Candidate::Fresh
            },
            Candidate::Fresh,
        ],
    });
    1
}

// Falsche Generationen können keine laufende Komponente verändern. Ein
// verbotener Übergang derselben Komponente sperrt diese endgültig.
fn step(
    token: u64,
    component: u32,
    op: impl FnOnce(Candidate, &Root) -> Option<(Candidate, u32)>,
) -> u32 {
    let Ok(mut owner) = OWNER.try_lock() else {
        return 0;
    };
    let Some(g) = owner.active(token) else {
        return 0;
    };
    let slot = match component {
        1 => &mut g.files[0],
        2 => &mut g.files[1],
        _ => return 0,
    };
    let previous = std::mem::replace(slot, Candidate::Spent);
    let Some((next, result)) = op(previous, &g.root) else {
        return 0;
    };
    *slot = next;
    result
}
#[no_mangle]
pub extern "C" fn ja2_save_candidate_open(token: u64, component: u32) -> u32 {
    step(token, component, |previous, root| {
        if !matches!(previous, Candidate::Fresh) || !root.current() {
            return None;
        }
        let writer = root.anonymous(0o400).ok()?;
        let pin = OpenOptions::new()
            .read(true)
            .custom_flags(PATH_ONLY)
            .open(descriptor(&writer))
            .ok()?;
        if stamp(&writer)? != stamp(&pin)? {
            return None;
        }
        let mirror = Mirror::new(root.anonymous(0).ok()?);
        Some((
            Candidate::Active(Active {
                writer,
                pin,
                mirror,
                position: 0,
                extent: 0,
            }),
            1,
        ))
    })
}
/// # Safety
/// `input` muss für diesen Aufruf eine unveränderte Folge initialisierter
/// Bytes in einer lebenden Allokation sein, ohne uninitialisierte Paddingbytes.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_candidate_write(
    token: u64,
    component: u32,
    start: u64,
    input: Ja2SaveBytes,
) -> u32 {
    step(token, component, |previous, _| {
        let Candidate::Active(mut a) = previous else {
            return None;
        };
        if start != a.position {
            return None;
        }
        // SAFETY: synchroner Aufruf gemäß obigem Vertrag.
        let bytes = unsafe { input.borrow() }?;
        let end = start.checked_add(bytes.len() as u64)?;
        if end > i32::MAX as u64 {
            return None;
        }
        let n = a.writer.write(bytes).ok()?;
        if !a.mirror.record_write(start, bytes, n, Check::Passed) {
            return None;
        }
        a.position = end;
        if n > 0 {
            a.extent = a.extent.max(end)
        }
        Some((Candidate::Active(a), 1))
    })
}
#[no_mangle]
pub extern "C" fn ja2_save_candidate_seek(token: u64, component: u32, start: u64, end: u64) -> u32 {
    step(token, component, |previous, _| {
        let Candidate::Active(mut a) = previous else {
            return None;
        };
        if start != a.position
            || end > i32::MAX as u64
            || a.writer.seek(SeekFrom::Start(end)).ok()? != end
            || !a.mirror.record_seek(start, end, Check::Passed)
        {
            return None;
        }
        a.position = end;
        Some((Candidate::Active(a), 1))
    })
}
fn check(ok: bool) -> Check {
    if ok {
        Check::Passed
    } else {
        Check::Failed
    }
}
/// Nur 2 erlaubt Sync; 1 verlangt Aufräumen ohne Sync. File ist ungepuffert.
#[no_mangle]
pub extern "C" fn ja2_save_candidate_prepare_close(
    token: u64,
    component: u32,
    expected: u64,
) -> u32 {
    step(token, component, |previous, _| {
        let Candidate::Active(mut a) = previous else {
            return None;
        };
        let flush = a.writer.flush().is_ok();
        let actual = stamp(&a.writer);
        let mirror = a.mirror.seal(a.extent).ok();
        let completion = Completion::new(OutputEvidence {
            expected,
            counted: a.extent,
            writes: check(expected != 0 && mirror.is_some()),
            identity: check(actual.is_some() && actual == stamp(&a.pin)),
            regular_file: check(actual.is_some()),
            clean_before_flush: Check::Passed,
            flush: check(flush),
            clean_after_flush: check(flush),
            physical_size: actual.map(|m| m.2),
        });
        let result = if completion.may_sync() { 2 } else { 1 };
        Some((
            Candidate::Closing(Closing {
                writer: a.writer,
                pin: a.pin,
                mirror,
                completion,
            }),
            result,
        ))
    })
}
#[no_mangle]
pub extern "C" fn ja2_save_candidate_sync(token: u64, component: u32) -> u32 {
    step(token, component, |previous, _| {
        let Candidate::Closing(mut c) = previous else {
            return None;
        };
        if !c.completion.may_sync() {
            return None;
        }
        let ok = c.writer.sync_all().is_ok();
        c.completion.record_sync(check(ok));
        Some((Candidate::Closing(c), ok as u32))
    })
}
#[no_mangle]
pub extern "C" fn ja2_save_candidate_close(token: u64, component: u32) -> u32 {
    step(token, component, |previous, _| {
        let Candidate::Closing(mut c) = previous else {
            return None;
        };
        let fd = c.writer.into_raw_fd();
        // SAFETY: einziger Besitzer, genau ein Linux-close, auch bei EINTR kein Retry.
        c.completion.record_close(check(unsafe { close(fd) } == 0));
        if !c.completion.ready_for_review() {
            return None;
        }
        Some((
            Candidate::Closed(Closed {
                pin: c.pin,
                mirror: c.mirror?,
            }),
            1,
        ))
    })
}
#[no_mangle]
pub extern "C" fn ja2_save_candidate_review(token: u64, component: u32) -> u32 {
    step(token, component, |previous, root| {
        let Candidate::Closed(mut c) = previous else {
            return None;
        };
        let s = stamp(&c.pin)?;
        if !root.current() || !c.matches(&s) || !root.current() {
            return Some((Candidate::Spent, 1));
        }
        Some((Candidate::Reviewed(c, s), 3))
    })
}
impl Candidate {
    fn unchanged(&self) -> bool {
        matches!(self,Self::Reviewed(c,s) if stamp(&c.pin).as_ref()==Some(s))
    }
    fn matches(&mut self) -> bool {
        match self {
            Self::Reviewed(c, s) => c.matches(s),
            _ => false,
        }
    }
}
/// 3 bestätigt nur einen vollständigen Rücklesevergleich. Unter derselben
/// Sperre gibt es keinen Schreiber und keinen Namensraum für fremde IPQs.
/// Die Entscheidung verbraucht beide Komponenten, veröffentlicht aber nichts.
#[no_mangle]
pub extern "C" fn ja2_save_candidate_pair(token: u64, serializer: u8, absent: u8) -> u32 {
    let Ok(mut owner) = OWNER.try_lock() else {
        return 0;
    };
    let Some(g) = owner.active(token) else {
        return 0;
    };
    let [mut side, mut main] =
        std::mem::replace(&mut g.files, [Candidate::Spent, Candidate::Spent]);
    let omitted = matches!(side, Candidate::Omitted);
    if serializer == 1
        && absent == omitted as u8
        && g.root.current()
        && main.matches()
        && (omitted || side.matches())
        && main.unchanged()
        && (omitted || side.unchanged())
        && g.root.current()
    {
        3
    } else {
        1
    }
}
/// Auch im Fehlerfall ausschließlich eigene FDs freigeben, nie einen Pfad löschen.
#[no_mangle]
pub extern "C" fn ja2_save_candidate_abort(token: u64) -> u32 {
    let Ok(mut owner) = OWNER.try_lock() else {
        return 0;
    };
    if token != owner.last {
        return 0;
    }
    owner.current.take().is_some() as u32
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::os::unix::fs::{symlink, FileExt};
    const MAIN: u32 = 2;
    const SIDE: u32 = 1;
    fn part(s: &[u8]) -> Ja2SaveBytes {
        Ja2SaveBytes {
            data: s.as_ptr(),
            len: s.len(),
        }
    }
    fn begin(path: &Path, id: u64, required: bool) -> u32 {
        // SAFETY: Pfad bleibt bis zum Ende des Aufrufs gültig.
        unsafe { ja2_save_candidate_begin(part(path.as_os_str().as_bytes()), id, required as u8) }
    }
    fn write(id: u64, c: u32, at: u64, s: &[u8]) -> u32 {
        // SAFETY: Die entliehenen Bytes bleiben bis zum Ende des Aufrufs gültig.
        unsafe { ja2_save_candidate_write(id, c, at, part(s)) }
    }
    fn output(id: u64, c: u32) {
        assert_eq!(ja2_save_candidate_open(id, c), 1);
        assert_eq!(write(id, c, 0, b"AB"), 1);
        assert_eq!(ja2_save_candidate_seek(id, c, 2, 5), 1);
        assert_eq!(write(id, c, 5, b"CD"), 1);
        assert_eq!(ja2_save_candidate_prepare_close(id, c, 7), 2);
    }
    fn finish(id: u64, c: u32) {
        assert_eq!(ja2_save_candidate_sync(id, c), 1);
        assert_eq!(ja2_save_candidate_close(id, c), 1);
        assert_eq!(ja2_save_candidate_review(id, c), 3);
    }
    fn abort(id: u64) {
        assert_eq!(ja2_save_candidate_abort(id), 1);
        assert_eq!(ja2_save_candidate_abort(id), 0);
    }
    #[test]
    fn root_rejects_directory_aliases() {
        let base = std::env::temp_dir()
            .canonicalize()
            .unwrap()
            .join(format!("ja2-f01-alias-{}", std::process::id()));
        fs::create_dir(&base).unwrap();
        let real = base.join("real");
        let link = base.join("link");
        fs::create_dir(&real).unwrap();
        fs::create_dir(real.join("child")).unwrap();
        symlink("real", &link).unwrap();
        let aliases = [
            link.clone(),
            link.join(""),
            link.join("."),
            link.join("child"),
        ];
        let rejected = aliases.map(|path| Root::open(&path).is_err());
        let mut held = Root::open(&real.join("child")).unwrap();
        assert!(held.current());
        held.path = link.join("child");
        let detects_alias = !held.current();
        fs::remove_file(link).unwrap();
        fs::remove_dir(real.join("child")).unwrap();
        fs::remove_dir(real).unwrap();
        fs::remove_dir(base).unwrap();
        assert_eq!(rejected, [true; 4]);
        assert!(detects_alias);
    }

    // Nur dieser Test hat Zugriff auf den prozessweiten FFI-Besitzer. Die
    // Gegenproben greifen absichtlich auch auf interne Testobjekte zu.
    #[test]
    fn anonymous_generations() {
        let root = std::env::temp_dir()
            .canonicalize()
            .unwrap()
            .join(format!("ja2-f01-owner-{}", std::process::id()));
        fs::create_dir(&root).unwrap();
        let old = root.join("main.sav");
        fs::write(&old, b"old").unwrap();
        let kept = File::open(&old).unwrap();
        let dangling = root.join("inventory.ipq");
        symlink("missing", &dangling).unwrap();
        let huge = Ja2SaveBytes {
            data: std::ptr::dangling(),
            len: isize::MAX as usize + 1,
        };
        // SAFETY: Überlange Bereiche müssen schon vor der Slice-Bildung scheitern.
        assert_eq!(unsafe { ja2_save_candidate_begin(huge, 1, 1) }, 0);
        assert_eq!(begin(&root, 1, true), 1);
        assert_eq!(ja2_save_candidate_open(1, MAIN), 1);
        // SAFETY: wie beim Root-Pfad; kein Zugriff auf den Dummy-Zeiger erlaubt.
        assert_eq!(unsafe { ja2_save_candidate_write(1, MAIN, 0, huge) }, 0);
        assert_eq!(write(1, MAIN, 0, b"AB"), 0);
        abort(1);
        assert_eq!(begin(&root, 1, false), 0);
        assert_eq!(begin(&root, 2, true), 1);
        output(2, SIDE);
        finish(2, SIDE);
        output(2, MAIN);
        finish(2, MAIN);
        assert_eq!(fs::read_dir(&root).unwrap().count(), 2);
        assert_eq!(ja2_save_candidate_pair(2, 1, 0), 3);
        assert_ne!(ja2_save_candidate_pair(2, 1, 0), 3);
        abort(2);
        assert_eq!(begin(&root, 3, true), 1);
        output(3, MAIN);
        finish(3, MAIN);
        assert_eq!(ja2_save_candidate_pair(3, 1, 0), 1);
        abort(3);
        assert_eq!(begin(&root, 4, false), 1);
        output(4, MAIN);
        abort(4);
        assert_eq!(begin(&root, 5, false), 1);
        output(5, MAIN);
        assert_eq!(ja2_save_candidate_sync(4, MAIN), 0);
        assert_eq!(ja2_save_candidate_close(4, MAIN), 0);
        assert_eq!(ja2_save_candidate_review(4, MAIN), 0);
        assert_eq!(ja2_save_candidate_pair(4, 1, 1), 0);
        assert_eq!(ja2_save_candidate_abort(4), 0);
        finish(5, MAIN);
        assert_eq!(ja2_save_candidate_pair(5, 1, 1), 3);
        abort(5);
        assert_eq!(begin(&root, 6, true), 1);
        output(6, SIDE);
        // Nur im Test: die Besitzergrenze absichtlich durchbrechen.
        let copied = {
            let mut lock = OWNER.lock().unwrap();
            let Candidate::Closing(c) = &lock.active(6).unwrap().files[0] else {
                panic!()
            };
            c.writer.try_clone().unwrap()
        };
        finish(6, SIDE);
        output(6, MAIN);
        finish(6, MAIN);
        copied.write_all_at(b"X", 1).unwrap();
        drop(copied);
        assert_eq!(ja2_save_candidate_pair(6, 1, 0), 1);
        abort(6);
        assert_eq!(begin(&root, 7, false), 1);
        output(7, MAIN);
        finish(7, MAIN);
        {
            let mut lock = OWNER.lock().unwrap();
            let g = lock.active(7).unwrap();
            let replacement = g.root.anonymous(0o400).unwrap();
            replacement.write_all_at(b"AB\0\0\0CD", 0).unwrap();
            let Candidate::Reviewed(c, expected) = &mut g.files[1] else {
                panic!()
            };
            assert_eq!(
                fs::read(descriptor(&c.pin)).unwrap(),
                fs::read(descriptor(&replacement)).unwrap()
            );
            // Nur die Inode-Nummer darf die Ablehnung erklären, nicht die Zeitstempel.
            let original_inode = stamp(&c.pin).unwrap().1;
            *expected = stamp(&replacement).unwrap();
            assert_ne!(original_inode, expected.1);
            expected.1 = original_inode;
            c.pin = replacement;
        }
        assert_eq!(ja2_save_candidate_pair(7, 1, 1), 1);
        abort(7);
        assert_eq!(begin(&root, 8, false), 1);
        output(8, MAIN);
        finish(8, MAIN);
        let moved = root.with_extension("moved");
        assert!(!moved.exists());
        fs::rename(&root, &moved).unwrap();
        symlink(&moved, &root).unwrap();
        assert_eq!(ja2_save_candidate_pair(8, 1, 1), 1);
        abort(8);
        assert_eq!(begin(&root, 9, false), 0);
        assert!(root.is_symlink());
        fs::remove_file(&root).unwrap();
        fs::rename(&moved, &root).unwrap();
        assert_eq!(begin(&root, 9, false), 1);
        output(9, MAIN);
        assert_eq!(ja2_save_candidate_close(9, MAIN), 0);
        assert_eq!(ja2_save_candidate_sync(9, MAIN), 0);
        abort(9);
        assert_eq!(begin(&root, 10, false), 1);
        output(10, MAIN);
        finish(10, MAIN);
        assert_eq!(ja2_save_candidate_open(10, SIDE), 0);
        assert_eq!(ja2_save_candidate_pair(10, 1, 1), 1);
        abort(10);
        assert_eq!(begin(&root, 11, false), 1);
        assert_eq!(ja2_save_candidate_open(11, MAIN), 1);
        assert_eq!(write(11, MAIN, 0, b"X"), 1);
        assert_eq!(ja2_save_candidate_prepare_close(11, MAIN, 2), 1);
        assert_eq!(ja2_save_candidate_sync(11, MAIN), 0);
        abort(11);
        assert!(same(&kept.metadata().unwrap(), &old.metadata().unwrap()));
        assert_eq!(fs::read(&old).unwrap(), b"old");
        assert!(dangling.is_symlink());
        fs::remove_file(old).unwrap();
        fs::remove_file(dangling).unwrap();
        fs::remove_dir(root).unwrap();
    }
}
