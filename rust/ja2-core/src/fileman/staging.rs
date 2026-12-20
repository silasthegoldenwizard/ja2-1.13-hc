//! Entscheidungsregeln für genau eine private, frisch angelegte Ausgabedatei.
//! Der Aufrufer erhebt die Befunde und ist für Reihenfolge und Besitz zuständig.
//! Freigegeben wird nur die unabhängige Inhaltsprüfung, nicht die Veröffentlichung.

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Check {
    Missing,
    Failed,
    Passed,
}

/// Liefert die neue Summe nur für einen erfolgreichen, exakt langen Write.
/// `counted` enthält ausschließlich zuvor akzeptierte Writes. Ein `None`
/// muss der Aufrufer bis zum Abschluss als Fehler festhalten.
pub fn count_write(
    expected: u64,
    counted: u64,
    requested: u64,
    actual: u64,
    result: Check,
) -> Option<u64> {
    if result != Check::Passed || actual != requested {
        return None;
    }

    counted.checked_add(actual).filter(|&next| next <= expected)
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct OutputEvidence {
    pub expected: u64,
    pub counted: u64,
    /// Bestätigt das Ende der logischen Write-Folge ohne fehlenden oder
    /// abgelehnten Write. Auch eine leere Folge braucht diese Bestätigung.
    pub writes: Check,
    pub identity: Check,
    pub regular_file: Check,
    pub clean_before_flush: Check,
    pub flush: Check,
    pub clean_after_flush: Check,
    /// Physisch gemessene Länge nach fflush, nicht die Streamposition.
    pub physical_size: Option<u64>,
}

impl OutputEvidence {
    /// Vollständige Ausgabe vor dem Synchronisieren und Schließen.
    /// Gleiche Länge ist kein Nachweis für korrekten Inhalt.
    pub fn completely_output(self) -> bool {
        self.writes == Check::Passed
            && self.counted == self.expected
            && self.identity == Check::Passed
            && self.regular_file == Check::Passed
            && self.clean_before_flush == Check::Passed
            && self.flush == Check::Passed
            && self.clean_after_flush == Check::Passed
            && self.physical_size == Some(self.expected)
    }
}

pub mod content;
mod ordered;
pub use ordered::Completion;

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn exact_writes_only_even_if_the_reported_total_could_match() {
        assert_eq!(count_write(8, 0, 3, 3, Check::Passed), Some(3));
        assert_eq!(count_write(8, 3, 5, 5, Check::Passed), Some(8));
        assert_eq!(count_write(8, 3, 6, 5, Check::Passed), None);
        assert_eq!(count_write(8, 3, 4, 5, Check::Passed), None);
        assert_eq!(count_write(8, 3, 5, 5, Check::Failed), None);
        assert_eq!(count_write(8, 3, 5, 5, Check::Missing), None);
        assert_eq!(count_write(8, 3, 6, 6, Check::Passed), None);
    }

    #[test]
    fn counts_at_full_u64_width_without_wraparound() {
        let max = u64::MAX;
        assert_eq!(count_write(0, 0, 0, 0, Check::Passed), Some(0));
        assert_eq!(count_write(max, 0, max, max, Check::Passed), Some(max));
        assert_eq!(count_write(max, max - 1, 1, 1, Check::Passed), Some(max));
        assert_eq!(count_write(max, max, 1, 1, Check::Passed), None);
        assert_eq!(count_write(max - 1, max, 0, 0, Check::Passed), None);
    }

    fn exact_output() -> OutputEvidence {
        OutputEvidence {
            expected: 8,
            counted: 8,
            writes: Check::Passed,
            identity: Check::Passed,
            regular_file: Check::Passed,
            clean_before_flush: Check::Passed,
            flush: Check::Passed,
            clean_after_flush: Check::Passed,
            physical_size: Some(8),
        }
    }

    #[test]
    fn each_output_observation_is_required_independently() {
        let complete = exact_output();
        assert!(complete.completely_output());
        for rejected in [Check::Missing, Check::Failed] {
            for evidence in [
                OutputEvidence {
                    writes: rejected,
                    ..complete
                },
                OutputEvidence {
                    identity: rejected,
                    ..complete
                },
                OutputEvidence {
                    regular_file: rejected,
                    ..complete
                },
                OutputEvidence {
                    clean_before_flush: rejected,
                    ..complete
                },
                OutputEvidence {
                    flush: rejected,
                    ..complete
                },
                OutputEvidence {
                    clean_after_flush: rejected,
                    ..complete
                },
            ] {
                assert!(!evidence.completely_output());
            }
        }
        for physical_size in [None, Some(7), Some(9)] {
            assert!(!OutputEvidence {
                physical_size,
                ..complete
            }
            .completely_output());
        }
        for counted in [7, 9] {
            assert!(!OutputEvidence {
                counted,
                ..complete
            }
            .completely_output());
        }
    }

    #[test]
    fn duplicate_sync_invalidates_the_first_success() {
        let mut receipt = Completion::new(exact_output());
        receipt.record_sync(Check::Passed);
        receipt.record_sync(Check::Passed);
        receipt.record_close(Check::Passed);
        assert!(!receipt.may_sync());
        assert!(!receipt.ready_for_review());
    }
}
