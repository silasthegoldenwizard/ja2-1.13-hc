#pragma once
#include <cstdint>

namespace scan_calls {
class Trace {
    Ja2ScanHost original_;
    unsigned mode_, start_, rows_, row_ = 0, reset_ = 0;
    unsigned next_, occupied_ = 0;
    bool bad_ = false, found_ = false, forwarding_ = false;
    void advance() noexcept {
        ++row_;
        next_ = row_ == rows_ ? 0 : (mode_ ? JA2_SCAN_EXISTS : JA2_SCAN_INVALIDATE_TIME);
    }
    void step(unsigned action, unsigned index, unsigned value, unsigned reply) noexcept {
        if (action != next_ || !next_ || reply > 1) { bad_ = true; return; }
        if (!mode_ && reset_ < 254) {
            if (index != reset_ || value || reply) bad_ = true;
            if (++reset_ == 254) next_ = rows_ ? JA2_SCAN_INVALIDATE_TIME : 0;
            return;
        }
        if (index != (action == JA2_SCAN_HEADER ? row_ : start_ + row_) ||
            value != (action == JA2_SCAN_OCCUPANCY ? occupied_ : 0)) bad_ = true;
        switch (action) {
        case JA2_SCAN_INVALIDATE_TIME:
            if (reply) bad_ = true;
            next_ = JA2_SCAN_EXISTS; break;
        case JA2_SCAN_EXISTS:
            if (mode_) { if (reply) {found_ = true; next_ = 0;} else advance(); }
            else {occupied_ = 0; next_ = reply ? JA2_SCAN_HEADER : JA2_SCAN_OCCUPANCY;}
            break;
        case JA2_SCAN_HEADER: occupied_ = reply; next_ = JA2_SCAN_OCCUPANCY; break;
        case JA2_SCAN_OCCUPANCY:
            if (reply) bad_ = true;
            if (occupied_) next_ = JA2_SCAN_TIME; else advance();
            break;
        case JA2_SCAN_TIME:
            if (reply) bad_ = true;
            advance(); break;
        default: bad_ = true;
        }
    }
    static uint32_t event(void* context, uint8_t action, uint8_t index, uint8_t value) noexcept {
        auto& self = *static_cast<Trace*>(context);
        if (self.forwarding_) { self.bad_ = true; return JA2_SCAN_ERROR; }
        self.forwarding_ = true;
        uint32_t reply = JA2_SCAN_ERROR;
        try {reply = self.original_.event(self.original_.context, action, index, value);}
        catch (...) {self.bad_ = true;}
        self.forwarding_ = false;
        self.step(action, index, value, reply);
        return reply;
    }
public:
    Trace(uint8_t mode, uint16_t start, uint16_t rows, Ja2ScanHost host) noexcept
        : original_(host), mode_(mode), start_(start), rows_(rows),
          next_(mode ? (rows ? JA2_SCAN_EXISTS : 0) : JA2_SCAN_OCCUPANCY) {
        bad_ = mode > 1 || start > 255 || rows > 255 || start + unsigned(rows) > 255;
    }
    Trace(const Trace&) = delete;
    Trace& operator=(const Trace&) = delete;
    Ja2ScanHost host() noexcept {
        if (!original_.context || !original_.event) {bad_ = true; return original_;}
        return {this, &event};
    }
    bool matches(uint32_t result) const noexcept {
        return !bad_ && !forwarding_ && !next_ && result == (mode_ ? unsigned(found_) : 1u);
    }
};
}
