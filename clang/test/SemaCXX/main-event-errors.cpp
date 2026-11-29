// RUN: %clang_cc1 -std=c++26 -fthe-main-event -DNO_CONSTRUCTOR -fsyntax-only -verify -verify-ignore-unexpected=note %s
// RUN: %clang_cc1 -std=c++26 -fthe-main-event -DPRIVATE_CONSTRUCTOR -fsyntax-only -verify -verify-ignore-unexpected=note %s
// RUN: %clang_cc1 -std=c++26 -fthe-main-event -DNOT_CALLABLE -fsyntax-only -verify -verify-ignore-unexpected=note %s
// RUN: %clang_cc1 -std=c++26 -fthe-main-event -DREFERENCE -fsyntax-only -verify -verify-ignore-unexpected=note %s

#if defined(NO_CONSTRUCTOR)
struct Arguments {
  Arguments();
};
int main(Arguments args) {} // expected-error {{no matching constructor}}
#elif defined(PRIVATE_CONSTRUCTOR)
class Arguments {
  Arguments(char **, char **);
};
int main(Arguments args) {} // expected-error {{calling a private constructor}}
#elif defined(NOT_CALLABLE)
int parser;
int main(parser) {} // expected-error {{not a function}}
#elif defined(REFERENCE)
struct Arguments {
  Arguments(char **, char **);
};
int main(Arguments &args) {} // expected-error {{reference}}
#endif
