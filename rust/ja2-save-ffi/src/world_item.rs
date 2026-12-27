use ja2_core::save::world_item;
use ja2_core::save::IoAbort;
use std::mem::{align_of, offset_of, size_of};

#[repr(C)]
pub struct Ja2WorldItemFields {
    pub exists: u8,
    pub grid_no_le: [u8; 4],
    pub level: u8,
    pub flags_le: [u8; 2],
    pub render_z_height_above_level: i8,
    pub visible: i8,
    pub non_exist_chance: u8,
    pub soldier_id_le: [u8; 2],
}

#[repr(C)]
pub struct Ja2WorldItemWire {
    pub bytes: [u8; 18],
}

const _: () = {
    assert!(size_of::<Ja2WorldItemFields>() == 13);
    assert!(align_of::<Ja2WorldItemFields>() == 1);
    assert!(offset_of!(Ja2WorldItemFields, exists) == 0);
    assert!(offset_of!(Ja2WorldItemFields, grid_no_le) == 1);
    assert!(offset_of!(Ja2WorldItemFields, level) == 5);
    assert!(offset_of!(Ja2WorldItemFields, flags_le) == 6);
    assert!(offset_of!(Ja2WorldItemFields, render_z_height_above_level) == 8);
    assert!(offset_of!(Ja2WorldItemFields, visible) == 9);
    assert!(offset_of!(Ja2WorldItemFields, non_exist_chance) == 10);
    assert!(offset_of!(Ja2WorldItemFields, soldier_id_le) == 11);

    assert!(size_of::<Ja2WorldItemWire>() == 18);
    assert!(align_of::<Ja2WorldItemWire>() == 1);
    assert!(offset_of!(Ja2WorldItemWire, bytes) == 0);
};

#[no_mangle]
pub extern "C" fn ja2_save_world_item_encode(fields: Ja2WorldItemFields) -> Ja2WorldItemWire {
    Ja2WorldItemWire {
        bytes: world_item::encode(world_item::WorldItemHeader {
            exists: fields.exists,
            grid_no: i32::from_le_bytes(fields.grid_no_le),
            level: fields.level,
            flags: u16::from_le_bytes(fields.flags_le),
            render_z_height_above_level: fields.render_z_height_above_level,
            visible: fields.visible,
            non_exist_chance: fields.non_exist_chance,
            soldier_id: u16::from_le_bytes(fields.soldier_id_le),
        }),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_world_item_decode(wire: Ja2WorldItemWire) -> Ja2WorldItemFields {
    let item = world_item::decode(&wire.bytes);
    Ja2WorldItemFields {
        exists: item.exists,
        grid_no_le: item.grid_no.to_le_bytes(),
        level: item.level,
        flags_le: item.flags.to_le_bytes(),
        render_z_height_above_level: item.render_z_height_above_level,
        visible: item.visible,
        non_exist_chance: item.non_exist_chance,
        soldier_id_le: item.soldier_id.to_le_bytes(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn all_16_bit_patterns_survive_both_fields() {
        for value in 0..=u16::MAX {
            let flags_le = value.to_le_bytes();
            let soldier_id_le = (!value).to_le_bytes();
            let wire = ja2_save_world_item_encode(Ja2WorldItemFields {
                exists: 0xA5,
                grid_no_le: i32::MIN.to_le_bytes(),
                level: 0xE7,
                flags_le,
                render_z_height_above_level: -128,
                visible: 127,
                non_exist_chance: 0xF1,
                soldier_id_le,
            });

            let expected = [
                0xA5,
                0,
                0,
                0,
                0,
                0,
                0,
                0x80,
                0xE7,
                0,
                flags_le[0],
                flags_le[1],
                0x80,
                0x7F,
                0xF1,
                0,
                soldier_id_le[0],
                soldier_id_le[1],
            ];
            assert_eq!(wire.bytes, expected);

            let fields = ja2_save_world_item_decode(Ja2WorldItemWire { bytes: expected });
            assert_eq!(fields.exists, 0xA5);
            assert_eq!(fields.grid_no_le, [0, 0, 0, 0x80]);
            assert_eq!(fields.level, 0xE7);
            assert_eq!(fields.flags_le, flags_le);
            assert_eq!(fields.render_z_height_above_level, -128);
            assert_eq!(fields.visible, 127);
            assert_eq!(fields.non_exist_chance, 0xF1);
            assert_eq!(fields.soldier_id_le, soldier_id_le);
        }
    }
}

#[repr(C)]
pub struct Ja2WorldIoReply {
    pub status: u32,
    pub success: u32,
    pub value: u32,
}
#[repr(C)]
pub struct Ja2WorldIoHost {
    pub context: *mut core::ffi::c_void,
    pub event: Option<unsafe extern "C" fn(*mut core::ffi::c_void, u8) -> Ja2WorldIoReply>,
}
struct IoCallback(Ja2WorldIoHost);
impl world_item::IoHost for IoCallback {
    fn event(&mut self, action: u8) -> Result<(bool, u32), IoAbort> {
        // SAFETY: Validierter exklusiver Kontext; Host fängt Ausnahmen synchron ab.
        let reply = unsafe { (self.0.event.ok_or(IoAbort)?)(self.0.context, action) };
        if reply.status != 0 {
            return Err(IoAbort);
        }
        Ok((reply.success != 0, reply.value))
    }
}
/// Steuert Weltgegenstand-I/O ohne Speicherung von Hostleihen.
/// # Safety
/// Kontext und Callback müssen exklusiv bis zur Rückkehr gültig bleiben.
/// Hostausnahmen dürfen die ABI nicht überschreiten.
#[no_mangle]
pub unsafe extern "C" fn ja2_save_world_io(host: Ja2WorldIoHost, source: u8) -> u32 {
    if host.context.is_null() || host.event.is_none() || source > 2 {
        return u32::MAX;
    }
    world_item::io(&mut IoCallback(host), source).map_or(u32::MAX, u32::from)
}

#[cfg(test)]
mod io_ffi_tests {
    use super::*;
    #[test]
    fn io_null_hosts_and_invalid_source() {
        unsafe extern "C" fn never(_: *mut core::ffi::c_void, _: u8) -> Ja2WorldIoReply {
            unreachable!("invalid host must not be called")
        }
        let mut byte = 0u8;
        let context = (&mut byte as *mut u8).cast();
        for (context, event, source) in [
            (
                core::ptr::null_mut(),
                Some(never as unsafe extern "C" fn(_, _) -> _),
                0,
            ),
            (context, None, 1),
            (context, Some(never as unsafe extern "C" fn(_, _) -> _), 3),
        ] {
            // SAFETY: Invalid arguments are rejected without dereferencing context.
            assert_eq!(
                unsafe { ja2_save_world_io(Ja2WorldIoHost { context, event }, source) },
                u32::MAX
            );
        }
        assert_eq!(size_of::<Ja2WorldIoReply>(), 12);
        assert_eq!(offset_of!(Ja2WorldIoReply, value), 8);
    }
}
