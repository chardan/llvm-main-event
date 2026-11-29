// RUN: %clang_cc1 -std=c++26 -fthe-main-event -fsyntax-only -verify %s
// RUN: %clang_cc1 -std=c++26 -fthe-main-event -DDIFFERENT_TYPES -fsyntax-only -verify %s
// RUN: %clang_cc1 -std=c++26 -fthe-main-event -DAFTER_DEFINITION -fsyntax-only -verify %s
// RUN: %clang_cc1 -std=c++26 -fthe-main-event -DNATIVE_FIRST -fsyntax-only -verify %s
// RUN: %clang_cc1 -std=c++26 -fthe-main-event -DNATIVE_SECOND -fsyntax-only -verify %s
// RUN: %clang_cc1 -std=c++26 -fthe-main-event -DOBJECT_MATCH -fsyntax-only -verify %s
// RUN: %clang_cc1 -std=c++26 -fthe-main-event -DOBJECT_MISMATCH -fsyntax-only -verify %s
// RUN: %clang_cc1 -std=c++26 -fthe-main-event -DOBJECT_NATIVE -fsyntax-only -verify %s
// RUN: %clang_cc1 -std=c++26 -fthe-main-event -DOBJECT_TYPE -fsyntax-only -verify %s

struct A {
  A(char **, char **) {}
};
struct B {
  B(char **, char **) {}
};
namespace app {
struct Parser {
  void operator()(int, char **) {}
} first, second;
}
namespace alias = app;

#if defined(DIFFERENT_TYPES)
int main(A);          // expected-note {{previous declaration is here}}
int main(B turkey) {} // expected-error {{conflicting types for 'main'}}
#elif defined(AFTER_DEFINITION)
int main(A turkey) {} // expected-note {{previous declaration is here}}
int main(B);          // expected-error {{conflicting types for 'main'}}
#elif defined(NATIVE_FIRST)
int main(int, char **); // expected-note {{previous declaration is here}}
int main(A turkey) {}   // expected-error {{conflicting types for 'main'}}
#elif defined(NATIVE_SECOND)
int main(A);              // expected-note {{previous declaration is here}}
int main(int, char **) {} // expected-error {{conflicting types for 'main'}}
#elif defined(OBJECT_MATCH)
// expected-no-diagnostics
int main(app::first);
int main(alias::first) {}
int main(::app::first);
#elif defined(OBJECT_MISMATCH)
int main(app::first);      // expected-note {{previous declaration is here}}
int main(app::second) {}   // expected-error {{conflicting types for 'main'}}
#elif defined(OBJECT_NATIVE)
int main(app::first); // expected-note {{previous declaration is here}}
int main() {}        // expected-error {{conflicting types for 'main'}}
#elif defined(OBJECT_TYPE)
int main(app::first);  // expected-note {{previous declaration is here}}
int main(A turkey) {} // expected-error {{conflicting types for 'main'}}
#else
// expected-no-diagnostics
using Alias = A;
int main(A);
int main(const Alias turkey) {
  static_assert(__is_same(decltype(turkey), const A));
}
int main(A);
#endif
