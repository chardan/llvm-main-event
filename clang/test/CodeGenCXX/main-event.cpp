// RUN: %clang_cc1 -std=c++26 -fthe-main-event -emit-llvm -o - %s | FileCheck %s --check-prefix=CONSTRUCT
// RUN: %clang_cc1 -std=c++26 -fthe-main-event -DINVOKE -emit-llvm -o - %s | FileCheck %s --check-prefix=INVOKE

extern "C" void user_body() noexcept;

#ifndef INVOKE
struct Arguments {
  Arguments(char **, char **) noexcept;
  Arguments(const Arguments &) = delete;
  ~Arguments() noexcept;
};

// CONSTRUCT-LABEL: define {{.*}}i32 @main(i32 {{.*}}, ptr {{.*}})
// CONSTRUCT: call {{.*}}@_ZN9ArgumentsC1E
// CONSTRUCT: call void @user_body()
// CONSTRUCT: call {{.*}}@_ZN9ArgumentsD1Ev
// CONSTRUCT: ret i32 0
int main(Arguments args) {
  user_body();
}
#else
struct Parser {
  void operator()(int, char **) noexcept;
} parser;

// INVOKE-LABEL: define {{.*}}i32 @main(i32 {{.*}}, ptr {{.*}})
// INVOKE: call {{.*}}@_ZN6ParserclEiPPc
// INVOKE: call void @user_body()
// INVOKE: ret i32 0
int main(parser) {
  user_body();
}
#endif
