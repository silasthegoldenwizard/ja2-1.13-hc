use ja2_core::save::preflight_chain::{
    confirm_load_slot, description_plan, event_prefix_plan, gate, group_maps_plan, handoff,
    header_flow, header_sector_plan, header_state_plan, input_flow, inventory_init_plan,
    key_mines_plan, load_return_plan, pool_route, prefix, quest_npc_plan, save_entry_plan,
    save_return_plan, section_final_plan, soldier_mail_plan, step, tactical_clock_plan,
    teardown_plan, writer_campaign_plan, writer_combat_plan, writer_fixed_plan, writer_laptop_plan,
    writer_militia_plan, writer_postal_plan, writer_prefix_plan, writer_quest_plan,
    writer_tables_plan, writer_tail_plan,
};

/// Five source/length triples, confirmed before SaveGame effects.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2WriterTablesPlan {
    pub pieces: [u8; 15],
}

#[no_mangle]
pub extern "C" fn ja2_save_writer_tables_plan() -> Ja2WriterTablesPlan {
    Ja2WriterTablesPlan {
        pieces: writer_tables_plan(),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_writer_tables_plan_confirm(candidate: Ja2WriterTablesPlan) -> u8 {
    u8::from(candidate.pieces == writer_tables_plan())
}

/// Nine source/length triples, confirmed before SaveGame effects.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2WriterFixedPlan {
    pub pieces: [u8; 27],
}

#[no_mangle]
pub extern "C" fn ja2_save_writer_fixed_plan() -> Ja2WriterFixedPlan {
    Ja2WriterFixedPlan {
        pieces: writer_fixed_plan(),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_writer_fixed_plan_confirm(candidate: Ja2WriterFixedPlan) -> u8 {
    u8::from(candidate.pieces == writer_fixed_plan())
}

/// Header through clock, confirmed before SaveGame effects.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2WriterPrefixPlan {
    pub next: [u8; 13],
}

#[no_mangle]
pub extern "C" fn ja2_save_writer_prefix_plan() -> Ja2WriterPrefixPlan {
    Ja2WriterPrefixPlan {
        next: writer_prefix_plan(),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_writer_prefix_plan_confirm(candidate: Ja2WriterPrefixPlan) -> u8 {
    u8::from(candidate.next == writer_prefix_plan())
}

/// Strategic events through strategic map, confirmed before SaveGame effects.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2WriterLaptopPlan {
    pub next: [u8; 31],
}

#[no_mangle]
pub extern "C" fn ja2_save_writer_laptop_plan() -> Ja2WriterLaptopPlan {
    Ja2WriterLaptopPlan {
        next: writer_laptop_plan(),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_writer_laptop_plan_confirm(candidate: Ja2WriterLaptopPlan) -> u8 {
    u8::from(candidate.next == writer_laptop_plan())
}

/// Underground sectors through NPCs, confirmed before SaveGame effects.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2WriterQuestPlan {
    pub next: [u8; 30],
}

#[no_mangle]
pub extern "C" fn ja2_save_writer_quest_plan() -> Ja2WriterQuestPlan {
    Ja2WriterQuestPlan {
        next: writer_quest_plan(),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_writer_quest_plan_confirm(candidate: Ja2WriterQuestPlan) -> u8 {
    u8::from(candidate.next == writer_quest_plan())
}

/// Key table through militia movement, confirmed before SaveGame effects.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2WriterMilitiaPlan {
    pub next: [u8; 32],
}

#[no_mangle]
pub extern "C" fn ja2_save_writer_militia_plan() -> Ja2WriterMilitiaPlan {
    Ja2WriterMilitiaPlan {
        next: writer_militia_plan(),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_writer_militia_plan_confirm(candidate: Ja2WriterMilitiaPlan) -> u8 {
    u8::from(candidate.next == writer_militia_plan())
}

/// Bullets through watched locations, confirmed before SaveGame effects.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2WriterCombatPlan {
    pub next: [u8; 31],
}

#[no_mangle]
pub extern "C" fn ja2_save_writer_combat_plan() -> Ja2WriterCombatPlan {
    Ja2WriterCombatPlan {
        next: writer_combat_plan(),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_writer_combat_plan_confirm(candidate: Ja2WriterCombatPlan) -> u8 {
    u8::from(candidate.next == writer_combat_plan())
}

/// Cursor through shipment list, confirmed before SaveGame effects.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2WriterPostalPlan {
    pub next: [u8; 30],
}

#[no_mangle]
pub extern "C" fn ja2_save_writer_postal_plan() -> Ja2WriterPostalPlan {
    Ja2WriterPostalPlan {
        next: writer_postal_plan(),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_writer_postal_plan_confirm(candidate: Ja2WriterPostalPlan) -> u8 {
    u8::from(candidate.next == writer_postal_plan())
}

/// Confirm all actions before the first SaveGame effect.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2WriterCampaignPlan {
    pub next: [u8; 22],
}

#[no_mangle]
pub extern "C" fn ja2_save_writer_campaign_plan() -> Ja2WriterCampaignPlan {
    Ja2WriterCampaignPlan {
        next: writer_campaign_plan(),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_writer_campaign_plan_confirm(candidate: Ja2WriterCampaignPlan) -> u8 {
    u8::from(candidate.next == writer_campaign_plan())
}

/// Value-only writer actions. No file or callback crosses this interface.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2WriterTailPlan {
    pub next: [u8; 11],
}

#[no_mangle]
pub extern "C" fn ja2_save_writer_tail_plan() -> Ja2WriterTailPlan {
    Ja2WriterTailPlan {
        next: writer_tail_plan(),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_writer_tail_plan_confirm(candidate: Ja2WriterTailPlan) -> u8 {
    u8::from(candidate.next == writer_tail_plan())
}

/// Both exits are confirmed together before SaveGame has side effects.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2SaveReturnPlan {
    /// Terminal slots 10 and 22 hold the excluded resume screen for success and failure.
    pub next: [u8; 25],
}

#[no_mangle]
pub extern "C" fn ja2_save_return_plan() -> Ja2SaveReturnPlan {
    Ja2SaveReturnPlan {
        next: save_return_plan(),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_return_plan_confirm(candidate: Ja2SaveReturnPlan) -> u8 {
    u8::from(candidate.next == save_return_plan())
}

/// All sector choices are confirmed before native state is read.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2HeaderSectorPlan {
    pub next: [u8; 27],
}

#[no_mangle]
pub extern "C" fn ja2_save_header_sector_plan() -> Ja2HeaderSectorPlan {
    Ja2HeaderSectorPlan {
        next: header_sector_plan(),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_header_sector_plan_confirm(candidate: Ja2HeaderSectorPlan) -> u8 {
    u8::from(candidate.next == header_sector_plan())
}

/// The caller's text and capacity stay native.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2DescriptionPlan {
    pub next: [u8; 9],
}

#[no_mangle]
pub extern "C" fn ja2_save_description_plan(id: i32) -> Ja2DescriptionPlan {
    Ja2DescriptionPlan {
        next: description_plan(id),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_description_plan_confirm(id: i32, candidate: Ja2DescriptionPlan) -> u8 {
    u8::from(candidate.next == description_plan(id))
}

/// Fully initialized value graph. No engine state crosses this boundary.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2HeaderStatePlan {
    pub next: [u8; 24],
}

#[no_mangle]
pub extern "C" fn ja2_save_header_state_plan() -> Ja2HeaderStatePlan {
    Ja2HeaderStatePlan {
        next: header_state_plan(),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_header_state_plan_confirm(candidate: Ja2HeaderStatePlan) -> u8 {
    u8::from(candidate.next == header_state_plan())
}

/// Value-only SaveGame graph, including every late screen choice.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2SaveEntryPlan {
    /// Terminal slot 1 holds the excluded pause screen.
    pub next: [u8; 45],
}

#[no_mangle]
pub extern "C" fn ja2_save_entry_plan(id: i32) -> Ja2SaveEntryPlan {
    Ja2SaveEntryPlan {
        next: save_entry_plan(id),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_entry_plan_confirm(id: i32, candidate: Ja2SaveEntryPlan) -> u8 {
    u8::from(candidate.next == save_entry_plan(id))
}

/// Complete graph passed by value. No pointers or padding.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2LoadReturnPlan {
    pub next: [u8; 18],
}

#[no_mangle]
pub extern "C" fn ja2_save_load_return_plan() -> Ja2LoadReturnPlan {
    Ja2LoadReturnPlan {
        next: load_return_plan(),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_load_return_plan_confirm(candidate: Ja2LoadReturnPlan) -> u8 {
    u8::from(candidate.next == load_return_plan())
}

/// Complete graph passed by value. No pointers or padding.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2SectionFinalPlan {
    pub next: [u8; 21],
}

#[no_mangle]
pub extern "C" fn ja2_save_section_final_plan() -> Ja2SectionFinalPlan {
    Ja2SectionFinalPlan {
        next: section_final_plan(),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_section_final_plan_confirm(candidate: Ja2SectionFinalPlan) -> u8 {
    u8::from(candidate.next == section_final_plan())
}

/// Complete graph passed by value. No pointers or padding.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2KeyMinesPlan {
    pub next: [u8; 41],
}

#[no_mangle]
pub extern "C" fn ja2_save_key_mines_plan() -> Ja2KeyMinesPlan {
    Ja2KeyMinesPlan {
        next: key_mines_plan(),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_key_mines_plan_confirm(candidate: Ja2KeyMinesPlan) -> u8 {
    u8::from(candidate.next == key_mines_plan())
}

/// Complete graph passed by value. No pointers or padding.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2QuestNpcPlan {
    pub next: [u8; 35],
}

#[no_mangle]
pub extern "C" fn ja2_save_quest_npc_plan() -> Ja2QuestNpcPlan {
    Ja2QuestNpcPlan {
        next: quest_npc_plan(),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_quest_npc_plan_confirm(candidate: Ja2QuestNpcPlan) -> u8 {
    u8::from(candidate.next == quest_npc_plan())
}

/// Complete graph passed by value. No pointers or padding.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2GroupMapsPlan {
    pub next: [u8; 30],
}

#[no_mangle]
pub extern "C" fn ja2_save_group_maps_plan() -> Ja2GroupMapsPlan {
    Ja2GroupMapsPlan {
        next: group_maps_plan(),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_group_maps_plan_confirm(candidate: Ja2GroupMapsPlan) -> u8 {
    u8::from(candidate.next == group_maps_plan())
}

/// Complete graph passed by value. No pointers or padding.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Ja2SoldierMailPlan {
    pub next: [u8; 24],
}

#[no_mangle]
pub extern "C" fn ja2_save_soldier_mail_plan() -> Ja2SoldierMailPlan {
    Ja2SoldierMailPlan {
        next: soldier_mail_plan(),
    }
}

#[no_mangle]
pub extern "C" fn ja2_save_soldier_mail_plan_confirm(candidate: Ja2SoldierMailPlan) -> u8 {
    u8::from(candidate.next == soldier_mail_plan())
}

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
    fn writer_tables_confirms_sources_and_both_length_bytes() {
        let plan = ja2_save_writer_tables_plan();
        assert_eq!(core::mem::size_of::<Ja2WriterTablesPlan>(), 15);
        assert_eq!(core::mem::align_of::<Ja2WriterTablesPlan>(), 1);
        assert_eq!(ja2_save_writer_tables_plan_confirm(plan), 1);
        for i in 0..plan.pieces.len() {
            for change in 1..=u8::MAX {
                let mut changed = plan;
                changed.pieces[i] ^= change;
                assert_eq!(ja2_save_writer_tables_plan_confirm(changed), 0);
            }
        }
    }

    #[test]
    fn writer_fixed_confirms_sources_and_both_length_bytes() {
        let plan = ja2_save_writer_fixed_plan();
        assert_eq!(core::mem::size_of::<Ja2WriterFixedPlan>(), 27);
        assert_eq!(core::mem::align_of::<Ja2WriterFixedPlan>(), 1);
        assert_eq!(ja2_save_writer_fixed_plan_confirm(plan), 1);
        for i in 0..plan.pieces.len() {
            for change in 1..=u8::MAX {
                let mut changed = plan;
                changed.pieces[i] ^= change;
                assert_eq!(ja2_save_writer_fixed_plan_confirm(changed), 0);
            }
        }
    }

    #[test]
    fn writer_prefix_plan_confirms_every_edge() {
        let plan = ja2_save_writer_prefix_plan();
        assert_eq!(core::mem::size_of::<Ja2WriterPrefixPlan>(), 13);
        assert_eq!(ja2_save_writer_prefix_plan_confirm(plan), 1);
        for i in 0..plan.next.len() {
            for change in 1..=u8::MAX {
                let mut changed = plan;
                changed.next[i] ^= change;
                assert_eq!(ja2_save_writer_prefix_plan_confirm(changed), 0);
            }
        }
    }

    #[test]
    fn writer_laptop_plan_confirms_every_edge() {
        let plan = ja2_save_writer_laptop_plan();
        assert_eq!(core::mem::size_of::<Ja2WriterLaptopPlan>(), 31);
        assert_eq!(ja2_save_writer_laptop_plan_confirm(plan), 1);
        for i in 0..plan.next.len() {
            for change in 1..=u8::MAX {
                let mut changed = plan;
                changed.next[i] ^= change;
                assert_eq!(ja2_save_writer_laptop_plan_confirm(changed), 0);
            }
        }
    }

    #[test]
    fn writer_quest_plan_confirms_every_edge() {
        let plan = ja2_save_writer_quest_plan();
        assert_eq!(core::mem::size_of::<Ja2WriterQuestPlan>(), 30);
        assert_eq!(ja2_save_writer_quest_plan_confirm(plan), 1);
        for i in 0..plan.next.len() {
            for change in 1..=u8::MAX {
                let mut changed = plan;
                changed.next[i] ^= change;
                assert_eq!(ja2_save_writer_quest_plan_confirm(changed), 0);
            }
        }
    }

    #[test]
    fn writer_militia_plan_confirms_every_edge() {
        let plan = ja2_save_writer_militia_plan();
        assert_eq!(core::mem::size_of::<Ja2WriterMilitiaPlan>(), 32);
        assert_eq!(ja2_save_writer_militia_plan_confirm(plan), 1);
        for i in 0..plan.next.len() {
            for change in 1..=u8::MAX {
                let mut changed = plan;
                changed.next[i] ^= change;
                assert_eq!(ja2_save_writer_militia_plan_confirm(changed), 0);
            }
        }
    }

    #[test]
    fn writer_combat_plan_confirms_every_edge() {
        let plan = ja2_save_writer_combat_plan();
        assert_eq!(core::mem::size_of::<Ja2WriterCombatPlan>(), 31);
        assert_eq!(ja2_save_writer_combat_plan_confirm(plan), 1);
        for i in 0..plan.next.len() {
            for change in 1..=u8::MAX {
                let mut changed = plan;
                changed.next[i] ^= change;
                assert_eq!(ja2_save_writer_combat_plan_confirm(changed), 0);
            }
        }
    }

    #[test]
    fn writer_postal_plan_confirms_every_edge() {
        let plan = ja2_save_writer_postal_plan();
        assert_eq!(core::mem::size_of::<Ja2WriterPostalPlan>(), 30);
        assert_eq!(ja2_save_writer_postal_plan_confirm(plan), 1);
        for i in 0..plan.next.len() {
            for change in 1..=u8::MAX {
                let mut changed = plan;
                changed.next[i] ^= change;
                assert_eq!(ja2_save_writer_postal_plan_confirm(changed), 0);
            }
        }
    }

    #[test]
    fn writer_campaign_plan_confirms_every_edge() {
        let plan = ja2_save_writer_campaign_plan();
        assert_eq!(core::mem::size_of::<Ja2WriterCampaignPlan>(), 22);
        assert_eq!(ja2_save_writer_campaign_plan_confirm(plan), 1);
        for i in 0..plan.next.len() {
            for change in 1..=u8::MAX {
                let mut changed = plan;
                changed.next[i] ^= change;
                assert_eq!(ja2_save_writer_campaign_plan_confirm(changed), 0);
            }
        }
    }

    #[test]
    fn writer_tail_plan_confirms_every_edge() {
        let plan = ja2_save_writer_tail_plan();
        assert_eq!(core::mem::size_of::<Ja2WriterTailPlan>(), 11);
        assert_eq!(ja2_save_writer_tail_plan_confirm(plan), 1);
        for i in 0..plan.next.len() {
            for change in 1..=u8::MAX {
                let mut changed = plan;
                changed.next[i] ^= change;
                assert_eq!(ja2_save_writer_tail_plan_confirm(changed), 0);
            }
        }
    }

    #[test]
    fn save_return_plan_confirms_every_edge() {
        let plan = ja2_save_return_plan();
        assert_eq!(ja2_save_return_plan_confirm(plan), 1);
        for i in 0..plan.next.len() {
            for change in 1..=u8::MAX {
                let mut changed = plan;
                changed.next[i] ^= change;
                assert_eq!(ja2_save_return_plan_confirm(changed), 0);
            }
        }
    }

    #[test]
    fn header_sector_plan_confirms_every_edge() {
        let plan = ja2_save_header_sector_plan();
        assert_eq!(ja2_save_header_sector_plan_confirm(plan), 1);
        for i in 0..plan.next.len() {
            for change in 1..=u8::MAX {
                let mut changed = plan;
                changed.next[i] ^= change;
                assert_eq!(ja2_save_header_sector_plan_confirm(changed), 0);
            }
        }
    }

    #[test]
    fn description_plan_confirms_every_edge() {
        for id in [-256, 0, 1, 248, 255] {
            let plan = ja2_save_description_plan(id);
            assert_eq!(ja2_save_description_plan_confirm(id, plan), 1);
            for i in 0..plan.next.len() {
                for change in 1..=u8::MAX {
                    let mut changed = plan;
                    changed.next[i] ^= change;
                    assert_eq!(ja2_save_description_plan_confirm(id, changed), 0);
                }
            }
        }
    }

    #[test]
    fn header_state_plan_confirms_every_edge() {
        let plan = ja2_save_header_state_plan();
        assert_eq!(ja2_save_header_state_plan_confirm(plan), 1);
        for i in 0..plan.next.len() {
            for change in 1..=u8::MAX {
                let mut changed = plan;
                changed.next[i] ^= change;
                assert_eq!(ja2_save_header_state_plan_confirm(changed), 0);
            }
        }
    }

    #[test]
    fn save_entry_plan_confirms_every_edge() {
        for id in [i32::MIN, -1, 0, 1, 5, 6, 247, 248, 255, 256, i32::MAX] {
            let plan = ja2_save_entry_plan(id);
            assert_eq!(ja2_save_entry_plan_confirm(id, plan), 1);
            for i in 0..plan.next.len() {
                for change in 1..=u8::MAX {
                    let mut changed = plan;
                    changed.next[i] ^= change;
                    assert_eq!(ja2_save_entry_plan_confirm(id, changed), 0);
                }
            }
        }
    }

    #[test]
    fn load_return_plan_confirms_every_edge() {
        let plan = ja2_save_load_return_plan();
        assert_eq!(ja2_save_load_return_plan_confirm(plan), 1);
        for i in 0..plan.next.len() {
            for change in 1..=u8::MAX {
                let mut changed = plan;
                changed.next[i] ^= change;
                assert_eq!(ja2_save_load_return_plan_confirm(changed), 0);
            }
        }
    }

    #[test]
    fn section_final_plan_confirms_every_edge() {
        let plan = ja2_save_section_final_plan();
        assert_eq!(ja2_save_section_final_plan_confirm(plan), 1);
        for i in 0..plan.next.len() {
            for change in 1..=u8::MAX {
                let mut changed = plan;
                changed.next[i] ^= change;
                assert_eq!(ja2_save_section_final_plan_confirm(changed), 0);
            }
        }
    }

    #[test]
    fn key_mines_plan_confirms_every_edge() {
        let plan = ja2_save_key_mines_plan();
        assert_eq!(ja2_save_key_mines_plan_confirm(plan), 1);
        for i in 0..plan.next.len() {
            for change in 1..=u8::MAX {
                let mut changed = plan;
                changed.next[i] ^= change;
                assert_eq!(ja2_save_key_mines_plan_confirm(changed), 0);
            }
        }
    }

    #[test]
    fn quest_npc_plan_confirms_every_edge() {
        let plan = ja2_save_quest_npc_plan();
        assert_eq!(ja2_save_quest_npc_plan_confirm(plan), 1);
        for i in 0..plan.next.len() {
            for change in 1..=u8::MAX {
                let mut changed = plan;
                changed.next[i] ^= change;
                assert_eq!(ja2_save_quest_npc_plan_confirm(changed), 0);
            }
        }
    }

    #[test]
    fn group_maps_plan_confirms_every_edge() {
        let plan = ja2_save_group_maps_plan();
        assert_eq!(ja2_save_group_maps_plan_confirm(plan), 1);
        for i in 0..plan.next.len() {
            for change in 1..=u8::MAX {
                let mut changed = plan;
                changed.next[i] ^= change;
                assert_eq!(ja2_save_group_maps_plan_confirm(changed), 0);
            }
        }
    }

    #[test]
    fn soldier_mail_plan_confirms_every_edge() {
        let plan = ja2_save_soldier_mail_plan();
        assert_eq!(ja2_save_soldier_mail_plan_confirm(plan), 1);
        for i in 0..plan.next.len() {
            for change in 1..=u8::MAX {
                let mut changed = plan;
                changed.next[i] ^= change;
                assert_eq!(ja2_save_soldier_mail_plan_confirm(changed), 0);
            }
        }
    }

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
