use core::ffi::c_void;
use ja2_core::save::pool_capture::{self, Abort, Action, Host, Reply};

#[no_mangle]
pub extern "C" fn ja2_save_pool_step(field: u8, value: u32) -> u8 {
    pool_capture::selection_step(field, value).map_or(u8::MAX, u8::from)
}

#[no_mangle]
pub extern "C" fn ja2_save_pool_step_confirm(field: u8, value: u32, candidate: u8) -> u8 {
    u8::from(pool_capture::selection_step(field, value).map(u8::from) == Some(candidate))
}

#[test]
fn pool_step_boundaries() {
    for (field, value, expected) in [
        (0, 187, 1),
        (0, 443, 0),
        (1, 0, 1),
        (1, 2, 0),
        (2, 128, 1),
        (3, 255, 1),
        (3, 0, 0),
    ] {
        assert_eq!(ja2_save_pool_step(field, value), expected);
        for candidate in 0..=255 {
            assert_eq!(
                ja2_save_pool_step_confirm(field, value, candidate),
                u8::from(candidate == expected)
            );
        }
    }
    assert_eq!(ja2_save_pool_step(4, 0), 255);
    assert_eq!(ja2_save_pool_step_confirm(4, 0, 255), 0);
}

#[repr(C)]
pub struct Ja2PoolCaptureReply {
    pub status: u32,
    pub value: u64,
    pub count: u64,
    pub position: u64,
}
#[repr(C)]
pub struct Ja2PoolCaptureHost {
    pub context: *mut c_void,
    pub event: Option<unsafe extern "C" fn(*mut c_void, u8, u64) -> Ja2PoolCaptureReply>,
}
struct Callback {
    context: *mut c_void,
    event: unsafe extern "C" fn(*mut c_void, u8, u64) -> Ja2PoolCaptureReply,
}
impl Host for Callback {
    fn event(&mut self, a: Action, n: u64) -> Result<Reply, Abort> {
        let a = match a {
            Action::Reset => 0,
            Action::Name => 1,
            Action::Exists => 2,
            Action::Open => 3,
            Action::Extent => 4,
            Action::Read => 5,
            Action::Append => 6,
            Action::Close => 7,
            Action::Span => 8,
            Action::Publish => 9,
        };
        // SAFETY: Der Export bindet einen synchronen, exklusiven Host für diesen Aufruf.
        let r = unsafe { (self.event)(self.context, a, n) };
        match r.status {
            0 => Ok(Reply {
                value: r.value,
                count: r.count,
                position: r.position,
            }),
            1 => Err(Abort::Allocation),
            2 => Err(Abort::Exception),
            _ => Err(Abort::Protocol),
        }
    }
}
/// Indexlose Aufnahme. Aktionen: 0 Reset, 1 Name(slot), 2 Exists, 3 Open,
/// 4 Extent, 5 Read(n), 6 Append(n), 7 Close, 8 Span, 9 Publish(used).
/// Status: 0 normal, 1 bad_alloc, 2 andere Exception, sonst Protokollfehler.
/// Extent liefert bool/volle u64-Länge/Position; Read bool/Anzahl/0;
/// Exists/Open bool/0/0, Span Verbrauch/0/0, andere Aktionen 0/0/0.
/// Rückgabe 0 Ablehnung, 1 Erfolg (auch späte Wahl), UINT32_MAX Abbruch.
/// Eine Publikation von 0 bedeutet ausgewählte Abwesenheit. Close markiert
/// den Handle vor dem Zugriff als abgeschlossen und toleriert einen Nullhandle.
///
/// # Safety
/// Kontext und Callback müssen exklusiv bis zur Rückkehr leben. Rust weder
/// dereferenziert noch speichert den Kontext. Der Host hält Datei und Bytes,
/// kopiert ausschließlich vollständige Blöcke und gibt keine Vektorreferenz
/// über Wachstum heraus. Kein Unwind über FFI: C++ hält exception_ptr und wirft
/// erst nach Rückkehr. Fehler beim Close ersetzen die vorherige Exception.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_capture(slot: u8, host: Ja2PoolCaptureHost) -> u32 {
    let Some(event) = host.event else {
        return u32::MAX;
    };
    if host.context.is_null() {
        return u32::MAX;
    }
    pool_capture::capture(
        slot,
        &mut Callback {
            context: host.context,
            event,
        },
    )
    .map_or(u32::MAX, u32::from)
}
#[cfg(test)]
mod tests {
    use super::*;
    struct State {
        calls: Vec<(u8, u64)>,
        have: u64,
        selected: bool,
    }
    unsafe extern "C" fn event(p: *mut c_void, a: u8, n: u64) -> Ja2PoolCaptureReply {
        // SAFETY: Der Test leiht State exklusiv für den synchronen Aufruf.
        let s = unsafe { &mut *p.cast::<State>() };
        s.calls.push((a, n));
        let mut r = Ja2PoolCaptureReply {
            status: 0,
            value: 0,
            count: 0,
            position: 0,
        };
        match a {
            0 => {
                s.have = 0;
                s.selected = false;
            }
            2 | 3 => r.value = 1,
            4 => {
                r.value = 1;
                r.count = 16385;
            }
            5 => {
                r.value = 1;
                r.count = n;
            }
            6 => s.have += n,
            8 => r.value = 13782,
            9 => {
                s.have = n;
                s.selected = true;
            }
            _ => {}
        }
        r
    }
    #[test]
    fn exact_abi_and_null_hosts() {
        let mut s = State {
            calls: vec![],
            have: 0,
            selected: false,
        };
        for _ in 0..2 {
            s.calls.clear();
            // SAFETY: State und Callback bleiben bis Rückkehr gültig und exklusiv.
            let result = unsafe {
                ja2_save_pool_capture(
                    254,
                    Ja2PoolCaptureHost {
                        context: (&mut s as *mut State).cast(),
                        event: Some(event),
                    },
                )
            };
            assert_eq!(result, 1);
            assert_eq!(s.have, 13782);
            assert!(s.selected);
            assert_eq!(
                s.calls,
                [
                    (0, 0),
                    (1, 254),
                    (2, 0),
                    (3, 0),
                    (4, 0),
                    (5, 16384),
                    (6, 16384),
                    (5, 1),
                    (6, 1),
                    (7, 0),
                    (8, 0),
                    (9, 13782)
                ]
            );
        }
        let previous = s.calls.clone();
        // SAFETY: Nullhosts müssen ohne Aufruf des Callbacks zurückkehren.
        unsafe {
            assert_eq!(
                ja2_save_pool_capture(
                    0,
                    Ja2PoolCaptureHost {
                        context: core::ptr::null_mut(),
                        event: Some(event)
                    }
                ),
                u32::MAX
            );
            assert_eq!(
                ja2_save_pool_capture(
                    0,
                    Ja2PoolCaptureHost {
                        context: (&mut s as *mut State).cast(),
                        event: None
                    }
                ),
                u32::MAX
            );
        }
        assert_eq!(s.calls, previous);
    }
}
