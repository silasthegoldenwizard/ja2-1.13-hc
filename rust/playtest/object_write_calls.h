#pragma once
#include <atomic>
#include <cstdint>
namespace object_write_calls {
class AsdTrace {
    Ja2ObjectWriteHost original_;
    uint32_t next_ = 0, index_ = 0, count_ = 0, result_ = 2;
    bool bad_ = false, done_ = false;
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t v, uint8_t map) noexcept {
        auto& s = *static_cast<AsdTrace*>(p);
        if (s.done_ || op != s.next_ || v != s.index_ || map) {
            s.bad_ = true;
            return {1, 0};
        }
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, v, map); }
        catch (...) { s.bad_ = true; r.status = 1; }
        s.result_ = r.status ? 2u : uint32_t(r.value != 0);
        if (r.status || (op != 3 && !r.value)) s.done_ = true;
        else if (op < 2) {
            if (++s.index_ == 6) { s.index_ = 0; ++s.next_; }
        } else if (op == 5) s.done_ = ++s.index_ == s.count_;
        else {
            if (op == 3) s.count_ = r.value;
            if (op == 4 && !s.count_) s.done_ = true;
            ++s.next_;
        }
        return r;
    }
public:
    explicit AsdTrace(Ja2ObjectWriteHost h) noexcept : original_(h) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept { return !bad_ && done_ && result == result_; }
};

class MilitiaTrace {
    enum Phase { Pod, Size, Begin, Item, Advance, Done };
    inline static thread_local MilitiaTrace* active_ = nullptr;
    Ja2ObjectWriteHost original_;
    MilitiaTrace* parent_;
    Phase phase_;
    uint32_t result_ = 2, child_ = 2;
    bool record_, seen_ = false, bad_ = false;
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t v, uint8_t map) noexcept {
        auto& s = *static_cast<MilitiaTrace*>(p);
        if (s.phase_ == Done || op != s.phase_ || v || map) {
            s.bad_ = true;
            return {1, 0};
        }
        auto* previous = active_;
        active_ = &s;
        s.seen_ = false;
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, v, map); }
        catch (...) { s.bad_ = true; r.status = 1; }
        active_ = previous;
        s.result_ = r.status ? 2u : uint32_t(r.value != 0);
        if (op == Item && !s.record_) {
            ++members;
            if (!s.seen_ || s.child_ != s.result_) s.bad_ = true;
        }
        if (r.status) s.phase_ = Done;
        else if (op == Begin || op == Advance) {
            if (r.value > 1) s.bad_ = true;
            s.phase_ = r.value ? Item : Done;
            if (!r.value) s.result_ = 1;
        } else if (!r.value) s.phase_ = Done;
        else s.phase_ = op == Pod ? Size : op == Size ? Begin : Advance;
        return r;
    }
public:
    inline static std::atomic<unsigned long long> members{0};
    MilitiaTrace(Ja2ObjectWriteHost h, bool record) noexcept
        : original_(h), parent_(active_), phase_(record ? Pod : Size), record_(record) {
        if (parent_) {
            if (!record || parent_->record_ || parent_->phase_ != Item || parent_->seen_) parent_->bad_ = true;
            parent_->seen_ = true;
        }
    }
    ~MilitiaTrace() {
        if (parent_) {
            parent_->child_ = result_;
            if (!valid(result_)) parent_->bad_ = true;
        }
    }
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept { return !bad_ && phase_ == Done && result == result_; }
};

class HistoryTrace {
    enum Phase { Header, Counter, Count, Size, Start, Record, End, Done };
    Ja2ObjectWriteHost original_;
    Phase phase_ = Header;
    uint32_t count_ = 0, index_ = 0, result_ = 2;
    bool dialogue_, bad_ = false;
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t v, uint8_t map) noexcept {
        auto& s = *static_cast<HistoryTrace*>(p);
        if (s.phase_ == Done || op != s.phase_ || v != (op == Record ? s.index_ : 0) || map) {
            s.bad_ = true;
            return {1, 0};
        }
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, v, map); }
        catch (...) { s.bad_ = true; r.status = 1; }
        if (r.status || (op != Count && !r.value) || op == End) {
            s.result_ = r.status ? 2u : uint32_t(r.value != 0);
            s.phase_ = Done;
        } else switch (s.phase_) {
        case Header: s.phase_ = s.dialogue_ ? Counter : Count; break;
        case Counter: s.phase_ = Count; break;
        case Count: s.count_ = r.value; s.phase_ = Size; break;
        case Size: s.phase_ = Start; break;
        case Start: s.phase_ = s.count_ ? Record : End; break;
        case Record:
            if (++s.index_ == s.count_) s.phase_ = End;
            break;
        case End: case Done: break;
        }
        return r;
    }
public:
    HistoryTrace(Ja2ObjectWriteHost h, bool dialogue) noexcept : original_(h), dialogue_(dialogue) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept { return !bad_ && phase_ == Done && result == result_; }
};

class StatsTrace {
    enum Phase { Version, Header, Begin, Record, Advance, Done };
    inline static thread_local StatsTrace* active_ = nullptr;
    Ja2ObjectWriteHost original_;
    StatsTrace* parent_;
    Phase phase_ = Version;
    uint32_t result_ = 2, child_ = 2;
    bool incident_, seen_ = false, bad_ = false;
    void finish(uint32_t result) noexcept { phase_ = Done; result_ = result; }
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t v, uint8_t map) noexcept {
        auto& s = *static_cast<StatsTrace*>(p);
        if (s.phase_ == Done || op != s.phase_ || v || map) {
            s.bad_ = true;
            return {1, 0};
        }
        auto* previous = active_;
        active_ = &s;
        s.seen_ = false;
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, v, map); }
        catch (...) { s.bad_ = true; r.status = 1; }
        active_ = previous;
        const uint32_t status = r.status ? 2u : uint32_t(r.value != 0);
        if (s.phase_ == Record && (!s.seen_ || s.child_ != status)) s.bad_ = true;
        if (r.status || s.incident_) s.finish(status);
        else switch (s.phase_) {
        case Version: if (r.value < 150) s.finish(1); else s.phase_ = Header; break;
        case Header: if (!r.value) s.finish(0); else s.phase_ = Begin; break;
        case Begin:
        case Advance:
            if (r.value > 1) s.bad_ = true;
            if (!r.value) s.finish(1); else s.phase_ = Record;
            break;
        case Record: if (!r.value) s.finish(0); else s.phase_ = Advance; break;
        case Done: break;
        }
        return r;
    }
