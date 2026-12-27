#pragma once
#include <cstdint>
namespace late_pool_calls {
class Trace {
    Ja2LatePoolHost original_;
    unsigned next_=0;
    uint32_t expected_=0;
    bool done_=false,bad_=false;
    static Ja2LatePoolReply event(void* p,uint8_t action) noexcept {
        auto& self=*static_cast<Trace*>(p);
        if(self.done_ || action!=self.next_)self.bad_=true;
        Ja2LatePoolReply r{2,0};
        try {r=self.original_.event(self.original_.context,action);}catch(...){self.bad_=true;}
        if(r.status>2)self.bad_=true;
        if(action==5) {
            self.expected_=r.status==2?UINT32_MAX:r.status==1?0:r.success?1:0;
            self.next_=6;
        } else if(r.status) {
            self.expected_=UINT32_MAX;self.done_=true;
        } else if(action==2 && !r.success) {
            self.expected_=1;self.done_=true;
        } else if(action==6) {
            if(self.expected_==1)self.next_=7;else self.done_=true;
        } else if(action==7) self.done_=true;
        else ++self.next_;
        return r;
    }
public:
    explicit Trace(Ja2LatePoolHost host) noexcept :original_(host){}
    Ja2LatePoolHost host() noexcept {
        if(!original_.context || !original_.event)return original_;
        return {this,&event};
    }
    bool valid(uint32_t result) const noexcept {
        if(!original_.context || !original_.event)return !bad_ && result==UINT32_MAX;
        return !bad_ && done_ && result==expected_;
    }
};
}
