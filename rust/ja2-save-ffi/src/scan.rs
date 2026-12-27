use core::ffi::c_void;
use ja2_core::save::scan::{self, Abort, Host};

pub const JA2_SCAN_OCCUPANCY: u8 = 1;
pub const JA2_SCAN_INVALIDATE_TIME: u8 = 2;
pub const JA2_SCAN_EXISTS: u8 = 3;
pub const JA2_SCAN_HEADER: u8 = 4;
pub const JA2_SCAN_TIME: u8 = 5;
pub const JA2_SCAN_ERROR: u32 = u32::MAX;

#[repr(C)]
pub struct Ja2ScanHost {
    pub context: *mut c_void,
    pub event: Option<unsafe extern "C" fn(*mut c_void, u8, u8, u8) -> u32>,
}
struct CallbackHost {
    context: *mut c_void,
    event: unsafe extern "C" fn(*mut c_void, u8, u8, u8) -> u32,
}
impl CallbackHost {
    fn call(&mut self, action: u8, index: u8, value: u8) -> Result<u32, Abort> {
        // SAFETY: Der Export bindet den Host ausschließlich synchron.
        let result = unsafe { (self.event)(self.context, action, index, value) };
        if result == JA2_SCAN_ERROR {
            Err(Abort)
        } else {
            Ok(result)
        }
    }
    fn ack(&mut self, action: u8, index: u8, value: u8) -> Result<(), Abort> {
        match self.call(action, index, value)? {
            0 => Ok(()),
            _ => Err(Abort),
        }
    }
    fn boolean(&mut self, action: u8, index: u8) -> Result<bool, Abort> {
        match self.call(action, index, 0)? {
            0 => Ok(false),
            1 => Ok(true),
            _ => Err(Abort),
        }
    }
}
impl Host for CallbackHost {
    fn occupancy(&mut self, id: u8, value: bool) -> Result<(), Abort> {
        self.ack(JA2_SCAN_OCCUPANCY, id, u8::from(value))
    }
    fn invalidate_time(&mut self, id: u8) -> Result<(), Abort> {
        self.ack(JA2_SCAN_INVALIDATE_TIME, id, 0)
    }
    fn exists(&mut self, id: u8) -> Result<bool, Abort> {
        self.boolean(JA2_SCAN_EXISTS, id)
    }
    fn header(&mut self, row: u8) -> Result<bool, Abort> {
        self.boolean(JA2_SCAN_HEADER, row)
    }
    fn modification_time(&mut self, id: u8) -> Result<(), Abort> {
        self.ack(JA2_SCAN_TIME, id, 0)
    }
}

/// mode 0 initialisiert die Liste, mode 1 sucht die erste vorhandene Datei.
/// Ergebnis: 0 falsch, 1 wahr, JA2_SCAN_ERROR bei ungültigen Werten/Abbruch.
/// Aktionen OCCUPANCY/INVALIDATE_TIME/TIME quittieren mit 0, EXISTS/HEADER
/// mit exakt 0 oder 1. Index ist bei HEADER relativ, sonst absolut (0..254).
///
/// # Safety
/// Der nichtleere Callback und Kontext müssen bis zur Rückkehr gültig sein.
/// Der Host besitzt seinen stack-lokalen Kontext exklusiv; Rust reicht ihn nur
/// opak durch, speichert und dereferenziert ihn nicht. Keine asynchronen Aufrufe,
/// kein Entweichen, kein Unwind über die ABI. C++ fängt Exceptions im Callback
/// und wirft dieselbe Exception erst nach Rückkehr erneut. Kein Rückfall.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_scan(mode: u8, start: u16, rows: u16, host: Ja2ScanHost) -> u32 {
    let Some(event) = host.event else {
        return JA2_SCAN_ERROR;
    };
    if host.context.is_null() || mode > 1 {
        return JA2_SCAN_ERROR;
    }
    let mut host = CallbackHost {
        context: host.context,
        event,
    };
    let result = if mode == 0 {
        scan::initialize(start, rows, &mut host).map(|()| true)
    } else {
        scan::any(start, rows, &mut host)
    };
    result.map_or(JA2_SCAN_ERROR, u32::from)
}

#[cfg(test)]
mod tests {
    use super::*;
    struct State {
        calls: usize,
        fail: usize,
        answer: u32,
    }
    unsafe extern "C" fn event(ctx: *mut c_void, action: u8, _index: u8, _value: u8) -> u32 {
        // SAFETY: run hält den exklusiven State bis zur Rückkehr am Leben.
        let state = unsafe { &mut *ctx.cast::<State>() };
        state.calls += 1;
        if state.calls == state.fail {
            return state.answer;
        }
        if action == JA2_SCAN_EXISTS || action == JA2_SCAN_HEADER {
            1
        } else {
            0
        }
    }
    fn run(s: &mut State, mode: u8, start: u16, rows: u16) -> u32 {
        // SAFETY: Der Callback wickelt nicht ab und behält keine Referenz.
        unsafe {
            ja2_save_scan(
                mode,
                start,
                rows,
                Ja2ScanHost {
                    context: (s as *mut State).cast(),
                    event: Some(event),
                },
            )
        }
    }
    #[test]
    fn invalid_inputs_have_no_effect() {
        let mut s = State {
            calls: 0,
            fail: 0,
            answer: 0,
        };
        for (m, a, b) in [(2, 0, 1), (0, 256, 0), (0, 254, 2), (1, 0, 256)] {
            assert_eq!(run(&mut s, m, a, b), JA2_SCAN_ERROR);
            assert_eq!(s.calls, 0);
        }
        // SAFETY: Null-Host wird vor dem Callback abgelehnt.
        assert_eq!(
            unsafe {
                ja2_save_scan(
                    0,
                    0,
                    1,
                    Ja2ScanHost {
                        context: core::ptr::null_mut(),
                        event: Some(event),
                    },
                )
            },
            JA2_SCAN_ERROR
        );
        // SAFETY: Ohne Callback erfolgt kein Zugriff.
        assert_eq!(
            unsafe {
                ja2_save_scan(
                    0,
                    0,
                    1,
                    Ja2ScanHost {
                        context: (&mut s as *mut State).cast(),
                        event: None,
                    },
                )
            },
            JA2_SCAN_ERROR
        );
        assert_eq!(run(&mut s, 1, 254, 1), 1);
        assert_eq!(s.calls, 1);
    }
    #[test]
    fn invalid_replies_abort_then_healthy_followup() {
        for fail in 1..=259 {
            for answer in [2, JA2_SCAN_ERROR] {
                let mut s = State {
                    calls: 0,
                    fail,
                    answer,
                };
                assert_eq!(run(&mut s, 0, 254, 1), JA2_SCAN_ERROR);
                assert_eq!(s.calls, fail);
                s.fail = 0;
                s.calls = 0;
                assert_eq!(run(&mut s, 0, 254, 1), 1);
                assert_eq!(s.calls, 259);
            }
        }
    }
}
