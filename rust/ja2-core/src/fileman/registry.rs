//! Open handles and aliases. The caller owns the underlying resources.

/// Entries with equal context keys are aliases, regardless of access mode.
pub trait HasContext {
    type Context: Copy + Eq;

    /// The key must remain stable while the entry is registered.
    fn context(&self) -> Self::Context;
}

#[derive(Debug, PartialEq, Eq)]
pub enum InsertOutcome {
    Inserted,
    Duplicate,
    NoMemory,
}

#[derive(Debug, PartialEq, Eq)]
pub enum ExclusiveTake<V> {
    Missing,
    NotAllowed,
    Aliased,
    Taken(V),
}

/// Metadata ordered by handle. The caller assigns and validates individual IDs.
pub struct Table<V> {
    entries: Vec<(u32, V)>,
}

impl<V> Default for Table<V> {
    fn default() -> Self {
        Self::new()
    }
}

impl<V> Table<V> {
    pub const fn new() -> Self {
        Self {
            entries: Vec::new(),
        }
    }

    fn search(&self, id: u32) -> Result<usize, usize> {
        self.entries.binary_search_by_key(&id, |&(key, _)| key)
    }

    pub fn get(&self, id: u32) -> Option<&V> {
        self.search(id).ok().map(|index| &self.entries[index].1)
    }

    pub fn remove(&mut self, id: u32) -> Option<V> {
        let index = self.search(id).ok()?;
        Some(self.entries.remove(index).1)
    }

    /// On failure, the table is unchanged and the incoming value is dropped.
    pub fn insert(&mut self, id: u32, value: V) -> InsertOutcome {
        let index = match self.search(id) {
            Ok(_) => return InsertOutcome::Duplicate,
            Err(index) => index,
        };
        if self.entries.try_reserve(1).is_err() {
            return InsertOutcome::NoMemory;
        }
        self.entries.insert(index, (id, value));
        InsertOutcome::Inserted
    }
}

impl<V: HasContext> Table<V> {
    /// Take an eligible entry only if no other registered handle shares its context.
    /// Rejections do not modify the table; a missing handle is never inspected.
    /// This only covers registered aliases, not any external backend users.
    pub fn take_exclusive(
        &mut self,
        id: u32,
        allowed: impl FnOnce(&V) -> bool,
    ) -> ExclusiveTake<V> {
        let Ok(index) = self.search(id) else {
            return ExclusiveTake::Missing;
        };
        let entry = &self.entries[index].1;
        if !allowed(entry) {
            return ExclusiveTake::NotAllowed;
        }
        let context = entry.context();
        if self
            .entries
            .iter()
            .enumerate()
            .any(|(other, (_, entry))| other != index && entry.context() == context)
        {
            return ExclusiveTake::Aliased;
        }
        ExclusiveTake::Taken(self.entries.remove(index).1)
    }

    pub fn contains_context(&self, context: V::Context) -> bool {
        self.entries
            .iter()
            .any(|(_, value)| value.context() == context)
    }

    pub fn invalidate_context(&mut self, context: V::Context) -> usize {
        let before = self.entries.len();
        self.entries.retain(|(_, value)| value.context() != context);
        before - self.entries.len()
    }

    /// Returns the lowest-handle value and drops all its aliases.
    pub fn pop_context(&mut self) -> Option<V> {
        if self.entries.is_empty() {
            return None;
        }
        let (_, value) = self.entries.remove(0);
        self.invalidate_context(value.context());
        Some(value)
    }
}

#[cfg(test)]
mod tests {
    use super::{ExclusiveTake, HasContext, InsertOutcome, Table};
    use std::collections::{btree_map::Entry, BTreeMap};

    #[derive(Debug, PartialEq, Eq)]
    struct Value {
        context: u8,
        write: bool,
        label: String,
    }

    impl HasContext for Value {
        type Context = u8;

        fn context(&self) -> u8 {
            self.context
        }
    }

    fn value(context: u8, write: bool, label: &str) -> Value {
        Value {
            context,
            write,
            label: label.into(),
        }
    }

    #[test]
    fn construction_does_not_allocate() {
        static EMPTY: Table<Value> = Table::new();
        assert_eq!(EMPTY.entries.capacity(), 0);
        assert_eq!(Table::<Value>::default().entries.capacity(), 0);
    }

    #[test]
    fn handles_include_both_extremes_and_pop_in_order() {
        let mut table = Table::new();
        for (id, context) in [(u32::MAX, 3), (1, 2), (0, 1)] {
            assert_eq!(
                table.insert(id, value(context, false, "file")),
                InsertOutcome::Inserted
            );
        }
        for context in 1..=3 {
            assert_eq!(table.pop_context(), Some(value(context, false, "file")));
        }
        assert_eq!(table.pop_context(), None);
    }

    #[test]
    fn duplicate_retains_original_value() {
        let mut table = Table::new();
        assert_eq!(
            table.insert(4, value(1, false, "old")),
            InsertOutcome::Inserted
        );
        assert_eq!(
            table.insert(4, value(2, true, "new")),
            InsertOutcome::Duplicate
        );
        assert_eq!(table.get(4), Some(&value(1, false, "old")));
        assert!(!table.contains_context(2));
        assert_eq!(table.remove(4), Some(value(1, false, "old")));
    }

