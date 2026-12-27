use core::ffi::c_void;
use ja2_core::save::pool_write::{self, Action, Host, Reply};
use ja2_core::save::IoAbort;
#[repr(C)]
pub struct Ja2PoolWriteReply {
    pub status: u32,
    pub success: u32,
    pub length: i32,
}
#[repr(C)]
pub struct Ja2PoolWriteHost {
    pub context: *mut c_void,
    pub event: Option<unsafe extern "C" fn(*mut c_void, u8, u8, i32) -> Ja2PoolWriteReply>,
}
struct Callback(Ja2PoolWriteHost);
impl Host for Callback {
    fn event(&mut self, action: Action) -> Result<Reply, IoAbort> {
        let (code, pool, item) = match action {
            Action::Pages(block) => (0, block, 0),
            Action::Count(pool) => (1, pool, 0),
            Action::Length(pool) => (2, pool, 0),
            Action::Item(pool, item) => (3, pool, item),
        };
        // SAFETY: Exklusiver synchroner Host; Callback und Kontext wurden validiert.
        let r = unsafe { (self.0.event.ok_or(IoAbort)?)(self.0.context, code, pool, item) };
        if r.status != 0 {
            return Err(IoAbort);
        }
        Ok(Reply {
            success: r.success != 0,
            length: r.length,
        })
    }
}
/// Serialisiert zwei Seitenblöcke und neun Pools. 0 Fehler, 1 Erfolg,
/// UINT32_MAX gespeicherte Hostausnahme oder ungültiger Host.
/// # Safety
/// Kontext und Callback bleiben bis Rückkehr exklusiv gültig. Der Host fängt
/// Ausnahmen lokal ab. Keine Zeiger oder Objektleihen werden gespeichert.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_write(host: Ja2PoolWriteHost) -> u32 {
    if host.context.is_null() || host.event.is_none() {
        return u32::MAX;
    }
    pool_write::write(&mut Callback(host)).map_or(u32::MAX, u32::from)
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn null_hosts_and_layout() {
        assert_eq!(core::mem::size_of::<Ja2PoolWriteReply>(), 12);
        assert_eq!(core::mem::offset_of!(Ja2PoolWriteReply, length), 8);
        unsafe extern "C" fn never(_: *mut c_void, _: u8, _: u8, _: i32) -> Ja2PoolWriteReply {
            panic!("invalid callback");
        }
        for event in [
            None,
            Some(never as unsafe extern "C" fn(*mut c_void, u8, u8, i32) -> Ja2PoolWriteReply),
        ] {
            // SAFETY: Invalid context is rejected before use.
            assert_eq!(
                unsafe {
                    ja2_save_pool_write(Ja2PoolWriteHost {
                        context: core::ptr::null_mut(),
                        event,
                    })
                },
                u32::MAX
            );
        }
        let mut context = 0u8;
        // SAFETY: Missing callback is rejected before use.
        assert_eq!(
            unsafe {
                ja2_save_pool_write(Ja2PoolWriteHost {
                    context: (&mut context as *mut u8).cast(),
                    event: None,
                })
            },
            u32::MAX
        );
    }
}
