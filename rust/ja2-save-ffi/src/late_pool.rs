use core::ffi::c_void;
use ja2_core::save::late_pool::{self, Abort, Action, Host};
#[repr(C)]
pub struct Ja2LatePoolReply {
    pub status: u32,
    pub success: u32,
}
#[repr(C)]
pub struct Ja2LatePoolHost {
    pub context: *mut c_void,
    pub event: Option<unsafe extern "C" fn(*mut c_void, u8) -> Ja2LatePoolReply>,
}
struct Callback {
    context: *mut c_void,
    event: unsafe extern "C" fn(*mut c_void, u8) -> Ja2LatePoolReply,
}
impl Host for Callback {
    fn event(&mut self, a: Action) -> Result<bool, Abort> {
        let code = match a {
            Action::Reset => 0,
            Action::Path => 1,
            Action::Open => 2,
            Action::Free => 3,
            Action::Begin => 4,
            Action::Read => 5,
            Action::Close => 6,
            Action::Commit => 7,
        };
        // SAFETY: Synchroner exklusiver Host, keine Speicherung oder Dereferenzierung des Kontexts.
        let r = unsafe { (self.event)(self.context, code) };
        match r.status {
            0 => Ok(r.success != 0),
            1 => Err(Abort::Allocation),
            _ => Err(Abort::Exception),
        }
    }
}
/// Aktionen 0 Reset, 1 Pfad, 2 Öffnen, 3 Freigeben, 4 RAII-Beginn,
/// 5 Lesen, 6 Schluss, 7 Commit. Status 1 bad_alloc, 2 andere Ausnahme.
/// Ergebnis 0 Ablehnung, 1 Erfolg, UINT32_MAX gespeicherte Ausnahme.
/// # Safety
/// Kontext und Callback müssen exklusiv synchron gültig bleiben. C++ hält alle
/// Ressourcen und Ausnahmen; kein Unwind über die ABI, keine Referenzspeicherung.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_late_pool(host: Ja2LatePoolHost) -> u32 {
    let Some(event) = host.event else {
        return u32::MAX;
    };
    if host.context.is_null() {
        return u32::MAX;
    }
    late_pool::load(&mut Callback {
        context: host.context,
        event,
    })
    .map_or(u32::MAX, u32::from)
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn null_hosts_and_layout() {
        assert_eq!(core::mem::size_of::<Ja2LatePoolReply>(), 8);
        assert_eq!(core::mem::offset_of!(Ja2LatePoolReply, success), 4);
        unsafe extern "C" fn unreachable(_: *mut c_void, _: u8) -> Ja2LatePoolReply {
            panic!("Nullhost aufgerufen")
        }
        for event in [
            None,
            Some(unreachable as unsafe extern "C" fn(*mut c_void, u8) -> Ja2LatePoolReply),
        ] {
            // SAFETY: Nullkontext muss vor dem Callback abgewiesen werden.
            assert_eq!(
                unsafe {
                    ja2_save_late_pool(Ja2LatePoolHost {
                        context: core::ptr::null_mut(),
                        event,
                    })
                },
                u32::MAX
            );
        }
    }
}
