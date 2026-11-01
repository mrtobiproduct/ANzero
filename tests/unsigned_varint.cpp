// Public deterministic regression data; this program never generates wallet keys.
#include <cassert>
#include <cstdint>
#include <iostream>
#include <type_traits>
#include "common/varint.h"
enum RefreshType { RefreshFull, RefreshOptimizeCoinbase, RefreshNoCoinbase };
enum RangeProofType { Borromean, Bulletproof, MultiOutput, Padded };
struct Transfer { enum { Pending, InPool, Failed } state; };
template<class T> void round_trip(T value) {
  using U=typename std::make_unsigned<T>::type;
  static_assert(sizeof(U)==sizeof(T),"Unexpected storage width");
  const U input=static_cast<U>(value);
  const std::string wire=tools::get_varint_data(input);
  U output=0;
  const int read=tools::read_varint(wire.begin(),wire.end(),output);
  assert(read==static_cast<int>(wire.size()));
  assert(input==output);
}
int main() {
  for(int i=0;i<3;++i) {
    round_trip(static_cast<RefreshType>(i));
    round_trip(static_cast<decltype(Transfer::state)>(i));
  }
  for(int i=0;i<4;++i)round_trip(static_cast<RangeProofType>(i));
  for(uint64_t i: {UINT64_C(0),UINT64_C(1),UINT64_C(127),UINT64_C(128),UINT64_C(255),UINT64_C(16384),UINT64_MAX})round_trip(i);
  round_trip(int32_t(-1));round_trip(int64_t(-1));round_trip(uint8_t(255));
  assert(tools::get_varint_data(uint32_t(128))==std::string("\x80\x01",2));
  std::cout<<"PASS std::make_unsigned enum/integer widths and varint round trips (not the complete wallet serializer).\n";
}
