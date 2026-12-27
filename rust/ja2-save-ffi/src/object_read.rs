use ja2_core::save::object_read::{self, Host};
use ja2_core::save::IoAbort;
#[repr(C)]
pub struct Ja2ObjectReadReply {
    pub status: u32,
    pub value: u32,
}
#[repr(C)]
pub struct Ja2ObjectReadHost {
    pub context: *mut core::ffi::c_void,
    pub event: Option<unsafe extern "C" fn(*mut core::ffi::c_void, u8, u32) -> Ja2ObjectReadReply>,
}
struct Callback(Ja2ObjectReadHost);
impl Host for Callback {
    fn event(&mut self, action: u8, value: u32) -> Result<u32, IoAbort> {
        // SAFETY: Exklusiver synchroner Host; C++ sichert jede Ausnahme lokal.
        let reply = unsafe { (self.0.event.ok_or(IoAbort)?)(self.0.context, action, value) };
        if reply.status != 0 {
            Err(IoAbort)
        } else {
            Ok(reply.value)
        }
    }
}
/// # Safety
/// Kontext und Callback sind exklusiv bis zur Rückkehr gültig. Kein Unwinding
/// über die ABI; keine Speicherung oder zusätzliche Leihe der Engineobjekte.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_object_read(host: Ja2ObjectReadHost, kind: u8) -> u32 {
    if host.context.is_null() || host.event.is_none() || kind > 3 {
        return 2;
    }
    match object_read::read(&mut Callback(host), kind) {
        Ok(true) => 1,
        Ok(false) => 0,
        Err(IoAbort) => 2,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    unsafe extern "C" fn event(_: *mut core::ffi::c_void, _: u8, _: u32) -> Ja2ObjectReadReply {
        panic!("Nullhost darf nicht aufgerufen werden")
    }
    #[test]
    fn invalid_hosts_and_arguments_never_dispatch() {
        let mut byte = 0u8;
        let context = (&mut byte as *mut u8).cast();
        for kind in 0..4 {
            for host in [
                Ja2ObjectReadHost {
                    context: core::ptr::null_mut(),
                    event: Some(event),
                },
                Ja2ObjectReadHost {
                    context,
                    event: None,
                },
                Ja2ObjectReadHost {
                    context: core::ptr::null_mut(),
                    event: None,
                },
            ] {
                // SAFETY: Ungültige Hosts werden vor jedem Callback zurückgewiesen.
                assert_eq!(unsafe { ja2_save_object_read(host, kind) }, 2);
            }
        }
    }
}
