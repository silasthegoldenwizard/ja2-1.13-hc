#pragma once
#include <cstdint>
namespace pool_capture_calls {
class Trace {
    Ja2PoolCaptureHost original_;
    uint8_t slot_, next_=0;
    uint64_t size_=0, have_=0, pending_=0, publish_=0;
    uint32_t result_=0;
    bool bad_=false, done_=false, forwarding_=false, span_=false;
    void step(uint8_t a,uint64_t n,Ja2PoolCaptureReply r) noexcept {
        if(done_ || a!=next_) {bad_=true;return;}
        const uint64_t wanted=a==1?slot_:a==5||a==6?pending_:a==9?publish_:0;
        if(n!=wanted){bad_=true;return;}
        if(r.status) {
            if(r.status>2)bad_=true;
            result_=r.status==1 && a>=4 && a<=6?0:UINT32_MAX;
            span_=false;
            if(a>=4&&a<=6)next_=7;else done_=true;
            return;
        }
        if((a!=4 && a!=5 && (r.count||r.position)) || (a==5&&r.position)){bad_=true;return;}
        switch(a) {
        case 0:case 1:if(r.value)bad_=true;next_=a+1;break;
        case 2:case 3:
            if(r.value>1)bad_=true;
            next_=r.value?a+1:9;publish_=0;break;
        case 4:
            if(r.value>1)bad_=true;
            size_=r.count;result_=0;span_=false;
            if(!r.value||r.position)next_=7;
            else if(size_>INT32_MAX){result_=1;next_=7;}
            else if(!size_){span_=true;next_=7;}
            else {pending_=size_<16384?size_:16384;next_=5;}
            break;
        case 5:
            if(r.value>1)bad_=true;
            next_=r.value==1 && r.count==pending_?6:7;break;
        case 6:
            if(r.value)bad_=true;
            have_+=pending_;
            if(have_==size_){span_=true;next_=7;}
            else {pending_=size_-have_<16384?size_-have_:16384;next_=5;}
            break;
        case 7:
            if(r.value)bad_=true;
            if(span_)next_=8;else done_=true;break;
        case 8:
            if(r.value && r.value<=size_){publish_=r.value;next_=9;}
            else {result_=0;done_=true;}break;
        case 9:
            if(r.value)bad_=true;
            result_=1;done_=true;break;
        default:bad_=true;
        }
    }
    static Ja2PoolCaptureReply event(void* p,uint8_t a,uint64_t n) noexcept {
        auto& self=*static_cast<Trace*>(p);
        if(self.forwarding_){self.bad_=true;return {3,0,0,0};}
        self.forwarding_=true;Ja2PoolCaptureReply r{2,0,0,0};
        try {r=self.original_.event(self.original_.context,a,n);}catch(...){self.bad_=true;}
        self.forwarding_=false;self.step(a,n,r);return r;
    }
public:
    Trace(uint8_t slot,Ja2PoolCaptureHost host) noexcept:original_(host),slot_(slot){}
    Ja2PoolCaptureHost host() noexcept {
        if(!original_.context||!original_.event)return original_;
        return {this,&event};
    }
    bool valid(uint32_t result) const noexcept {
        if(!original_.context||!original_.event)return !done_&&!bad_&&result==UINT32_MAX;
        return !bad_&&done_&&result==result_;
    }
};
}
