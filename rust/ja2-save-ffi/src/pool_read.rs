use core::ffi::c_void;
use ja2_core::save::pool_read::{self, Action, Host, Reply};
use ja2_core::save::IoAbort;
#[repr(C)]
pub struct Ja2PoolReadReply {
    pub status: u32,
    pub success: u32,
    pub count: i32,
    pub action: u32,
    pub last: i32,
    pub slots: i32,
}
#[repr(C)]
pub struct Ja2PoolReadHost {
    pub context: *mut c_void,
    pub event: Option<unsafe extern "C" fn(*mut c_void, u8, u8, i32) -> Ja2PoolReadReply>,
}
struct Callback(Ja2PoolReadHost);
impl Host for Callback {
    fn event(&mut self, action: Action) -> Result<Reply, IoAbort> {
        let (code, pool, value) = match action {
            Action::Pages(block) => (0, block, 0),
            Action::Count(pool) => (1, pool, 0),
            Action::Repage(pool, last) => (2, pool, last),
            Action::Extent(pool, count) => (3, pool, count),
            Action::Resize(pool, slots) => (4, pool, slots),
            Action::Item(pool, item) => (5, pool, item),
        };
        // SAFETY: Validierter synchroner Callback; Kontext bleibt exklusiv beim C++-Host.
        let r = unsafe { (self.0.event.ok_or(IoAbort)?)(self.0.context, code, pool, value) };
        if r.status != 0 {
            return Err(IoAbort);
        }
        Ok(Reply {
            success: r.success != 0,
            count: r.count,
            action: r.action,
            last: r.last,
            slots: r.slots,
        })
    }
}
/// Zwei Seitenblöcke und neun Pools synchron lesen. 0 Fehler, 1 Erfolg,
/// UINT32_MAX gespeicherte C++-Ausnahme oder ungültiger Host.
/// # Safety
/// Kontext und Callback müssen bis Rückkehr exklusiv gültig bleiben. Der Host
/// besitzt alle nativen Objekte und fängt alle Ausnahmen vor Rückkehr ab.
/// Rust speichert keine Zeiger und leiht keine nativen Vektorelemente.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_pool_read(host: Ja2PoolReadHost) -> u32 {
    if host.context.is_null() || host.event.is_none() {
        return u32::MAX;
    }
    pool_read::read(&mut Callback(host)).map_or(u32::MAX, u32::from)
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn layout_and_null_hosts() {
        assert_eq!(core::mem::size_of::<Ja2PoolReadReply>(), 24);
        assert_eq!(core::mem::offset_of!(Ja2PoolReadReply, slots), 20);
        unsafe extern "C" fn never(_: *mut c_void, _: u8, _: u8, _: i32) -> Ja2PoolReadReply {
            panic!("null host invoked")
        }
        for event in [
            None,
            Some(never as unsafe extern "C" fn(*mut c_void, u8, u8, i32) -> Ja2PoolReadReply),
        ] {
            // SAFETY: Null context must be rejected before invoking the callback.
            assert_eq!(
                unsafe {
                    ja2_save_pool_read(Ja2PoolReadHost {
                        context: core::ptr::null_mut(),
                        event,
                    })
                },
                u32::MAX
            );
        }
    }
}
