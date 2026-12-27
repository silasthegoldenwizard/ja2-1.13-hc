use ja2_core::save::preflight_chain::{
    confirm_load_slot, event_prefix_plan, gate, handoff, header_flow, input_flow,
    inventory_init_plan, pool_route, prefix, step, tactical_clock_plan, teardown_plan,
};

/// Owned value with byte alignment and no padding or borrowed storage.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2EventPrefixPlan {
    pub next: [u8; 25],
}

#[no_mangle]
pub extern "C" fn ja2_save_event_prefix_plan() -> Ja2EventPrefixPlan {
    Ja2EventPrefixPlan {
        next: event_prefix_plan(),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_event_prefix_plan_confirm(candidate: Ja2EventPrefixPlan) -> u8 {
    u8::from(candidate.next == event_prefix_plan())
}

#[no_mangle]
pub extern "C" fn ja2_save_tactical_clock_plan() -> u64 {
    tactical_clock_plan()
}

#[no_mangle]
pub extern "C" fn ja2_save_tactical_clock_plan_confirm(candidate: u64) -> u8 {
    u8::from(candidate == tactical_clock_plan())
}

#[no_mangle]
pub extern "C" fn ja2_save_inventory_init_plan() -> u32 {
    inventory_init_plan()
}

#[no_mangle]
pub extern "C" fn ja2_save_inventory_init_plan_confirm(candidate: u32) -> u8 {
    u8::from(candidate == inventory_init_plan())
}

#[no_mangle]
pub extern "C" fn ja2_save_teardown_plan() -> u64 {
    teardown_plan()
}

#[no_mangle]
pub extern "C" fn ja2_save_teardown_plan_confirm(candidate: u64) -> u8 {
    u8::from(candidate == teardown_plan())
}

#[no_mangle]
pub extern "C" fn ja2_save_pool_route(selected: u8) -> u8 {
    pool_route(selected)
}

#[no_mangle]
pub extern "C" fn ja2_save_pool_route_confirm(selected: u8, candidate: u8) -> u8 {
    u8::from(candidate != 0 && pool_route(selected) == candidate)
}

#[no_mangle]
pub extern "C" fn ja2_save_handoff_step(
    total: u64,
    initial: u64,
    previous: u8,
    accepted: u8,
) -> u8 {
    handoff(total, initial, previous, accepted)
}

#[no_mangle]
pub extern "C" fn ja2_save_handoff_step_confirm(
    total: u64,
    initial: u64,
    previous: u8,
    accepted: u8,
    candidate: u8,
) -> u8 {
    u8::from(handoff(total, initial, previous, accepted) == candidate)
}

#[no_mangle]
pub extern "C" fn ja2_save_load_slot_confirm(id: i32, occupied: u8, candidate: u32) -> u8 {
    u8::from(confirm_load_slot(id, occupied, candidate))
}

#[no_mangle]
pub extern "C" fn ja2_save_input_flow(previous: u32, value: u32) -> u32 {
    input_flow(previous, value)
}

#[no_mangle]
pub extern "C" fn ja2_save_input_flow_confirm(previous: u32, value: u32, candidate: u32) -> u8 {
    u8::from(input_flow(previous, value) == candidate)
}

#[no_mangle]
pub extern "C" fn ja2_save_header_flow(previous: u32, value: u32) -> u32 {
    header_flow(previous, value)
}

#[no_mangle]
pub extern "C" fn ja2_save_header_flow_confirm(previous: u32, value: u32, candidate: u32) -> u8 {
    u8::from(header_flow(previous, value) == candidate)
}

#[no_mangle]
pub extern "C" fn ja2_save_gate_step(previous: u32, value: u32) -> u32 {
    gate(previous, value)
}

#[no_mangle]
pub extern "C" fn ja2_save_gate_step_confirm(previous: u32, value: u32, candidate: u32) -> u8 {
    u8::from(gate(previous, value) == candidate)
}

#[no_mangle]
pub extern "C" fn ja2_save_prefix_step(version: u32, previous: u8, accepted: u8) -> u8 {
    prefix(version, previous, accepted != 0)
}

#[no_mangle]
pub extern "C" fn ja2_save_prefix_step_confirm(
    version: u32,
    previous: u8,
    accepted: u8,
    candidate: u8,
) -> u8 {
    u8::from(prefix(version, previous, accepted != 0) == candidate)
}

#[no_mangle]
pub extern "C" fn ja2_save_chain_step(version: u32, previous: u8, accepted: u8) -> u8 {
    step(version, previous, accepted != 0)
}

#[no_mangle]
pub extern "C" fn ja2_save_chain_step_confirm(
    version: u32,
    previous: u8,
    accepted: u8,
    candidate: u8,
) -> u8 {
    u8::from(step(version, previous, accepted != 0) == candidate)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn event_prefix_plan_confirms_every_edge() {
        let plan = ja2_save_event_prefix_plan();
        assert_eq!(ja2_save_event_prefix_plan_confirm(plan), 1);
        for i in 0..plan.next.len() {
            for change in 1..=u8::MAX {
                let mut changed = plan;
                changed.next[i] ^= change;
                assert_eq!(ja2_save_event_prefix_plan_confirm(changed), 0);
            }
        }
    }

    #[test]
    fn tactical_clock_plan_confirms_every_edge() {
        let plan = ja2_save_tactical_clock_plan();
        assert_eq!(ja2_save_tactical_clock_plan_confirm(plan), 1);
        for edge in 0..16 {
            for change in 1..16 {
                let changed = plan ^ (change << (4 * edge));
                assert_eq!(ja2_save_tactical_clock_plan_confirm(changed), 0);
            }
        }
    }

    #[test]
    fn inventory_init_plan_confirms_both_halves_together() {
        let plan = ja2_save_inventory_init_plan();
        assert_eq!(ja2_save_inventory_init_plan_confirm(plan), 1);
        for half in 0..=u16::MAX {
            for shift in [0, 16] {
                let changed = plan ^ (u32::from(half) << shift);
                assert_eq!(
                    ja2_save_inventory_init_plan_confirm(changed),
                    u8::from(half == 0)
                );
            }
        }
    }

    #[test]
    fn teardown_plan_rejects_every_substitution() {
        let plan = ja2_save_teardown_plan();
        assert_eq!(ja2_save_teardown_plan_confirm(plan), 1);
        for i in 0..16 {
            for change in 1..16 {
                assert_eq!(
                    ja2_save_teardown_plan_confirm(plan ^ (change << (4 * i))),
                    0
                );
            }
        }
    }

    #[test]
    fn pool_route_only_confirms_the_original_selection() {
        for selected in 0..=255 {
            let route = ja2_save_pool_route(selected);
            for candidate in 0..=255 {
                let expected = matches!((selected, candidate), (0, 1) | (1, 2));
                assert_eq!(
                    ja2_save_pool_route_confirm(selected, candidate),
                    u8::from(expected)
                );
                if expected {
                    assert_eq!(route, candidate);
                }
            }
        }
    }

    #[test]
    fn handoff_confirms_only_original_step() {
        for (total, initial, previous, accepted, expected) in [
            (7, 8, 0, 1, 0),
            (8, 8, 0, 1, 1),
            (8, 8, 1, 1, 2),
            (8, 8, 2, 1, 3),
            (8, 8, 2, 0, 0),
        ] {
            assert_eq!(
                ja2_save_handoff_step(total, initial, previous, accepted),
                expected
            );
            for candidate in 0..=255 {
                assert_eq!(
                    ja2_save_handoff_step_confirm(total, initial, previous, accepted, candidate),
                    u8::from(candidate == expected)
                );
            }
        }
    }

    #[test]
    fn confirm_load_slot_original_inputs() {
        for (id, byte, candidate) in [
            (0, 1, u32::MAX),
            (0, 1, 1),
            (247, 0, 247),
            (248, 0, 0),
            (249, 1, 249),
            (-1, 1, 248),
            (247, 0, u32::MAX),
        ] {
            assert_eq!(ja2_save_load_slot_confirm(id, byte, candidate), 0);
            assert_eq!(ja2_save_load_slot_confirm(247, 255, 247), 1);
            assert_eq!(ja2_save_load_slot_confirm(248, 0, 248), 1);
        }
    }

    #[test]
    fn input_flow_confirms_original_inputs() {
        for previous in (0..=4).chain([u32::MAX]) {
            for value in [0, 1, 2, 0x7fff_ffff, 0x8000_0000, u32::MAX] {
                let action = ja2_save_input_flow(previous, value);
                assert_eq!(ja2_save_input_flow_confirm(previous, value, action), 1);
                assert_eq!(ja2_save_input_flow_confirm(previous, value, action ^ 1), 0);
            }
        }
    }

    #[test]
    fn header_flow_confirms_original_inputs() {
        for previous in (0..=5).chain([u32::MAX]) {
            for value in (0..=3).chain([u32::MAX]) {
                let result = ja2_save_header_flow(previous, value);
                assert_eq!(ja2_save_header_flow_confirm(previous, value, result), 1);
                assert_eq!(ja2_save_header_flow_confirm(previous, value, result ^ 1), 0);
            }
        }
    }

    #[test]
    fn preflight_gate_confirms_only_original_result() {
        for previous in [0, 10, 11, 12, 13, 14, 15, u32::MAX] {
            for value in (0..=6).chain([255, u32::MAX]) {
                let action = ja2_save_gate_step(previous, value);
                assert_eq!(ja2_save_gate_step_confirm(previous, value, action), 1);
                assert_eq!(ja2_save_gate_step_confirm(previous, value, action ^ 1), 0);
            }
        }
    }

    #[test]
    fn preflight_prefix_confirms_original_inputs() {
        for (version, expected) in [(186, 4), (187, 3), (188, 4)] {
            for accepted in 0..=u8::MAX {
                let next = if accepted == 0 { 0 } else { expected };
                assert_eq!(ja2_save_prefix_step(version, 2, accepted), next);
                for candidate in [0, 1, 3, 4, 6, 255] {
                    assert_eq!(
                        ja2_save_prefix_step_confirm(version, 2, accepted, candidate),
                        u8::from(candidate == next)
                    );
                }
            }
        }
    }

    #[test]
    fn preflight_chain_confirms_only_the_original_transition() {
        for accepted in 0..=u8::MAX {
            for previous in 0..=20 {
                let next = if accepted == 0 { 0 } else { previous + 1 };
                assert_eq!(ja2_save_chain_step(187, previous, accepted), next);
                for candidate in [0, 1, next, next + 1, 21, 255] {
                    assert_eq!(
                        ja2_save_chain_step_confirm(187, previous, accepted, candidate),
                        u8::from(candidate == next)
                    );
                }
            }
        }
    }
}