    #[test]
    fn missing_operations_leave_other_entries_alone() {
        let mut table = Table::new();
        assert_eq!(
            table.insert(8, value(1, true, "keep")),
            InsertOutcome::Inserted
        );
        assert_eq!(table.get(7), None);
        assert_eq!(table.remove(9), None);
        assert!(!table.contains_context(2));
        assert_eq!(table.invalidate_context(2), 0);
        assert_eq!(table.pop_context(), Some(value(1, true, "keep")));
    }

    #[test]
    fn remove_one_alias_then_empty_and_reuse() {
        let mut table = Table::new();
        assert_eq!(
            table.insert(3, value(1, false, "read")),
            InsertOutcome::Inserted
        );
        assert_eq!(
            table.insert(4, value(1, true, "write")),
            InsertOutcome::Inserted
        );
        assert_eq!(table.remove(3), Some(value(1, false, "read")));
        assert!(table.contains_context(1));
        assert_eq!(table.remove(4), Some(value(1, true, "write")));
        assert!(!table.contains_context(1));
        assert_eq!(table.pop_context(), None);
        assert_eq!(
            table.insert(3, value(2, true, "reuse")),
            InsertOutcome::Inserted
        );
        assert_eq!(table.pop_context(), Some(value(2, true, "reuse")));
    }

    #[test]
    fn invalidate_removes_all_aliases_across_modes() {
        let mut table = Table::new();
        assert_eq!(
            table.insert(1, value(7, false, "read")),
            InsertOutcome::Inserted
        );
        assert_eq!(
            table.insert(2, value(8, false, "other")),
            InsertOutcome::Inserted
        );
        assert_eq!(
            table.insert(3, value(7, true, "write")),
            InsertOutcome::Inserted
        );
        table.invalidate_context(7);
        assert_eq!(table.get(1), None);
        assert_eq!(table.get(3), None);
        assert!(!table.contains_context(7));
        assert_eq!(table.pop_context(), Some(value(8, false, "other")));
    }

    #[test]
    fn takes_only_the_allowed_handle_when_its_context_is_exclusive() {
        let mut table = Table::new();
        for (id, item) in [
            (9, value(8, true, "candidate")),
            (3, value(8, false, "reader alias")),
            (7, value(6, true, "other stream")),
        ] {
            assert_eq!(table.insert(id, item), InsertOutcome::Inserted);
        }
        assert_eq!(
            table.take_exclusive(0, |_| unreachable!()),
            ExclusiveTake::Missing
        );
        assert_eq!(
            table.take_exclusive(3, |entry| entry.write),
            ExclusiveTake::NotAllowed
        );
        assert_eq!(
            table.take_exclusive(9, |entry| entry.write),
            ExclusiveTake::Aliased
        );
        assert_eq!(table.get(3), Some(&value(8, false, "reader alias")));
        assert_eq!(table.get(9), Some(&value(8, true, "candidate")));
        assert_eq!(table.remove(3), Some(value(8, false, "reader alias")));
        assert_eq!(
            table.take_exclusive(9, |entry| entry.write),
            ExclusiveTake::Taken(value(8, true, "candidate"))
        );
        assert!(!table.contains_context(8));
        assert_eq!(table.get(7), Some(&value(6, true, "other stream")));
    }

    #[test]
    fn pop_returns_lowest_handle_value_and_discards_its_aliases() {
        let mut table = Table::new();
        assert_eq!(
            table.insert(9, value(5, false, "alias")),
            InsertOutcome::Inserted
        );
        assert_eq!(
            table.insert(6, value(6, false, "other")),
            InsertOutcome::Inserted
        );
        assert_eq!(
            table.insert(4, value(5, true, "first")),
            InsertOutcome::Inserted
        );
        assert_eq!(table.pop_context(), Some(value(5, true, "first")));
        assert_eq!(table.get(9), None);
        assert_eq!(table.pop_context(), Some(value(6, false, "other")));
        assert_eq!(table.pop_context(), None);
    }

    #[test]
    fn randomized_operations_match_btree_map() {
        let mut table = Table::new();
        let mut reference = BTreeMap::<u32, Value>::new();
        let mut rng = 0x4a41_3201_u32;
        for step in 0..6_000 {
            rng = rng.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
            let id = (rng >> 8) % 23;
            let context = ((rng >> 16) % 7) as u8;
            let write = rng & 1 != 0;
            match (rng >> 24) % 8 {
                0..=3 => {
                    let label = step.to_string();
                    let expected = match reference.entry(id) {
                        Entry::Occupied(_) => InsertOutcome::Duplicate,
                        Entry::Vacant(slot) => {
                            slot.insert(value(context, write, &label));
                            InsertOutcome::Inserted
                        }
                    };
                    assert_eq!(table.insert(id, value(context, write, &label)), expected);
                }
                4 => assert_eq!(table.remove(id), reference.remove(&id)),
                5 => {
                    table.invalidate_context(context);
                    reference.retain(|_, v| v.context != context);
                }
                6 => {
                    let expected = reference.pop_first().map(|(_, v)| {
                        reference.retain(|_, alias| alias.context != v.context);
                        v
                    });
                    assert_eq!(table.pop_context(), expected);
                }
                _ => assert_eq!(table.get(id), reference.get(&id)),
            }
            for id in 0..23 {
                assert_eq!(table.get(id), reference.get(&id));
            }
            for context in 0..7 {
                assert_eq!(
                    table.contains_context(context),
                    reference.values().any(|v| v.context == context)
                );
            }
        }
    }
}
