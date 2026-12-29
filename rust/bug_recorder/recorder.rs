use std::cell::RefCell;
use std::collections::VecDeque;
#[cfg(not(test))]
use std::ffi::{c_char, c_void, CStr, CString, OsStr};
use std::fs::{self, DirBuilder, File};
use std::io::{self, BufWriter, Read, Seek, Write};
#[cfg(not(test))]
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::DirBuilderExt;
use std::path::Path;
use std::time::{Instant, SystemTime, UNIX_EPOCH};

const LIMIT: usize = 16384;
const WINDOW: u64 = 120_000;
const NAMES: [&str; 6] = ["frames", "key", "button", "motion", "wheel", "screen"];

#[derive(Default)]
struct History {
    rows: VecDeque<(u64, usize, [i32; 3], u32)>,
    screen: Option<u32>,
    motion: Option<u64>,
    frames: i32,
    start: u64,
    dropped: u64,
}

impl History {
    fn trim(&mut self, now: u64) {
        while self.rows.front().is_some_and(|r| now - r.0 > WINDOW) {
            self.rows.pop_front();
        }
    }

    fn push(&mut self, now: u64, kind: usize, data: [i32; 3], screen: u32) {
        self.trim(now);
        if self.rows.len() == LIMIT {
            self.rows.pop_front();
            self.dropped += 1;
        }
        self.rows.push_back((now, kind, data, screen));
    }

    fn event(&mut self, now: u64, kind: usize, data: [i32; 3], screen: u32) {
        if self.screen != Some(screen) {
            self.push(now, 5, [0; 3], screen);
            self.screen = Some(screen);
        }
        if kind == 0 {
            self.frames += 1;
            let elapsed = now - self.start;
            if elapsed >= 1000 {
                self.push(now, 0, [self.frames, elapsed as i32, 0], screen);
                self.frames = 0;
                self.start = now;
            }
        } else {
            if kind == 3 {
                if self.motion.is_some_and(|t| now - t < 50) {
                    return;
                }
                self.motion = Some(now);
            }
            self.push(now, kind, data, screen);
        }
    }
}

thread_local! {
    static SESSION: (Instant, RefCell<History>) = (Instant::now(), RefCell::default());
}

#[no_mangle]
pub extern "C" fn recorder_event(kind: u32, a: i32, b: i32, c: i32, screen: u32) {
    let _ = std::panic::catch_unwind(|| {
        SESSION.with(|(clock, state)| {
            state.borrow_mut().event(
                clock.elapsed().as_millis() as u64,
                kind as usize,
                [a, b, c],
                screen,
            );
        })
    });
}

fn tail(profile: &Path, out: &Path, name: &str) -> io::Result<()> {
    let path = profile.join(name);
    if !path.symlink_metadata()?.is_file() {
        return Ok(());
    }
    let mut input = File::open(path)?;
    let len = input.metadata()?.len();
    input.seek(io::SeekFrom::Start(len.saturating_sub(65536)))?;
    let mut dest = File::create(out.join(name.replace('\\', "_")))?;
    io::copy(&mut input.take(65536), &mut dest)?;
    Ok(())
}

struct Snapshot {
    screen: u32,
    x: i32,
    y: i32,
    z: i32,
    seconds: u32,
    cpu: i64,
    rss: i64,
}

