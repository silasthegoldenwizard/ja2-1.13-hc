#pragma once
#include <cstdint>
namespace pool_read_calls {
class Trace {
    Ja2PoolReadHost original_;
    uint8_t action_=0, pool_=0;
    int32_t value_=0,count_=0,slots_=0,last_=0;
    bool bad_=false,done_=false;
    uint32_t expected_=0;
    void nextPool() noexcept {
        if (++pool_==10) {done_=true;expected_=1;}
        else {action_=1;value_=0;}
    }
    void afterRepage() noexcept {
        action_=count_>0?3:4;value_=count_>0?count_:slots_;
    }
    static Ja2PoolReadReply event(void* p,uint8_t action,uint8_t pool,int32_t value) noexcept {
        auto& s=*static_cast<Trace*>(p);
        if(s.done_ || action!=s.action_ || pool!=s.pool_ || value!=s.value_)s.bad_=true;
        Ja2PoolReadReply r{};
        try {r=s.original_.event(s.original_.context,action,pool,value);}
        catch(...) {s.bad_=true;r.status=1;}
        if(r.status || !r.success) {s.done_=true;s.expected_=r.status?UINT32_MAX:0;return r;}
        switch(action) {
        case 0:
            if(pool==0)s.pool_=1;else {s.action_=1;s.pool_=1;}
            break;
        case 1:
            s.count_=r.count;s.slots_=r.slots;s.last_=r.last;
            if(r.action==0 || r.action>3 || (r.action==1 && (r.count || r.last || r.slots)) ||
               (r.action==2 && (r.count<=0 || r.last || r.slots)) ||
               (r.action==3 && (!r.count || r.slots<0 || (r.count>0 && r.slots<r.count)))) {
                s.done_=true;s.expected_=0;
            } else if(r.action==1)s.nextPool();
            else if(r.action==3) {s.action_=2;s.value_=r.last;}
            else {s.slots_=r.count;s.afterRepage();}
            break;
        case 2:s.afterRepage();break;
        case 3:s.action_=4;s.value_=s.slots_;break;
        case 4:
            if(s.count_>0){s.action_=5;s.value_=0;}else s.nextPool();
            break;
        case 5:if(++s.value_==s.count_)s.nextPool();break;
        default:s.bad_=true;
        }
        return r;
    }
public:
    explicit Trace(Ja2PoolReadHost h) noexcept:original_(h){}
    Ja2PoolReadHost host() noexcept {
        if(!original_.context || !original_.event)return original_;
        return {this,&event};
    }
    bool valid(uint32_t result) const noexcept {
        if(!original_.context || !original_.event)return result==UINT32_MAX;
        return !bad_ && done_ && result==expected_;
    }
};
}
