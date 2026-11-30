// RUN: %clang_cc1 -std=c++26 -fthe-main-event -fsyntax-only -verify %s
// expected-no-diagnostics

struct Arguments {
  template <class Iterator>
    requires __is_same(Iterator, char **)
  Arguments(Iterator, Iterator) {}
  Arguments(const Arguments &) = delete;
  Arguments(Arguments &&) = delete;
  ~Arguments() {}
  int count = 0;
};

int main(Arguments args) {
  auto count = [&] { return args.count; };
  (void)count();
}