fn save(profile: &Path, s: Snapshot, image: impl FnOnce(&Path) -> bool) -> io::Result<i32> {
    let root = profile.join("BugReports");
    let mut private = DirBuilder::new();
    private.mode(0o700);
    if !root.exists() {
        private.create(&root)?;
    }
    if !root.symlink_metadata()?.is_dir() {
        return Err(io::ErrorKind::InvalidInput.into());
    }
    if root.read_dir()?.take(100).count() >= 100 {
        return Ok(3);
    }
    let time = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap_or_default()
        .as_millis();
    let name = format!("JA2-{time}-{}", std::process::id());
    let work = root.join(format!(".{name}.tmp"));
    private.create(&work)?;
    let result = (|| {
        let mut events = BufWriter::new(File::create(work.join("events.jsonl"))?);
        let (now, dropped) = SESSION.with(|(clock, state)| -> io::Result<_> {
            let now = clock.elapsed().as_millis() as u64;
            let mut h = state.borrow_mut();
            h.trim(now);
            for (ms, kind, data, screen) in &h.rows {
                writeln!(
                    events,
                    r#"{{"ms":{ms},"event":"{}","data":{data:?},"screen":{screen}}}"#,
                    NAMES[*kind]
                )?;
            }
            events.flush()?;
            Ok((now, h.dropped))
        })?;
        let png = work.join("screenshot.png");
        let ok = image(&png);
        if !ok {
            let _ = fs::remove_file(png);
        }
        for log in [
            "LiveLog.txt",
            "debug.txt",
            "iniErrorReport.log",
            r"Logs\AI_Decisions.txt",
            r"Logs\QuestInfo.txt",
        ] {
            let _ = tail(profile, &work, log);
        }
        let Snapshot {
            screen,
            x,
            y,
            z,
            seconds,
            cpu,
            rss,
        } = s;
        fs::write(
            work.join("report.json"),
            format!(
                r#"{{"unix_ms":{time},"session_ms":{now},"screen":{screen},"sector":[{x},{y},{z}],"world_seconds":{seconds},"cpu_ms":{cpu},"peak_rss_kib":{rss},"screenshot":{ok},"dropped_total":{dropped},"build":{}}}"#,
                option_env!("JA2_BUILD").unwrap_or("null")
            ),
        )?;
        fs::write(work.join("summary.txt"),format!("JA2 · {name}\nBildschirm {screen}, Sektor ({x}, {y}, {z}), Spielzeit {seconds} s\nEinzelbild: {ok} · CPU {cpu} ms · RAM-Spitze {rss} KiB\n"))?;
        fs::write(work.join("comment.txt"), "")?;
        fs::rename(&work, root.join(name))?;
        Ok(if ok { 1 } else { 2 })
    })();
    if result.is_err() {
        let _ = fs::remove_dir_all(work);
    }
    result
}

#[cfg(not(test))]
extern "C" {
    fn recorder_image(window: *mut c_void, path: *const c_char) -> bool;
}

#[cfg(not(test))]
#[no_mangle]
pub unsafe extern "C" fn recorder_save(
    profile: *const c_char,
    window: *mut c_void,
    screen: u32,
    x: i32,
    y: i32,
    z: i32,
    seconds: u32,
    cpu: i64,
    rss: i64,
) -> i32 {
    // The adapter lends argv storage and the focused SDL window for this synchronous call only.
    std::panic::catch_unwind(|| {
        let profile = Path::new(OsStr::from_bytes(
            unsafe { CStr::from_ptr(profile) }.to_bytes(),
        ));
        save(
            profile,
            Snapshot {
                screen,
                x,
                y,
                z,
                seconds,
                cpu,
                rss,
            },
            |file| {
                CString::new(file.as_os_str().as_bytes())
                    .is_ok_and(|p| unsafe { recorder_image(window, p.as_ptr()) })
            },
        )
        .unwrap_or(0)
    })
    .unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn bounded() {
        let mut h = History::default();
        for ms in 0..LIMIT as u64 + 1 {
            h.event(ms, 1, [0; 3], 2);
        }
        assert_eq!((h.rows.len(), h.dropped), (LIMIT, 2));
        h.trim(WINDOW + LIMIT as u64);
        assert_eq!(h.rows.len(), 1);
        h.trim(WINDOW + LIMIT as u64 + 1);
        assert!(h.rows.is_empty());
    }
    #[test]
    fn motion_and_frames() {
        let mut h = History::default();
        for ms in 0..=1000 {
            h.event(ms, 3, [0; 3], 1);
            h.event(ms, 0, [0; 3], 1);
        }
        assert_eq!(h.rows.len(), 23);
        assert_eq!(h.rows.back().unwrap().2, [1001, 1000, 0]);
    }
    #[test]
    fn partial_report_and_limits() {
        let p = std::env::temp_dir().join(format!("ja2-rec-test-{}", std::process::id()));
        fs::create_dir(&p).unwrap();
        let s = || Snapshot {
            screen: 1,
            x: 0,
            y: 0,
            z: 0,
            seconds: 0,
            cpu: 0,
            rss: 0,
        };
        fs::write(p.join("debug.txt"), vec![1; 90000]).unwrap();
        assert_eq!(save(&p, s(), |_| false).unwrap(), 2);
        let root = p.join("BugReports");
        let d = root.read_dir().unwrap().next().unwrap().unwrap().path();
        assert_eq!(d.join("debug.txt").metadata().unwrap().len(), 65536);
        for i in 1..100 {
            fs::create_dir(root.join(i.to_string())).unwrap();
        }
        assert_eq!(save(&p, s(), |_| true).unwrap(), 3);
        fs::remove_dir_all(p).unwrap();
    }
}
