#pragma once
#include <cstdint>
namespace pool_write_calls {
class Trace {
    Ja2PoolWriteHost original_;
    uint8_t action_=0, pool_=0;
    int32_t item_=0;
    bool bad_=false, done_=false;
    uint32_t expected_=0;
    static Ja2PoolWriteReply event(void* p,uint8_t action,uint8_t pool,int32_t item) noexcept {
        auto& s=*static_cast<Trace*>(p);
        if(s.done_ || action!=s.action_ || pool!=s.pool_ || item!=(action==3?s.item_:0)) s.bad_=true;
        Ja2PoolWriteReply r{};
        try {r=s.original_.event(s.original_.context,action,pool,item);}
        catch(...) {s.bad_=true;r.status=1;}
        if(r.status || !r.success) {s.done_=true;s.expected_=r.status?UINT32_MAX:0;return r;}
        switch(action) {
        case 0: if(pool==0)s.pool_=1;else {s.action_=1;s.pool_=1;} break;
        case 1: s.action_=2;s.item_=0;break;
        case 2:
            if(s.item_<r.length)s.action_=3;
            else if(++s.pool_==10){s.done_=true;s.expected_=1;}
            else s.action_=1;
            break;
        case 3: ++s.item_;s.action_=2;break;
        default:s.bad_=true;
        }
        return r;
    }
public:
    explicit Trace(Ja2PoolWriteHost h) noexcept:original_(h){}
    Ja2PoolWriteHost host() noexcept {
        if(!original_.context || !original_.event)return original_;
        return {this,&event};
    }
    bool valid(uint32_t result) const noexcept {
        if(!original_.context || !original_.event)return result==UINT32_MAX;
        return !bad_ && done_ && result==expected_;
    }
};
}
