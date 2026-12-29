#pragma once
#include <atomic>
#include <cstdint>
namespace object_read_calls {
// Observe the existing synchronous callback. Never issue an extra host action.
class ShellTrace {
public:
    enum Kind { Physics, Leave, Cursor, Shell };
    inline static std::atomic<unsigned long long> visits[3]{}, slots{}, lists{}, items{};

    ShellTrace(Ja2ObjectReadHost original, Kind kind) noexcept
        : original_(original), kind_(kind), expected_(kind == Cursor ? 1 : 0) {}

    Ja2ObjectReadHost host() noexcept {
        if (!original_.context || !original_.event) return original_;
        return {this, event};
    }

    bool valid(uint32_t result) const noexcept {
        if (result != 1 || bad_) return false;
        if (kind_ == Shell) return identified_;
        return (kind_ != Physics || counted_) && seen_ == expected_;
    }

private:
    inline static thread_local ShellTrace* consumer_ = nullptr;
    Ja2ObjectReadHost original_;
    Kind kind_;
    uint64_t expected_, seen_ = 0;
    bool bad_ = false, identified_ = false, counted_ = false;

    static Ja2ObjectReadReply event(void* p, uint8_t op, uint32_t arg) noexcept {
        auto& self = *static_cast<ShellTrace*>(p);
        const bool child = (self.kind_ == Physics && op == 5) ||
                           (self.kind_ == Leave && op == 3) ||
                           (self.kind_ == Cursor && op == 1);
        auto* previous = consumer_;
        const auto before = self.seen_;
        if (child) consumer_ = &self;
        auto reply = self.original_.event(self.original_.context, op, arg);
        consumer_ = previous;
        if (child && self.seen_ != before + 1) self.bad_ = true;
        if (reply.status) {
            self.bad_ = true;
        } else if (self.kind_ == Shell && op == 0) {
            if (self.identified_ || !previous || reply.value != previous->kind_) {
                self.bad_ = true;
            } else {
                ++visits[reply.value];
                ++previous->seen_;
                self.identified_ = true;
            }
        } else if (self.kind_ == Physics && op == 2) {
            if (self.counted_ || reply.value > 50) self.bad_ = true;
            self.counted_ = true;
            self.expected_ = reply.value;
            slots += reply.value;
        } else if (self.kind_ == Leave && op == 1) {
            if (!reply.value || reply.value > 1000) self.bad_ = true;
            ++lists;
            items += reply.value;
            self.expected_ += reply.value;
        }
        return reply;
    }
};

class Trace {
 Ja2ObjectReadHost original_; uint8_t kind_,next_; uint32_t count_=0,index_=0,result_=2,max_=0,fields_=0,item_=0;
 bool bad_=false,done_=false;
 static Ja2ObjectReadReply event(void* p,uint8_t a,uint32_t v) noexcept {
  auto& s=*static_cast<Trace*>(p);
  if(s.done_||a!=s.next_||v!=((a==6||a==7||a==8||a==9||a==16||a==17||a==18||a==21||a==22)?s.index_:0))s.bad_=true;
  Ja2ObjectReadReply r{};
  try {r=s.original_.event(s.original_.context,a,v);}catch(...){s.bad_=true;r.status=1;}
  if(r.status){s.done_=true;s.result_=2;return r;}
  if(a!=1&&a!=5&&a!=8&&a!=7&&a!=14&&a!=15&&a!=20&&a!=21&&a!=22&&!r.value){s.done_=true;s.result_=0;return r;}
  switch(a){
  case 0:s.next_=1;break;
  case 1:if(r.value<102){if(s.kind_!=1){s.done_=true;s.result_=0;}else s.next_=10;}else s.next_=2;break;
  case 2:s.next_=s.kind_==1?14:3;break;
  case 14:s.item_=r.value;s.next_=20;break;
  case 20:s.max_=r.value;if(s.item_>=s.max_){s.done_=true;s.result_=0;}else s.next_=3;break;
  case 3:s.next_=4;break;
  case 4:s.next_=s.kind_==3?15:5;break;
  case 15:if(static_cast<int32_t>(r.value)<0||r.value==INT32_MAX){s.done_=true;s.result_=0;}else s.next_=5;break;
  case 5:s.count_=r.value;s.next_=s.count_?6:(s.kind_==1?13:19);break;
  case 6:s.next_=s.kind_==0?16:(s.kind_==1?7:18);break;
  case 7:s.fields_=r.value;s.next_=(r.value&1)?21:(r.value&2)?22:8;break;
  case 21:if(r.value>=s.max_){s.done_=true;s.result_=0;}else s.next_=(s.fields_&2)?22:8;break;
  case 22:if(r.value>=s.max_){s.done_=true;s.result_=0;}else s.next_=8;break;
  case 8:s.next_=r.value?9:18;break;
  case 9:s.next_=18;break;
  case 10:s.next_=11;break;
  case 11:s.next_=12;break;
  case 12:s.next_=13;break;
  case 13:s.next_=19;break;
  case 16:s.next_=17;break;
  case 17:s.next_=18;break;
  case 18:++s.index_;s.next_=s.index_<s.count_?6:(s.kind_==1?13:19);break;
  case 19:s.done_=true;s.result_=1;break;
  default:s.bad_=true;
  }
  return r;
 }
public:
 Trace(Ja2ObjectReadHost h,uint8_t kind) noexcept:original_(h),kind_(kind),next_(kind==1?0:kind==0?3:1){}
 Ja2ObjectReadHost host() noexcept {if(!original_.context||!original_.event||kind_>3)return original_;return {this,event};}
 bool valid(uint32_t result)const noexcept {if(!original_.context||!original_.event||kind_>3)return result==2;return !bad_&&done_&&result==result_;}
};
}