public:
    StatsTrace(Ja2ObjectWriteHost h, bool incident) noexcept
        : original_(h), parent_(active_), incident_(incident) {
        if (parent_) {
            if (!incident || parent_->phase_ != Record || parent_->seen_) parent_->bad_ = true;
            parent_->seen_ = true;
        }
    }
    ~StatsTrace() {
        if (parent_) {
            parent_->child_ = result_;
            if (!valid(result_)) parent_->bad_ = true;
        }
    }
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept { return !bad_ && phase_ == Done && result == result_; }
};

class MercTrace {
    Ja2ObjectWriteHost original_;
    enum { Profiles, Profile, Soldiers, Soldier, Path };
    unsigned kind_, op_ = 0, index_ = 0, count_ = 0, flag_ = 0, result_ = 1;
    bool second_ = false, done_ = false, bad_ = false;
    void advance(uint32_t r) noexcept {
        switch (kind_) {
        case Profiles:
        case Soldiers:
            if (!op_) { count_ = r; done_ = !count_; op_ = 1; }
            else if (kind_ == Profiles) done_ = ++index_ == count_;
            else if (op_ == 7 || ((op_ == 2 || op_ == 6) && !flag_)) {
                done_ = ++index_ == count_;
                op_ = 1;
            } else {
                if (op_ == 1 || op_ == 5) flag_ = r;
                ++op_;
            }
            break;
        case Profile:
            if (op_ == 1) count_ = static_cast<int32_t>(r) > 0 ? r : 0;
            if (op_ == 2 && !count_) op_ = 7;
            else if (op_ == 6 && ++index_ < count_) op_ = 3;
            else done_ = ++op_ == 25;
            break;
        case Soldier: done_ = ++op_ == 9; break;
        case Path:
            if (op_ == 2) { second_ = true; op_ = 0; }
            else if (op_ == 3) op_ = 1;
            else if (second_) { done_ = !r; op_ = 3; }
            else if (r) { ++count_; op_ = 1; }
            else op_ = 2;
        }
    }
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t v, uint8_t write) noexcept {
        auto& s = *static_cast<MercTrace*>(p);
        unsigned value = 0;
        bool output = true;
        switch (s.kind_) {
        case Profiles: output = op != 0; value = s.index_; break;
        case Profile: output = op != 1 && op != 3; if (op == 3) value = s.index_; break;
        case Soldiers:
            output = op != 0 && op != 1 && op != 5;
            value = op == 2 || op == 6 ? s.flag_ : op == 4 ? s.index_ % 256 : s.index_;
            break;
        case Path: output = op >= 2; if (op == 2) value = s.count_; break;
        }
        if (s.done_ || op != s.op_ || v != value || write != output) {
            s.bad_ = true;
            return {1, 0};
        }
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, v, write); }
        catch (...) { s.bad_ = true; r.status = 1; }
        if (r.status || ((output || (s.kind_ == Profile && op == 3)) && r.value != 1)) {
            s.done_ = true;
            s.result_ = r.status ? 2 : 0;
        } else s.advance(r.value);
        return r;
    }
public:
    MercTrace(Ja2ObjectWriteHost host, unsigned kind) noexcept : original_(host), kind_(kind) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept { return !bad_ && done_ && result == result_; }
};

class MapTempTrace {
    Ja2ObjectWriteHost original_;
    uint32_t sector_ = 0, result_ = 2;
    uint8_t next_ = 0;
    bool done_ = false, bad_ = false;
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t value, uint8_t visit) noexcept {
        auto& s = *static_cast<MapTempTrace*>(p);
        const auto coord = op == 1 ? 257 + s.sector_ % 16 + 256 * (s.sector_ / 16) : 0;
        if (s.done_ || op != s.next_ || value != coord || visit != (op == 1 || op == 3)) {
            s.bad_ = true;
            return {1, 0};
        }
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, value, visit); }
        catch (...) { s.bad_ = true; r.status = 1; }
        if (r.status || r.value != 1) {
            s.done_ = true;
            s.result_ = r.status ? 2 : (op == 2 && !r.value);
        } else if (op == 1) {
            if (++s.sector_ == 256) s.next_ = 2;
        } else s.next_ = op == 4 ? 2 : op + 1;
        return r;
    }
public:
    explicit MapTempTrace(Ja2ObjectWriteHost host) noexcept : original_(host) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept { return !bad_ && done_ && result == result_; }
};

class EmbeddedTrace {
    Ja2ObjectWriteHost original_;
    uint8_t next_ = 0;
    uint32_t result_ = 2;
    bool opened_ = false, done_ = false, bad_ = false;
    void finish(uint32_t result) noexcept { result_ = result; done_ = true; }
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t value, uint8_t write) noexcept {
        auto& s = *static_cast<EmbeddedTrace*>(p);
        if (s.done_ || op != s.next_ || value || write != (op == 2 || op == 5)) {
            s.bad_ = true;
            return {1, 0};
        }
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, value, write); }
        catch (...) { s.bad_ = true; r.status = 1; }
        if (r.status) s.finish(2);
        else if (!op && r.value <= 1) {
            s.opened_ = r.value;
            s.next_ = s.opened_ ? 1 : 2;
        } else if (op == 2 && !s.opened_) s.finish(r.value == 4);
        else {
            constexpr uint32_t expected[] = {0, 1, 2, 1, 3, 4, 1, 1, 1};
            if (!op || r.value != expected[op]) s.finish(0);
            else if (op == 8) s.finish(1);
            else ++s.next_;
        }
        return r;
    }
public:
    explicit EmbeddedTrace(Ja2ObjectWriteHost host) noexcept : original_(host) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept { return !bad_ && done_ && result == result_; }
};

