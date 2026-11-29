// RUN: %clang_cc1 -std=c++26 -fmain-event -fsyntax-only -verify %s
// RUN: %clang_cc1 -std=c++26 -fmain-event -DTYPE -fsyntax-only -verify %s
// RUN: %clang_cc1 -std=c++26 -fmain-event -DSTATIC -fsyntax-only -verify %s
// RUN: %clang_cc1 -std=c++26 -fmain-event -DGLOBAL -fsyntax-only -verify %s
// expected-no-diagnostics

namespace app {
struct Arguments {
  Arguments(char **, char **) {}
};
struct Parser {
  void operator()(int, char **) {}
};
Parser parser;
}

struct Application {
  static inline app::Parser parser;
};

#if defined(TYPE)
int main(app::Arguments args) {}
#elif defined(STATIC)
int main(Application::parser) {}
#elif defined(GLOBAL)
int main(::app::parser) {}
#else
int main(app::parser) {}
#endif
