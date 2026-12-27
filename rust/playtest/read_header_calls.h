#pragma once
#include <cstdint>
namespace read_header_calls {
class Trace {
    Ja2ReadHeaderHost original_;
    uint32_t size_, slot_ = 0;
    unsigned validations_ = 0;
    uint8_t next_ = 0;
    bool bad_ = false, done_ = false, success_ = false, read_ok_ = false;
    bool forwarding_ = false, rejected_ = false, missing_ = false;
    void step(uint8_t action, uint8_t slot, Ja2ReadHeaderReply reply) noexcept {
        if (done_ || action != next_ || slot != (action == 1 || (action == 0 && !rejected_) ? 0 : slot_)) {bad_ = true; return;}
        if (action == 7) ++validations_;
        if (reply.status) {bad_ = true; done_ = true; return;}
        if (action != 5 && reply.count) {bad_ = true; return;}
        switch (action) {
        case 0:
            if (reply.value) bad_ = true;
            next_ = rejected_ ? 8 : 1; break;
        case 1:
            if (reply.value == UINT32_MAX) {done_ = true; break;}
            if (reply.value >= 255) {bad_ = true; break;}
            slot_ = reply.value; next_ = 2; break;
        case 2:
            if (reply.value) bad_ = true;
            next_ = 3; break;
        case 3:
            if (reply.value > 1) bad_ = true;
            missing_ = reply.value == 0; next_ = reply.value ? 4 : 8; break;
        case 4:
            if (reply.value > 1) bad_ = true;
            next_ = reply.value ? 5 : 8; break;
        case 5:
            if (reply.value > 1) bad_ = true;
            read_ok_ = reply.value == 1 && reply.count == size_; next_ = 6; break;
        case 6:
            if (reply.value) bad_ = true;
            rejected_ = !read_ok_; next_ = read_ok_ ? 7 : 0; break;
        case 7:
            if (reply.value > 1) bad_ = true;
            if (reply.value == 1) {success_ = true; done_ = true;}
            else {rejected_ = true; next_ = 0;} break;
        case 8:
            if (reply.value) bad_ = true;
            if (missing_) next_ = 9; else done_ = true; break;
        case 9:
            if (reply.value) bad_ = true;
            done_ = true; break;
        default: bad_ = true;
        }
    }
    static Ja2ReadHeaderReply event(void* context, uint8_t action, uint8_t slot) noexcept {
        auto& self = *static_cast<Trace*>(context);
        if (self.forwarding_) {self.bad_ = true; return {2, 0, 0};}
        self.forwarding_ = true;
        Ja2ReadHeaderReply reply{1, 0, 0};
        try {reply = self.original_.event(self.original_.context, action, slot);}
        catch (...) {self.bad_ = true;}
        self.forwarding_ = false;
        self.step(action, slot, reply);
        return reply;
    }
public:
    Trace(uint32_t size, Ja2ReadHeaderHost host) noexcept : original_(host), size_(size) {
        // Der ABI-Kern bleibt generisch; dieser Beobachter bindet Linux-Spielköpfe.
        bad_ = size != 1580 || !host.context || !host.event;
    }
    Ja2ReadHeaderHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, &event};
    }
    unsigned validations() const noexcept {return validations_;}
    unsigned successes() const noexcept {return !bad_ && done_ && success_ ? 1 : 0;}
    bool valid(uint32_t result) const noexcept {return !bad_ && done_ && result == unsigned(success_);}
};
}