class MessageTrace {
    Ja2ObjectWriteHost original_;
    uint32_t index_ = 0, bytes_ = 0, result_ = 2;
    uint8_t op_ = 0;
    bool done_ = false, bad_ = false;
    void finish(uint32_t result) noexcept { result_ = result; done_ = true; }
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t index, uint8_t write) noexcept {
        auto& s = *static_cast<MessageTrace*>(p);
        if (s.done_ || op != s.op_ || index != s.index_ || write != (op != 1)) {
            s.bad_ = true;
            return {1, 0};
        }
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, index, write); }
        catch (...) { s.bad_ = true; r.status = 1; }
        if (r.status) s.finish(2);
        else if (op == 1) {
            if (r.value > 1024 || r.value % 2) s.finish(0);
            else { s.bytes_ = r.value; s.op_ = 2; }
        } else if (r.value != (op == 0 ? 1u : op == 2 ? 4u : op == 3 ? s.bytes_ : 28u)) {
            s.finish(0);
        } else if (op == 0) {
            if (++s.index_ == 3) { s.index_ = 0; s.op_ = 1; }
        } else if (op == 4 || (op == 2 && !s.bytes_)) {
            if (++s.index_ == 256) s.finish(1);
            else s.op_ = 1;
        } else ++s.op_;
        return r;
    }
public:
    explicit MessageTrace(Ja2ObjectWriteHost host) noexcept : original_(host) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept { return !bad_ && done_ && result == result_; }
};

class KnowledgeTrace {
    Ja2ObjectWriteHost original_;
    uint8_t field_, last_;
    uint32_t size_ = 0, result_ = 2;
    bool writing_ = false, done_ = false, bad_ = false;
    void finish(uint32_t result) noexcept { result_ = result; done_ = true; }
    static Ja2ObjectWriteReply event(void* p, uint8_t field, uint32_t size, uint8_t write) noexcept {
        auto& s = *static_cast<KnowledgeTrace*>(p);
        if (s.done_ || field != s.field_ || size != s.size_ || write != s.writing_) {
            s.bad_ = true;
            return {1, 0};
        }
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, field, size, write); }
        catch (...) { s.bad_ = true; r.status = 1; }
        if (r.status) s.finish(2);
        else if (!write) {
            if (r.value == UINT32_MAX) s.finish(0);
            else { s.size_ = r.value; s.writing_ = true; }
        } else if (r.value != size) s.finish(0);
        else if (field < s.last_) { ++s.field_; s.size_ = 0; s.writing_ = false; }
        else s.finish(1);
        return r;
    }
public:
    KnowledgeTrace(Ja2ObjectWriteHost host, uint8_t first, uint8_t last) noexcept
        : original_(host), field_(first), last_(last) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept { return !bad_ && done_ && result == result_; }
};

class SectorTrace {
    Ja2ObjectWriteHost original_;
    uint32_t count_ = 0, result_ = 2;
    uint8_t op_ = 0;
    bool writing_ = false, done_ = false, bad_ = false;
    void finish(uint32_t result) noexcept { result_ = result; done_ = true; }
    void advance(uint32_t value) noexcept {
        switch (op_) {
        case 0: case 1:
            if (!writing_) {
                if (value) { ++count_; op_ = 1; }
                else op_ = 2;
            } else if (value) op_ = 3;
            else finish(1);
            break;
        case 2:
            if (value != 4) finish(0);
            else { writing_ = true; op_ = 0; }
            break;
        case 3:
            if (value != 104) finish(0);
            else op_ = 1;
            break;
        }
    }
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t value, uint8_t flag) noexcept {
        auto& s = *static_cast<SectorTrace*>(p);
        if (s.done_ || op != s.op_ || value != (op == 2 ? s.count_ : 0) || flag) {
            s.bad_ = true;
            return {1, 0};
        }
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, value, flag); }
        catch (...) { s.bad_ = true; r.status = 1; }
        if (r.status) s.finish(2);
        else s.advance(r.value);
        return r;
    }
public:
    explicit SectorTrace(Ja2ObjectWriteHost h) noexcept : original_(h) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept { return !bad_ && done_ && result == result_; }
};

class MovementTrace {
    Ja2ObjectWriteHost original_;
    uint32_t op_ = 0, count_ = 0, result_ = 2;
    bool writing_ = false, done_ = false, bad_ = false;
    void finish(bool ok) noexcept { done_ = true; result_ = ok; }
    void startList(unsigned head) noexcept { count_ = 0; writing_ = false; op_ = head; }
    void advance(uint32_t n) noexcept {
        switch (op_) {
        case 0: bad_ = n != 0; startList(1); break;
        case 1: case 2:
            if (writing_) op_ = n ? 4 : 16;
            else if (n) { ++count_; op_ = 2; }
            else op_ = 3;
            break;
        case 3:
            if (n != 4) finish(false);
            else { writing_ = true; op_ = 1; }
            break;
        case 4: if (n == 104) op_ = 5; else finish(false); break;
        case 5: op_ = n ? 6 : 11; break;
        case 6: startList(n ? 7 : 12); break;
        case 7: case 8:
            if (writing_) { if (n) op_ = 10; else startList(12); }
            else if (n) { ++count_; op_ = 8; }
            else op_ = 9;
            break;
        case 9:
            if (n != 4) startList(12);
            else { writing_ = true; op_ = 7; }
            break;
        case 10: if (n == 4) op_ = 8; else startList(12); break;
        case 11: startList(12); break; // Enemy failure also continues with waypoints.
        case 12: case 13:
            if (writing_) op_ = count_ ? 15 : 2;
            else if (n) { ++count_; op_ = 13; }
            else op_ = 14;
            break;
        case 14: writing_ = true; op_ = n == 4 && count_ ? 12 : 2; break;
        case 15: --count_; op_ = n == 16 ? 13 : 2; break;
        case 16: finish(n == 32); break;
        }
    }
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t value, uint8_t flag) noexcept {
        auto& s = *static_cast<MovementTrace*>(p);
        const auto expected = op == 3 || op == 9 || op == 14 ? s.count_ : 0;
        if (s.done_ || op != s.op_ || value != expected || flag) {
            s.bad_ = true;
            return {1, 0};
        }
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, value, flag); }
        catch (...) { s.bad_ = true; r.status = 1; }
        if (r.status) s.done_ = true;
        else s.advance(r.value);
        return r;
    }
public:
    explicit MovementTrace(Ja2ObjectWriteHost h) noexcept : original_(h) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept { return !bad_ && done_ && result == result_; }
};

