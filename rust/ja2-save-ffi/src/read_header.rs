use core::ffi::c_void;
use ja2_core::save::read_header::{self, Abort, Action, Host, Reply};
pub const JA2_READ_HEADER_ERROR: u32 = u32::MAX;
#[repr(C)]
pub struct Ja2ReadHeaderReply {
    pub status: u32,
    pub value: u32,
    pub count: u32,
}
#[repr(C)]
pub struct Ja2ReadHeaderHost {
    pub context: *mut c_void,
    pub event: Option<unsafe extern "C" fn(*mut c_void, u8, u8) -> Ja2ReadHeaderReply>,
}
struct Callback {
    context: *mut c_void,
    event: unsafe extern "C" fn(*mut c_void, u8, u8) -> Ja2ReadHeaderReply,
}
impl Host for Callback {
    fn event(&mut self, action: Action, slot: u8) -> Result<Reply, Abort> {
        let action = match action {
            Action::Zero => 0,
            Action::Slot => 1,
            Action::Name => 2,
            Action::Exists => 3,
            Action::Open => 4,
            Action::Read => 5,
            Action::Close => 6,
            Action::Validate => 7,
            Action::Vacate => 8,
            Action::Missing => 9,
        };
        // SAFETY: Der Export bindet Kontext und Callback ausschließlich synchron.
        let r = unsafe { (self.event)(self.context, action, slot) };
        match r.status {
            0 => Ok(Reply {
                value: r.value,
                count: r.count,
            }),
            1 => Err(Abort::Exception),
            _ => Err(Abort::Protocol),
        }
    }
}
/// Synchrone Kopflesesteuerung. Aktionen: 0 Nullsetzen, 1 Slot, 2 Name,
/// 3 Existenz, 4 Öffnen, 5 Lesen, 6 Abschluss, 7 Prüfen, 8 Platz frei, 9 Fehlt.
/// Antwortstatus 0 normal, 1 aufgefangene Exception, sonst Protokollfehler.
/// Slot liefert 0..254 oder UINT32_MAX; Exists/Open/Validate exakt 0/1;
/// Read liefert Boolean und Bytezahl getrennt; alle übrigen Antworten 0/0.
/// Close akzeptiert auch einen leeren Hosthandle; bereits geschlossene Handles
/// dürfen nicht erneut geschlossen werden. Exception stoppt jede Folgeaktion.
///
/// # Safety
/// Kontext und Callback leben exklusiv bis zur Rückkehr. Rust speichert oder
/// dereferenziert den Kontext nicht. Der Host besitzt Puffer und Handle.
/// Keine asynchronen Aufrufe und kein Unwind über diese ABI. C++ fängt jede
/// Exception lokal und wirft sie nach Rust-Rückkehr über exception_ptr erneut.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_read_header(size: u32, host: Ja2ReadHeaderHost) -> u32 {
    let Some(event) = host.event else {
        return JA2_READ_HEADER_ERROR;
    };
    if host.context.is_null() {
        return JA2_READ_HEADER_ERROR;
    }
    read_header::load(
        size,
        &mut Callback {
            context: host.context,
            event,
        },
    )
    .map_or(JA2_READ_HEADER_ERROR, u32::from)
}
#[cfg(test)]
mod tests {
    use super::*;
    struct State {
        calls: Vec<(u8, u8)>,
        fail: usize,
        reply: Ja2ReadHeaderReply,
    }
    unsafe extern "C" fn event(ctx: *mut c_void, a: u8, s: u8) -> Ja2ReadHeaderReply {
        // SAFETY: invoke bindet einen exklusiven State synchron.
        let h = unsafe { &mut *ctx.cast::<State>() };
        h.calls.push((a, s));
        if h.calls.len() == h.fail {
            return Ja2ReadHeaderReply {
                status: h.reply.status,
                value: h.reply.value,
                count: h.reply.count,
            };
        }
        Ja2ReadHeaderReply {
            status: 0,
            value: match a {
                1 => 248,
                3 | 4 | 5 | 7 => 1,
                _ => 0,
            },
            count: if a == 5 { 1580 } else { 0 },
        }
    }
    fn invoke(s: &mut State) -> u32 {
        // SAFETY: event wickelt nicht ab und speichert keine Referenz.
        unsafe {
            ja2_save_read_header(
                1580,
                Ja2ReadHeaderHost {
                    context: (s as *mut State).cast(),
                    event: Some(event),
                },
            )
        }
    }
    #[test]
    fn callbacks_and_invalid_replies() {
        for n in 1..=8 {
            for reply in [
                Ja2ReadHeaderReply {
                    status: 1,
                    value: 0,
                    count: 0,
                },
                Ja2ReadHeaderReply {
                    status: 2,
                    value: 0,
                    count: 0,
                },
            ] {
                let exception = reply.status == 1;
                let mut s = State {
                    calls: vec![],
                    fail: n,
                    reply,
                };
                assert_eq!(invoke(&mut s), JA2_READ_HEADER_ERROR);
                assert_eq!(
                    s.calls.len(),
                    n + usize::from(!exception && (n == 5 || n == 6))
                );
                s.fail = 0;
                s.calls.clear();
                assert_eq!(invoke(&mut s), 1);
                assert_eq!(
                    s.calls,
                    [
                        (0, 0),
                        (1, 0),
                        (2, 248),
                        (3, 248),
                        (4, 248),
                        (5, 248),
                        (6, 248),
                        (7, 248)
                    ]
                );
            }
        }
    }
    #[test]
    fn invalid_value_and_count_fields_close_only_owned_files() {
        for (n, value, count) in [
            (1, 1, 0),
            (2, 255, 0),
            (2, 248, 1),
            (3, 1, 0),
            (4, 2, 0),
            (5, 2, 0),
            (6, 2, 1580),
            (7, 1, 0),
            (8, 2, 0),
        ] {
            let mut s = State {
                calls: vec![],
                fail: n,
                reply: Ja2ReadHeaderReply {
                    status: 0,
                    value,
                    count,
                },
            };
            assert_eq!(invoke(&mut s), JA2_READ_HEADER_ERROR);
            assert_eq!(s.calls.len(), n + usize::from(n == 5 || n == 6));
            s.fail = 0;
            s.calls.clear();
            assert_eq!(invoke(&mut s), 1);
        }
    }
    #[test]
    fn null_host() {
        // SAFETY: Null wird vor dem Callback abgelehnt.
        assert_eq!(
            unsafe {
                ja2_save_read_header(
                    1580,
                    Ja2ReadHeaderHost {
                        context: core::ptr::null_mut(),
                        event: Some(event),
                    },
                )
            },
            JA2_READ_HEADER_ERROR
        );
        // SAFETY: Ohne Callback erfolgt kein Zugriff.
        assert_eq!(
            unsafe {
                ja2_save_read_header(
                    1580,
                    Ja2ReadHeaderHost {
                        context: core::ptr::null_mut(),
                        event: None,
                    },
                )
            },
            JA2_READ_HEADER_ERROR
        );
    }
}
