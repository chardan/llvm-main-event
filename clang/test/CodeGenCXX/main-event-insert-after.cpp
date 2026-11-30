// RUN: %clang_cc1 -std=c++26 -fthe-main-event -emit-llvm -o - %s | FileCheck %s

// This API is independent of the standard library and its container types.
struct Sink {
  int before_begin() const;
  void insert_after(int, char **, char **);
} sink;
extern "C" void user_body();

// CHECK-LABEL: define {{.*}}i32 @main(i32 {{.*}}, ptr {{.*}})
// CHECK: call {{.*}}@{{.*}}before_begin
// CHECK: call {{.*}}@{{.*}}insert_after
// CHECK: call void @user_body()
// CHECK: ret i32 0
int main(sink) {
  user_body();
}
