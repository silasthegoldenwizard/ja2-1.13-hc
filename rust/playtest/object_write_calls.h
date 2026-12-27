#pragma once
#include <cstdint>
namespace object_write_calls {
class Trace {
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
    Trace(Ja2ObjectWriteHost h,uint8_t kind,uint8_t map) noexcept:original_(h),kind_(kind),map_(map),next_(kind==1?3:0),counting_(kind==1){}
    Ja2ObjectWriteHost host() noexcept {if(!original_.context||!original_.event||kind_>3||map_>1)return original_;return {this,event};}
    bool valid(uint32_t result) const noexcept {
        if(!original_.context||!original_.event||kind_>3||map_>1)return result==2;
        return !bad_&&done_&&result==result_;
    }
};
}
