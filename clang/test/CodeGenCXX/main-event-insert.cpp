// RUN: %clang_cc1 -std=c++26 -fthe-main-event -emit-llvm -o - %s | FileCheck %s

// Minimal declarations make the injected library calls visible without a
// dependency on a particular standard library implementation.
namespace std {
template <class Container> int begin(Container &);
template <class Container> int inserter(Container &, int);
template <class Iterator, class Output> Output copy(Iterator, Iterator, Output);
}

struct Sink {} sink;
extern "C" void user_body();

// CHECK-LABEL: define {{.*}}i32 @main(i32 {{.*}}, ptr {{.*}})
// CHECK: call {{.*}}@_ZSt5begin
// CHECK: call {{.*}}@_ZSt8inserter
// CHECK: call {{.*}}@_ZSt4copy
// CHECK: call void @user_body()
// CHECK: ret i32 0
int main(sink) {
  user_body();
}
