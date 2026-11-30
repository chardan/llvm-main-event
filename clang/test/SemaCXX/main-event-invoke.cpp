// RUN: %clang_cc1 -std=c++26 -fthe-main-event -fsyntax-only -verify %s
// expected-no-diagnostics

struct Parser {
  template <class Count, class Vector>
    requires (__is_same(Count, int) && __is_same(Vector, char **))
  void operator()(Count, Vector) & {}
  void operator()(char **, char **) = delete;
  int count = 0;
} parser;

int main(parser) {
  (void)parser.count;
}