class PatrolTrace {
    Ja2ObjectWriteHost original_;
    uint32_t slot_ = 0, count_ = 0, op_ = 0, result_ = 2;
    bool writing_ = false, done_ = false, bad_ = false;
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t value, uint8_t flag) noexcept {
        auto& s = *static_cast<PatrolTrace*>(p);
        const auto expected = op == 3 ? s.count_ : (op == 1 || op == 5) ? s.slot_ : 0;
        if (s.done_ || op != s.op_ || value != expected || flag) {
            s.bad_ = true;
            return {1, 0};
        }
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, value, flag); }
        catch (...) { s.bad_ = true; r.status = 1; }
        constexpr unsigned lengths[] = {1, 0, 0, 4, 32, 2};
        if (r.status) s.done_ = true;
        else if (op == 1 || op == 2) {
            if (r.value && !s.writing_) ++s.count_;
            s.op_ = s.writing_ ? (r.value ? 4 : 5) : (r.value ? 2 : 3);
        } else if (r.value != lengths[op]) {
            s.done_ = true;
            s.result_ = 0;
        } else if (op == 4) s.op_ = 2;
        else {
            s.writing_ = op == 3;
            s.op_ = 1;
            if (op == 5) {
                s.count_ = 0;
                if (++s.slot_ == 30) { s.done_ = true; s.result_ = 1; }
            }
        }
        return r;
    }
public:
    explicit PatrolTrace(Ja2ObjectWriteHost h) noexcept : original_(h) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept { return !bad_ && done_ && result == result_; }
};

class MinesTrace {
    Ja2ObjectWriteHost original_;
    unsigned table_ = 0, op_ = 0, result_ = 2;
    bool done_ = false, bad_ = false;
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t table, uint8_t flag) noexcept {
        auto& s = *static_cast<MinesTrace*>(p);
        if (s.done_ || op != s.op_ || table != s.table_ || flag) {
            s.bad_ = true;
            return {1, 0};
        }
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, table, flag); }
        catch (...) { s.bad_ = true; r.status = 1; }
        constexpr unsigned sizes[] = {52, 4, 8};
        if (r.status) s.done_ = true;
        else if (op == 1) {
            if (r.value) s.op_ = 2;
            else if (++s.table_ == 3) { s.done_ = true; s.result_ = 1; }
            else s.op_ = 0;
        } else if (r.value != (op ? sizes[table] : 4)) {
            s.done_ = true;
            s.result_ = 0;
        } else s.op_ = 1;
        return r;
    }
public:
    explicit MinesTrace(Ja2ObjectWriteHost h) noexcept : original_(h) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept { return !bad_ && done_ && result == result_; }
};

class GeneralTrace {
    Ja2ObjectWriteHost original_;
    unsigned step_ = 0, result_ = 2;
    bool visible_ = false, done_ = false, bad_ = false;
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t index, uint8_t flag) noexcept {
        auto& s = *static_cast<GeneralTrace*>(p);
        const unsigned step = s.step_++;
        const unsigned action = step < 1000 ? step % 2 : step - 998;
        if (s.done_ || op != action || index != (step < 1000 ? step / 2 : 0) ||
            flag != (action == 1 && s.visible_)) {
            s.bad_ = true;
            return {1, 0};
        }
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, index, flag); }
        catch (...) { s.bad_ = true; r.status = 1; }
        if (r.status) s.done_ = true;
        else if (!op) s.visible_ = r.value == 0;
        else if (op == 3 || (op == 2 && r.value == 2688)) {
            s.done_ = true;
            s.result_ = op == 2;
        }
        return r;
    }
public:
    explicit GeneralTrace(Ja2ObjectWriteHost h) noexcept : original_(h) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept { return !bad_ && done_ && result == result_; }
};

class CampaignTrace {
    Ja2ObjectWriteHost original_;
    unsigned writer_, step_ = 0, result_ = 2;
    bool done_ = false, bad_ = false;
    void finish(unsigned result) noexcept { done_ = true; result_ = result; }
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t v, uint8_t map) noexcept {
        auto& s = *static_cast<CampaignTrace*>(p);
        const unsigned step = s.step_++;
        unsigned action = s.writer_ == 4 ? step : 0, index = 0;
        if (s.writer_ == 5 && step) {
            // Query, then two groups of 1020 copies and one write each.
            const unsigned group = (step - 1) / 1021, offset = (step - 1) % 1021;
            action = group + (offset == 1020 ? 3 : 1);
            if (offset < 1020) index = offset;
        }
        if (s.done_ || map || op != action || v != index) {
            s.bad_ = true;
            return {1, 0};
        }
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, v, map); }
        catch (...) { s.bad_ = true; r.status = 1; }
        if (r.status) s.finish(2);
        else if (s.writer_ == 6) s.finish(r.value != 0);
        else if (s.writer_ == 5 && action < 3) {
            if (!action && !r.value) s.finish(1);
            if (r.value > unsigned(!action)) s.bad_ = true;
        } else {
            constexpr uint32_t sizes[] = {3060, 8000, 5, 48000, 50, 12240};
            if (r.value != sizes[s.writer_]) s.finish(0);
            else if (s.writer_ < 4 || action == (s.writer_ == 4 ? 2u : 4u)) s.finish(1);
        }
        return r;
    }
public:
    CampaignTrace(Ja2ObjectWriteHost h, unsigned writer) noexcept : original_(h), writer_(writer) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept { return !bad_ && done_ && result == result_; }
};

