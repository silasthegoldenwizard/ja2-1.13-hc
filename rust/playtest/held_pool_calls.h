#pragma once
#include <cstdint>
namespace held_pool_calls {
class Trace {
    Ja2HeldPoolHost original_;
    unsigned next_=0;
    uint32_t expected_=0;
    bool done_,empty_,bad_=false;
    static Ja2HeldPoolReply event(void* p,uint8_t action) noexcept {
        auto& self=*static_cast<Trace*>(p);
        if(self.done_ || action!=self.next_)self.bad_=true;
        Ja2HeldPoolReply r{2,0,0,0};
        try {r=self.original_.event(self.original_.context,action);}catch(...){self.bad_=true;}
        if(r.status) {
            if(r.status>2)self.bad_=true;
            self.expected_=action==3 && r.status==1?0:UINT32_MAX;
            self.done_=true;
        } else if(action==0 && self.empty_) {
            self.expected_=1;self.done_=true;
        } else if(action==3 && (!r.success || r.position!=r.size)) {
            self.expected_=0;self.done_=true;
        } else if(action==4) {
            self.expected_=1;self.done_=true;
        } else ++self.next_;
        return r;
    }
public:
    Trace(bool selected,uint32_t version,bool empty,Ja2HeldPoolHost host) noexcept
        :original_(host),done_(!selected || version!=187),empty_(empty){}
    Ja2HeldPoolHost host() noexcept {
        if(!original_.context || !original_.event)return original_;
        return {this,&event};
    }
    bool valid(uint32_t result) const noexcept {
        if(!original_.context || !original_.event)return !bad_ && result==UINT32_MAX;
        return !bad_ && done_ && result==expected_;
    }
};
}
