use super::{Check, OutputEvidence};

#[derive(Debug, PartialEq, Eq)]
enum Phase {
    AwaitingSync,
    AwaitingClose,
    Reviewable,
    Rejected,
}

/// Je Kandidat eine Instanz. Der Besitzer meldet Ergebnisse am tatsächlichen
/// Aufrufort; kein Rekonstruieren einer Reihenfolge aus einer Statusmaske.
#[derive(Debug)]
pub struct Completion(Phase);

impl Completion {
    /// Für lückenlose Ausgabe. Die Write-Summe ersetzt bei Dateisprüngen
    /// nicht die gemessene Ausdehnung.
    pub fn new(output: OutputEvidence) -> Self {
        Self::from_output(output.completely_output())
    }

    pub(super) fn from_output(complete: bool) -> Self {
        if complete {
            Self(Phase::AwaitingSync)
        } else {
            Self(Phase::Rejected)
        }
    }

    pub fn may_sync(&self) -> bool {
        self.0 == Phase::AwaitingSync
    }

    /// Das tatsächliche Ergebnis sofort melden. Fehlende, fehlgeschlagene
    /// oder wiederholte Meldungen sperren die Datei endgültig.
    pub fn record_sync(&mut self, result: Check) {
        self.0 = if self.may_sync() && result == Check::Passed {
            Phase::AwaitingClose
        } else {
            Phase::Rejected
        };
    }

    /// Der Besitzer muss auch nach Fehlern genau einmal schließen. Das
    /// Aufräumen kann den Kandidaten nicht nachträglich freigeben.
    pub fn record_close(&mut self, result: Check) {
        self.0 = if self.0 == Phase::AwaitingClose && result == Check::Passed {
            Phase::Reviewable
        } else {
            Phase::Rejected
        };
    }

    pub fn ready_for_review(&self) -> bool {
        self.0 == Phase::Reviewable
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use Check::{Failed, Missing, Passed};

    fn complete() -> OutputEvidence {
        OutputEvidence {
            expected: 4,
            counted: 4,
            writes: Passed,
            identity: Passed,
            regular_file: Passed,
            clean_before_flush: Passed,
            flush: Passed,
            clean_after_flush: Passed,
            physical_size: Some(4),
        }
    }

    #[test]
    fn close_first_cannot_be_repaired_by_late_sync() {
        let mut receipt = Completion::new(complete());
        receipt.record_close(Passed);
        assert!(!receipt.may_sync());
        receipt.record_sync(Passed);
        assert!(!receipt.ready_for_review());
        receipt.record_close(Passed);
        assert!(!receipt.ready_for_review());
    }

    #[test]
    fn only_one_successful_pair_per_file() {
        let mut receipt = Completion::new(complete());
        assert!(receipt.may_sync());
        assert!(!receipt.ready_for_review());
        receipt.record_sync(Passed);
        assert!(!receipt.may_sync());
        assert!(!receipt.ready_for_review());
        receipt.record_close(Passed);
        assert!(receipt.ready_for_review());
        receipt.record_close(Passed);
        assert!(!receipt.ready_for_review());
    }

    #[test]
    fn cleanup_after_incomplete_evidence_never_allows_review() {
        for bad in [Missing, Failed] {
            let mut receipt = Completion::new(OutputEvidence {
                flush: bad,
                ..complete()
            });
            assert!(!receipt.may_sync());
            receipt.record_sync(Passed);
            receipt.record_close(Passed);
            assert!(!receipt.ready_for_review());
            let mut receipt = Completion::new(complete());
            receipt.record_sync(bad);
            receipt.record_close(Passed);
            assert!(!receipt.ready_for_review());
            let mut receipt = Completion::new(complete());
            receipt.record_sync(Passed);
            receipt.record_close(bad);
            assert!(!receipt.ready_for_review());
        }
    }
}