class VehicleTrace {
    enum Phase { Count, Size, Flag, Valid, Copy, Head, Next, Length, Node, Done };
    Ja2ObjectWriteHost original_;
    Phase phase_ = Count;
    uint32_t slot_ = 0, length_ = 0, result_ = 2;
    bool groups_, writing_ = false, bad_ = false;
    void finish(uint32_t result) noexcept { phase_ = Done; result_ = result; }
    void advance() noexcept {
        writing_ = false;
        length_ = 0;
        if (++slot_ == 255) finish(1);
        else phase_ = Size;
    }
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t v, uint8_t map) noexcept {
        auto& s = *static_cast<VehicleTrace*>(p);
        const auto phase = s.phase_;
        const auto expected = phase == Length ? s.length_ :
            ((phase >= Flag && phase <= Head) || (s.groups_ && phase == Size)) ? s.slot_ : 0;
        if (phase == Done || map || op != phase || v != expected) s.bad_ = true;
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, v, map); }
        catch (...) { s.bad_ = true; r.status = 1; }
        if (r.status) s.finish(2);
        else if (s.groups_) {
            if (r.value != (phase == Count ? 10u : 1u)) s.finish(0);
            else if (phase == Count) s.phase_ = Size;
            else if (++s.slot_ == 10) s.finish(1);
        } else switch (phase) {
        case Count: if (r.value == 1) s.phase_ = Size; else s.finish(0); break;
        case Size: if (s.slot_ < r.value) s.phase_ = Flag; else s.finish(1); break;
        case Flag: if (r.value == 1) s.phase_ = Valid; else s.finish(0); break;
        case Valid: if (r.value) s.phase_ = Copy; else s.advance(); break;
        case Copy: if (r.value == 176) s.phase_ = Head; else s.finish(0); break;
        case Head:
        case Next:
            if (r.value > 1) s.bad_ = true;
            if (!s.writing_) {
                if (r.value) ++s.length_;
                s.phase_ = r.value ? Next : Length;
            } else if (r.value) s.phase_ = Node;
            else s.advance();
            break;
        case Length:
            if (r.value == 4) { s.writing_ = true; s.phase_ = Head; }
            else s.finish(0);
            break;
        case Node: if (r.value == 32) s.phase_ = Next; else s.finish(0); break;
        case Done: break;
        }
        return r;
    }
public:
    VehicleTrace(Ja2ObjectWriteHost h, bool groups) noexcept : original_(h), groups_(groups) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept {
        return !bad_ && phase_ == Done && result == result_;
    }
};

class ScheduleTrace {
    enum Phase { Head, Next, Count, Save, Done };
    Ja2ObjectWriteHost original_;
    Phase phase_ = Head;
    uint32_t limit_ = 0, saved_ = 0, result_ = 2;
    bool writing_ = false, bad_ = false;
    void finish(uint32_t result) noexcept { phase_ = Done; result_ = result; }
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t v, uint8_t map) noexcept {
        auto& s = *static_cast<ScheduleTrace*>(p);
        if (s.phase_ == Done || map || op != s.phase_ || v != (s.phase_ == Count ? s.limit_ : 0))
            s.bad_ = true;
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, v, map); }
        catch (...) { s.bad_ = true; r.status = 1; }
        if (r.status) s.finish(2);
        else switch (s.phase_) {
        case Head:
        case Next:
            if (r.value > 2) s.bad_ = true;
            if (!s.writing_) {
                if (r.value == 2 && s.limit_ < 32) ++s.limit_;
                s.phase_ = r.value ? Next : Count;
            } else if (!r.value || (r.value == 2 && s.saved_ == s.limit_)) s.finish(1);
            else s.phase_ = r.value == 1 ? Next : Save;
            break;
        case Count:
            if (r.value == 1) { s.writing_ = true; s.phase_ = Head; }
            else s.finish(0);
            break;
        case Save:
            if (r.value) { ++s.saved_; s.phase_ = Next; }
            else s.finish(0);
            break;
        case Done: break;
        }
        return r;
    }
public:
    explicit ScheduleTrace(Ja2ObjectWriteHost h) noexcept : original_(h) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept {
        return !bad_ && phase_ == Done && result == result_;
    }
};

class QuoteTrace {
    enum Phase { Probe, Flag, Block, Civilian, Done };
    Ja2ObjectWriteHost original_;
    Phase phase_;
    uint32_t limit_, index_ = 0, result_ = 2;
    bool present_ = false, bad_ = false;
    void finish(uint32_t result) noexcept { phase_ = Done; result_ = result; }
    void advance() noexcept {
        if (++index_ == limit_) finish(1);
        else phase_ = Probe;
    }
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t v, uint8_t map) noexcept {
        auto& s = *static_cast<QuoteTrace*>(p);
        const bool sector = s.index_ >= 255;
        const unsigned slot = sector ? s.index_ - 255 : s.index_;
        const unsigned action = s.phase_ == Flag ? 1 : s.phase_ == Block ? (sector ? 4 : 2) : (sector ? 3 : 0);
        if (s.phase_ == Done || map || op != action || v != (s.phase_ == Flag ? unsigned(s.present_) : slot))
            s.bad_ = true;
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, v, map); }
        catch (...) { s.bad_ = true; r.status = 1; }
        if (r.status) s.finish(2);
        else switch (s.phase_) {
        case Probe: s.present_ = r.value != 0; s.phase_ = Flag; break;
        case Flag:
            if (r.value != 1) s.finish(0);
            else if (s.present_) s.phase_ = Block;
            else s.advance();
            break;
        case Block: if (r.value == 2000) s.advance(); else s.finish(0); break;
        case Civilian: s.finish(r.value == 4160); break;
        case Done: break;
        }
        return r;
    }
public:
    QuoteTrace(Ja2ObjectWriteHost h, unsigned kind) noexcept
        : original_(h), phase_(kind == 1 ? Civilian : Probe), limit_(kind == 0 ? 275 : 255) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept {
        return !bad_ && phase_ == Done && result == result_;
    }
};

class ShippingTrace {
    enum Phase { Orders, Limit, Order, Close, Header, Empty, Begin, More, Row,
                 Size, Package, Advance, Done };
    Ja2ObjectWriteHost original_;
    Phase phase_;
    uint32_t index_ = 0, result_ = 2;
    bool bad_ = false;
    void finish(uint32_t result) noexcept { phase_ = Done; result_ = result; }
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t v, uint8_t map) noexcept {
        auto& s = *static_cast<ShippingTrace*>(p);
        constexpr uint8_t actions[] = {0,1,2,3,0,1,2,3,4,5,6,7,255};
        const auto expected = s.phase_ == Order || s.phase_ == Package ? s.index_ : 0u;
        if (s.phase_ == Done || map || op != actions[s.phase_] || v != expected) s.bad_ = true;
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, v, map); }
        catch (...) { s.bad_ = true; r.status = 1; }
        if (r.status) s.finish(2);
        else switch (s.phase_) {
        case Orders: s.phase_ = r.value == 4 ? Limit : Close; break;
        case Limit:
            if (static_cast<int32_t>(r.value) > static_cast<int32_t>(s.index_)) s.phase_ = Order;
            else s.finish(1);
            break;
        case Order: ++s.index_; s.phase_ = r.value == 824 ? Limit : Close; break;
        case Close: s.finish(0); break;
        case Header: if (r.value == 12) s.phase_ = Empty; else s.finish(0); break;
        case Empty: if (r.value) s.finish(1); else s.phase_ = Begin; break;
        case Begin: s.phase_ = More; break;
        case More: if (r.value) s.phase_ = Row; else s.finish(1); break;
        case Row:
            if (r.value == 24) { s.index_ = 0; s.phase_ = Size; }
            else s.finish(0);
            break;
        case Size:
            s.phase_ = static_cast<int32_t>(r.value) > static_cast<int32_t>(s.index_) ? Package : Advance;
            break;
        case Package:
            if (r.value == 4) { ++s.index_; s.phase_ = Size; }
            else s.finish(0);
            break;
        case Advance: s.phase_ = More; break;
        case Done: break;
        }
        return r;
    }
