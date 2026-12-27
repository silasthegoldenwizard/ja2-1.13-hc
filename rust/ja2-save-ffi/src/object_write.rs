use ja2_core::save::object_write::{self, Host};
use ja2_core::save::IoAbort;
#[repr(C)]
pub struct Ja2ObjectWriteReply {
    pub status: u32,
    pub value: u32,
}
#[repr(C)]
pub struct Ja2ObjectWriteHost {
    pub context: *mut core::ffi::c_void,
    pub event:
        Option<unsafe extern "C" fn(*mut core::ffi::c_void, u8, u32, u8) -> Ja2ObjectWriteReply>,
}
struct Callback(Ja2ObjectWriteHost);
impl Host for Callback {
    fn event(&mut self, action: u8, value: u32, map: bool) -> Result<u32, IoAbort> {
        // SAFETY: Exklusiver synchroner Host; C++ sichert jede Ausnahme lokal.
        let reply =
            unsafe { (self.0.event.ok_or(IoAbort)?)(self.0.context, action, value, map as u8) };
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
pub unsafe extern "C" fn ja2_save_object_write(host: Ja2ObjectWriteHost, kind: u8, map: u8) -> u32 {
    if host.context.is_null() || host.event.is_none() || kind > 3 || map > 1 {
        return 2;
    }
    match object_write::write(&mut Callback(host), kind, map != 0) {
        Ok(true) => 1,
        Ok(false) => 0,
        Err(IoAbort) => 2,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    unsafe extern "C" fn event(
        _: *mut core::ffi::c_void,
        _: u8,
        _: u32,
        _: u8,
    ) -> Ja2ObjectWriteReply {
        panic!("Nullhost darf nicht aufgerufen werden")
    }
    #[test]
    fn invalid_hosts_and_arguments_never_dispatch() {
        let mut byte = 0u8;
        let context = (&mut byte as *mut u8).cast();
        for kind in 0..4 {
            for host in [
                Ja2ObjectWriteHost {
                    context: core::ptr::null_mut(),
                    event: Some(event),
                },
                Ja2ObjectWriteHost {
                    context,
                    event: None,
                },
                Ja2ObjectWriteHost {
                    context: core::ptr::null_mut(),
                    event: None,
                },
            ] {
                // SAFETY: Ungültige Hosts werden vor jedem Callback zurückgewiesen.
                assert_eq!(unsafe { ja2_save_object_write(host, kind, 0) }, 2);
            }
        }
        for (kind, map) in [(4, 0), (255, 0), (0, 2), (0, 255)] {
            assert_eq!(
                unsafe {
                    ja2_save_object_write(
                        Ja2ObjectWriteHost {
                            context,
                            event: Some(event),
                        },
                        kind,
                        map,
                    )
                },
                2
            );
        }
    }
}
