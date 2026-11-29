// RUN: %clang_cc1 -std=c++26 -fthe-main-event -fsyntax-only -verify %s
// RUN: %clang_cc1 -std=c++26 -fthe-main-event -DUNNAMED -fsyntax-only -verify %s
// RUN: %clang_cc1 -std=c++26 -fthe-main-event -DNODISCARD -fsyntax-only -verify %s
// RUN: %clang_cc1 -std=c++26 -fthe-main-event -DEXPRESSION -fsyntax-only -verify -verify-ignore-unexpected=note %s
// RUN: %clang_cc1 -std=c++26 -fthe-main-event -DHEADER_SCOPE -fsyntax-only -verify %s
// RUN: %clang_cc1 -std=c++26 -fthe-main-event -DHEADER_GLOBAL -fsyntax-only -verify %s

#if defined(HEADER_SCOPE)
struct Arguments { Arguments(char **, char **) {} };
int main(Arguments turkey) noexcept(sizeof(turkey) > 0) {} // expected-error {{undeclared identifier 'turkey'}}
#elif defined(HEADER_GLOBAL)
// expected-no-diagnostics
constexpr bool turkey = false;
struct Arguments { Arguments(char **, char **) {} };
int main(Arguments turkey) noexcept(turkey) {
  static_assert(__is_same(decltype(turkey), Arguments));
}
#elif defined(NODISCARD)
struct Parser {
  [[nodiscard]] int operator()(int, char **) { return 63; }
} parser;
int main(parser) {} // expected-warning {{ignoring return value}}
#elif defined(EXPRESSION)
struct Parser { void operator()(int, char **) {} } parser;
Parser &get_parser() { return parser; }
int main(get_parser()) {} // expected-error {{expected identifier}}
#else
// expected-no-diagnostics
constexpr int argc = 17, argv = 19, args = 91;
struct Arguments {
  Arguments(char **, char **) {}
  Arguments(const Arguments &) = delete;
  Arguments(Arguments &&) = delete;
};
#if defined(UNNAMED)
int main(const Arguments) {
  static_assert(args == 91);
#else
int main(const Arguments turkey) {
  static_assert(__is_same(decltype(turkey), const Arguments));
#endif
  static_assert(argc == 17 && argv == 19);
}
#endif