public:
    ShippingTrace(Ja2ObjectWriteHost h, bool orders) noexcept
        : original_(h), phase_(orders ? Orders : Header) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept {
        return !bad_ && phase_ == Done && result == result_;
    }
};

class LeaveTrace {
    enum Phase { Limit, Renewal, Active, Presence, Flag, LoadCount, CountNext,
                 WriteCount, LoadItems, SaveItem, ItemNext, Owner, Done };
    Ja2ObjectWriteHost original_;
    Phase phase_;
    uint32_t slot_ = 0, flag_ = 0, remaining_ = 0, result_ = 2;
    bool bad_ = false;
    void finish(uint32_t result) noexcept { phase_ = Done; result_ = result; }
    void next() noexcept {
        if (++slot_ == 260) { slot_ = 0; phase_ = Owner; }
        else phase_ = Presence;
    }
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t v, uint8_t map) noexcept {
        auto& s = *static_cast<LeaveTrace*>(p);
        constexpr uint8_t actions[] = {0,1,2,0,1,2,3,4,2,5,3,6,255};
        uint32_t expected = 0;
        switch (s.phase_) {
        case Renewal: case Presence: case LoadCount: case LoadItems: case Owner: expected = s.slot_; break;
        case Flag: expected = s.flag_; break;
        case WriteCount: expected = s.remaining_; break;
        default: break;
        }
        if (s.phase_ == Done || map || op != actions[s.phase_] || v != expected) s.bad_ = true;
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, v, map); }
        catch (...) { s.bad_ = true; r.status = 1; }
        if (r.status) s.finish(2);
        else switch (s.phase_) {
        case Limit:
            if (r.value > 65535) s.bad_ = true;
            s.phase_ = s.slot_ < r.value ? Renewal : Active;
            break;
        case Renewal:
            if (r.value != 4) s.finish(0);
            else { ++s.slot_; s.phase_ = Limit; }
            break;
        case Active: s.finish(r.value == 1); break;
        case Presence: s.flag_ = r.value != 0; s.phase_ = Flag; break;
        case Flag:
            if (r.value != 1) s.finish(0);
            else if (s.flag_) s.phase_ = LoadCount;
            else s.next();
            break;
        case LoadCount: s.remaining_ = 1; s.phase_ = CountNext; break;
        case CountNext:
            if (r.value) ++s.remaining_;
            else s.phase_ = WriteCount;
            break;
        case WriteCount:
            if (r.value != 4) s.finish(0);
            else s.phase_ = LoadItems;
            break;
        case LoadItems: if (s.remaining_) s.phase_ = SaveItem; else s.next(); break;
        case SaveItem: if (r.value) s.phase_ = ItemNext; else s.finish(0); break;
        case ItemNext: if (--s.remaining_) s.phase_ = SaveItem; else s.next(); break;
        case Owner:
            if (r.value != 4) s.finish(0);
            else if (++s.slot_ == 260) s.finish(1);
            break;
        case Done: break;
        }
        return r;
    }
public:
    LeaveTrace(Ja2ObjectWriteHost h, bool renewal) noexcept
        : original_(h), phase_(renewal ? Limit : Presence) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept {
        return !bad_ && phase_ == Done && result == result_;
    }
};

class StrategicAiTrace {
    enum Phase { Header, Block, Compare, Count, Fill, Inspect, Clamp, Denied, Check, Beta, Done };
    Ja2ObjectWriteHost original_;
    Phase phase_ = Header;
    uint32_t field_ = 0, table_ = 0, left_ = 0, written_ = 0, result_ = 2;
    bool bad_ = false;
    void finish(uint32_t result) noexcept { phase_ = Done; result_ = result; }
    void next() noexcept {
        if (++table_ == 3) { table_ = 1; phase_ = Denied; }
        else phase_ = table_ == 2 ? Inspect : Block;
    }
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t v, uint8_t map) noexcept {
        auto& s = *static_cast<StrategicAiTrace*>(p);
        constexpr uint8_t actions[] = {0,1,2,2,3,2,4,5,2,6,255};
        constexpr uint32_t sizes[] = {3,1,4,4,4,4,4,4,1,4,4,1,1,1,1,1,1,1,2,1,4,93};
        const auto expected = s.phase_ == Header ? s.field_ : s.phase_ == Clamp ? 256u :
                              s.phase_ == Beta ? 0u : s.table_;
        if (s.phase_ == Done || map || op != actions[s.phase_] || v != expected) s.bad_ = true;
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, v, map); }
        catch (...) { s.bad_ = true; r.status = 1; }
        const auto width = s.table_ == 2 ? 14u : 20u;
        if (r.status) s.finish(2);
        else switch (s.phase_) {
        case Header:
            if (r.value != sizes[s.field_]) s.finish(0);
            else if (++s.field_ == 22) s.phase_ = Block;
            break;
        case Inspect: s.phase_ = static_cast<int32_t>(r.value) > 256 ? Clamp : Block; break;
        case Clamp: s.phase_ = Block; break;
        case Block: s.written_ = r.value; s.phase_ = Compare; break;
        case Compare:
            if (uint64_t(r.value) * width != s.written_) s.finish(0);
            else s.phase_ = Count;
            break;
        case Count: {
            const auto limit = s.table_ == 0 ? 60u : s.table_ == 1 ? 50u : 256u;
            if (r.value >= limit) s.next();
            else { s.left_ = limit - r.value; s.phase_ = Fill; }
            break;
        }
        case Fill:
            if (r.value != width) s.finish(0);
            else if (--s.left_ == 0) s.next();
            break;
        case Denied: s.written_ = r.value; s.phase_ = Check; break;
        case Check:
            if (r.value != s.written_) s.finish(0);
            else s.phase_ = ++s.table_ == 3 ? Beta : Denied;
            break;
        case Beta: s.finish(1); break;
        case Done: break;
        }
        return r;
    }
