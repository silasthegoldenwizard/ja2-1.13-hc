#pragma once
#include <cstdint>
namespace world_io_calls {
class Trace {
    Ja2WorldIoHost original_;
    uint8_t source_, action_, versionStep_=0;
    bool bad_=false, done_=false;
    uint32_t expected_=0;
    static Ja2WorldIoReply event(void* p, uint8_t action) noexcept {
        auto& s=*static_cast<Trace*>(p);
        if(s.done_ || action!=s.action_) s.bad_=true;
        Ja2WorldIoReply r{};
        try { r=s.original_.event(s.original_.context,action); }
        catch(...) { s.bad_=true; r.status=1; }
        if(r.status || (action!=0 && !r.success)) {
            s.done_=true; s.expected_=r.status?UINT32_MAX:0; return r;
        }
        switch(action) {
        case 0:
            if(s.versionStep_==0) {s.versionStep_=1;s.action_=r.value>=102?3:0;}
            else if(s.versionStep_==1) {s.versionStep_=2;s.action_=r.value<102?5:0;}
            else if(r.value<102) s.action_=6;
            else {s.done_=true;s.expected_=1;}
            break;
        case 1:s.action_=2;break;
        case 3:s.action_=4;break;
        case 5:s.action_=0;break;
        case 7:s.action_=8;break;
        case 2:case 4:case 6:case 8:s.done_=true;s.expected_=1;break;
        default:s.bad_=true;
        }
        return r;
    }
public:
    Trace(Ja2WorldIoHost h,uint8_t source) noexcept:
        original_(h),source_(source),action_(source==0?1:source==1?0:7){}
    Ja2WorldIoHost host() noexcept {
        if(!original_.context || !original_.event || source_>2) return original_;
        return {this,&event};
    }
    bool valid(uint32_t result) const noexcept {
        if(!original_.context || !original_.event || source_>2) return result==UINT32_MAX;
        return !bad_ && done_ && result==expected_;
    }
};
}
