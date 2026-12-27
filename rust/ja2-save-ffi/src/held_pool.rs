use core::ffi::c_void;
use ja2_core::save::held_pool::{self, Abort, Action, Host, Reply};
#[repr(C)]
pub struct Ja2HeldPoolReply {
    pub status: u32,
    pub success: u32,
    pub position: u64,
    pub size: u64,
}
#[repr(C)]
pub struct Ja2HeldPoolHost {
    pub context: *mut c_void,
    pub event: Option<unsafe extern "C" fn(*mut c_void, u8) -> Ja2HeldPoolReply>,
}
struct Callback {
    context: *mut c_void,
    event: unsafe extern "C" fn(*mut c_void, u8) -> Ja2HeldPoolReply,
}
impl Host for Callback {
    fn event(&mut self, a: Action) -> Result<Reply, Abort> {
        let code = match a {
            Action::Reset => 0,
            Action::Free => 1,
            Action::Begin => 2,
            Action::Read => 3,
            Action::Commit => 4,
        };
        // SAFETY: Exklusiver synchroner Host, keine Speicherung über den Aufruf hinaus.
        let r = unsafe { (self.event)(self.context, code) };
        match r.status {
            0 => Ok(Reply {
                success: r.success != 0,
                position: r.position,
                size: r.size,
            }),
            1 => Err(Abort::Allocation),
            _ => Err(Abort::Exception),
        }
    }
}
/// Verbrauchender synchroner Host, Aktionen 0 Reset, 1 Free, 2 RAII-Beginn,
/// 3 Lesen, 4 Commit. Status 1 bad_alloc, 2 andere Exception.
/// Rückgabe 0 Ablehnung, 1 Erfolg, UINT32_MAX gespeicherte Ausnahme.
/// # Safety
/// Kontext und Callback exklusiv bis Rückkehr gültig; C++ besitzt alle Objekte
/// und die geliehenen Bytes. Kein Unwind über diese Grenze. Ausnahmen bleiben
/// im Host und werden nach Rückkehr in C++ erneut geworfen. Rust dereferenziert
/// den Kontext nicht und hält keine Referenzen auf native Vektorelemente.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_held_pool(
    selected: bool,
    version: u32,
    empty: bool,
    host: Ja2HeldPoolHost,
) -> u32 {
    let Some(event) = host.event else {
        return u32::MAX;
    };
    if host.context.is_null() {
        return u32::MAX;
    }
    held_pool::load(
        selected,
        version,
        empty,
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
    #[test]
    fn layout_and_missing_callback() {
        assert_eq!(core::mem::size_of::<Ja2HeldPoolReply>(), 24);
        assert_eq!(core::mem::offset_of!(Ja2HeldPoolReply, position), 8);
        assert_eq!(core::mem::offset_of!(Ja2HeldPoolReply, size), 16);
        // SAFETY: Kein Callback; der Export muss ohne Kontextzugriff abbrechen.
        unsafe {
            assert_eq!(
                ja2_save_held_pool(
                    true,
                    187,
                    false,
                    Ja2HeldPoolHost {
                        context: core::ptr::null_mut(),
                        event: None
                    }
                ),
                u32::MAX
            );
        }
    }
}