public:
    explicit StrategicAiTrace(Ja2ObjectWriteHost h) noexcept : original_(h) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept {
        return !bad_ && phase_ == Done && result == result_;
    }
};

class TurnTrace {
    Ja2ObjectWriteHost original_;
    bool team_, bad_ = false, done_ = false;
    uint32_t step_ = 0, music_ = 0, result_ = 2;
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t v, uint8_t map) noexcept {
        auto& s = *static_cast<TurnTrace*>(p);
        const auto i = s.step_++;
        const auto last = s.team_ ? 7u : 5u;
        const auto action = s.team_ ? (i == 0 ? 0u : i == 7 ? 2u : 1u)
                                    : (i == 3 ? 1u : i == 4 ? 2u : 0u);
        const auto value = s.team_ ? (i == 0 ? 2568u : i == 7 ? 26u : i - 1)
                                   : (i < 3 ? i : i == 3 ? 0u : i == 4 ? s.music_ : 3u);
        if (s.done_ || map || op != action || v != value) s.bad_ = true;
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, v, map); }
        catch (...) { s.bad_ = true; r.status = 1; }
        if (r.status) s.done_ = true;
        else if (action == 1) {
            if (!s.team_) {
                if (r.value > 255) s.bad_ = true;
                s.music_ = r.value;
            }
        } else {
            const auto size = s.team_ ? value : i == 4 ? 1u : 4u;
            if (r.value != size || i == last) {
                s.done_ = true;
                s.result_ = r.value == size;
            }
        }
        return r;
    }
public:
    TurnTrace(Ja2ObjectWriteHost h, bool team) noexcept : original_(h), team_(team) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept {
        return !bad_ && done_ && result == result_;
    }
};

class ExplosionTrace {
    Ja2ObjectWriteHost original_;
    uint32_t index_ = 0, queued_ = 0, count_ = 0, result_ = 2;
    uint8_t next_ = 0;
    bool bad_ = false, done_ = false;
    void finish(uint32_t result) noexcept { done_ = true; result_ = result; }
    void advance() noexcept {
        if (++index_ == 100) finish(1);
        else next_ = 5;
    }
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t v, uint8_t map) noexcept {
        auto& s = *static_cast<ExplosionTrace*>(p);
        const auto expected = op == 1 ? s.queued_ : op == 4 ? s.count_ :
                              op == 0 || op == 7 ? 0u : s.index_;
        if (s.done_ || op != s.next_ || map || v != expected) s.bad_ = true;
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, v, map); }
        catch (...) { s.bad_ = true; r.status = 1; }
        if (r.status) s.finish(2);
        else switch (op) {
        case 0:
            if (r.value > 255) s.bad_ = true;
            s.queued_ = r.value;
            s.next_ = 1;
            break;
        case 1: s.next_ = r.value == 4 ? 2 : 7; break;
        case 2:
            if (r.value != 12) s.next_ = 7;
            else if (++s.index_ == 40) { s.index_ = 0; s.next_ = 3; }
            break;
        case 3:
            s.count_ += r.value != 0;
            if (++s.index_ == 100) { s.index_ = 0; s.next_ = 4; }
            break;
        case 4: s.next_ = r.value == 4 ? 5 : 7; break;
        case 5: if (r.value) s.next_ = 6; else s.advance(); break;
        case 6: if (r.value != 40) s.next_ = 7; else s.advance(); break;
        case 7: s.finish(0); break;
        default: s.bad_ = true;
        }
        return r;
    }
public:
    explicit ExplosionTrace(Ja2ObjectWriteHost h) noexcept : original_(h) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept {
        return !bad_ && done_ && result == result_;
    }
};

class FlightTrace {
    Ja2ObjectWriteHost original_;
    uint32_t slots_, index_ = 0, count_ = 0, result_ = 2;
    uint8_t next_ = 0;
    bool bad_ = false, done_ = false;
    inline static thread_local unsigned objects_ = 0;
    void finish(uint32_t result) noexcept { done_ = true; result_ = result; }
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t v, uint8_t map) noexcept {
        auto& s = *static_cast<FlightTrace*>(p);
        const auto expected = !s.slots_ ? (op ? 0u : 243u) : op == 1 ? s.count_ : s.index_;
        if (s.done_ || op != s.next_ || map || v != expected) s.bad_ = true;
        const auto before = objects_;
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, v, map); }
        catch (...) { s.bad_ = true; r.status = 1; }
        if (objects_ - before != unsigned(op == 3 && s.slots_ == 50)) s.bad_ = true;
        if (r.status) s.finish(2);
        else if (!s.slots_) {
            if (!r.value || op == 1) s.finish(r.value != 0);
            else s.next_ = 1;
        } else if (op == 0) {
            s.count_ += r.value != 0;
            if (++s.index_ == s.slots_) s.next_ = 1;
        } else if (op == 1) {
            if (r.value != 4 || !s.count_) s.finish(r.value == 4);
            else { s.index_ = 0; s.next_ = 2; }
        } else if (op == 2 && r.value) s.next_ = 3;
        else if (op == 3 && (s.slots_ == 50 ? !r.value : r.value != 672)) s.finish(0);
        else if (++s.index_ == s.slots_) s.finish(1);
        else s.next_ = 2;
        return r;
    }
public:
    FlightTrace(Ja2ObjectWriteHost h, uint32_t slots) noexcept : original_(h), slots_(slots) {
        if (!slots) ++objects_;
    }
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept {
        return !bad_ && done_ && result == result_;
    }
};

class DealerTrace {
    Ja2ObjectWriteHost original_;
    bool item_, bad_ = false, done_ = false;
    uint8_t next_ = 0;
    uint32_t dealer_ = 0, result_ = 2;
    inline static thread_local unsigned items_ = 0;
    void advance() noexcept {
        if (++dealer_ == 80) {
            done_ = true;
            result_ = 1;
        } else next_ = 2;
    }
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t value, uint8_t map) noexcept {
        auto& s = *static_cast<DealerTrace*>(p);
        const auto expected = op ? s.dealer_ : (s.item_ ? 17u : 80u);
        if (s.done_ || op != s.next_ || map || value != expected) s.bad_ = true;
        const auto before = items_;
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, value, map); }
        catch (...) { s.bad_ = true; r.status = 1; }
        if (items_ - before != unsigned(op == 5)) s.bad_ = true;
        if (r.status || ((op <= 2 || op == 5) && !r.value)) {
            s.done_ = true;
            s.result_ = r.status ? 2 : 0;
        } else if (s.item_ && op == 1) {
            s.done_ = true;
            s.result_ = 1;
        } else if ((op == 3 || op == 4) && !r.value) s.advance();
        else s.next_ = op == 6 ? 4 : op + 1;
        return r;
    }
public:
    DealerTrace(Ja2ObjectWriteHost h, bool item) noexcept : original_(h), item_(item) {
        if (item) ++items_;
    }
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept {
        return !bad_ && done_ && result == result_;
    }
};

class CursorTrace {
    friend class Trace;
    inline static thread_local CursorTrace* active_ = nullptr;
    Ja2ObjectWriteHost original_;
    uint32_t next_ = 0, result_ = 2, objects_ = 0, nested_ = 2;
    bool done_ = false, bad_ = false;
    static Ja2ObjectWriteReply event(void* p, uint8_t op, uint32_t value, uint8_t map) noexcept {
        auto& s = *static_cast<CursorTrace*>(p);
        if (s.done_ || op != s.next_ || value || map) s.bad_ = true;
        auto* previous = active_;
        active_ = &s;
        Ja2ObjectWriteReply r{};
        try { r = s.original_.event(s.original_.context, op, value, map); }
        catch (...) { s.bad_ = true; r.status = 1; }
        active_ = previous;
        s.result_ = r.status ? 2u : uint32_t(r.value != 0);
        if (s.objects_ != op || (op == 1 && s.nested_ != s.result_)) s.bad_ = true;
        s.done_ = op != 0 || s.result_ != 1;
        ++s.next_;
        return r;
    }
public:
    explicit CursorTrace(Ja2ObjectWriteHost host) noexcept : original_(host) {}
    Ja2ObjectWriteHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }
    bool valid(uint32_t result) const noexcept {
        return !bad_ && done_ && result == result_;
    }
};

class Trace {
    // Only the immediate object belongs to the cursor. Its children have
    // their own traces and must not count as additional cursor objects.
    CursorTrace* cursor_ = CursorTrace::active_;
    Ja2ObjectWriteHost original_;
    uint8_t kind_, map_, next_;
    uint32_t count_=0,index_=0,result_=2;
    bool counting_,bad_=false,done_=false;
    void selection(bool yes) noexcept {
        if(counting_) {if(yes){++count_;next_=5;}else next_=9;}
        else next_=yes?6:5;
    }
    static Ja2ObjectWriteReply event(void* p,uint8_t a,uint32_t v,uint8_t m) noexcept {
        auto& s=*static_cast<Trace*>(p);
        uint8_t expectedMap=(a==7||a==8)?0:(a==6&&s.kind_==0)?0:s.map_;
        if(s.done_||a!=s.next_||m!=expectedMap) s.bad_=true;
        if((a==2&&v!=s.count_) || ((a==6||a==10||a==11||a==14||a==12||a==13)&&v!=s.index_))s.bad_=true;
        Ja2ObjectWriteReply r{};
        try{r=s.original_.event(s.original_.context,a,v,m);}catch(...){s.bad_=true;r.status=1;}
        if(r.status){s.done_=true;s.result_=2;return r;}
        if((a==1||a==2||a==6||a==11||a==12||a==13||a==14)&&!r.value){s.done_=true;s.result_=0;return r;}
        switch(a){
        case 0:s.count_=r.value;s.next_=s.kind_==3?2:1;break;
        case 1:s.next_=2;break;
        case 2:
            if(s.kind_==3){if(static_cast<int32_t>(s.count_)<=0){s.done_=true;s.result_=1;}else s.next_=6;}
            else {s.counting_=false;s.index_=0;s.next_=3;}break;
        case 3:s.next_=4;break;
        case 4:
            if(r.value)s.next_=s.kind_==1?7:6;
            else if(s.counting_)s.next_=1;
            else {s.done_=true;s.result_=1;}break;
        case 5:++s.index_;s.next_=4;break;
        case 6:s.next_=s.kind_==3?12:s.kind_==2?10:5;break;
        case 7:if(r.value)s.selection(true);else s.next_=8;break;
        case 8:s.selection(r.value!=0);break;
        case 9:s.next_=5;break;
        case 10:s.next_=r.value?14:5;break;
        case 14:s.next_=11;break;
        case 11:s.next_=5;break;
        case 12:s.next_=13;break;
        case 13:if(++s.index_<s.count_)s.next_=6;else{s.done_=true;s.result_=1;}break;
        default:s.bad_=true;
        }
        return r;
    }
public:
    Trace(Ja2ObjectWriteHost h,uint8_t kind,uint8_t map) noexcept:original_(h),kind_(kind),map_(map),next_(kind==1?3:0),counting_(kind==1){
        if (cursor_) {
            CursorTrace::active_ = nullptr;
            ++cursor_->objects_;
            if (kind != 2 || map) cursor_->bad_ = true;
        }
    }
    ~Trace() {
        if (cursor_) {
            cursor_->nested_ = result_;
            if (!valid(result_)) cursor_->bad_ = true;
            CursorTrace::active_ = cursor_;
        }
    }
    Ja2ObjectWriteHost host() noexcept {if(!original_.context||!original_.event||kind_>3||map_>1)return original_;return {this,event};}
    bool valid(uint32_t result) const noexcept {
        if(!original_.context||!original_.event||kind_>3||map_>1)return result==2;
        return !bad_&&done_&&result==result_;
    }
};
}
