#!/usr/bin/env python3
"""Compile and execute the Main Event experiment's integration checks."""

import argparse
from pathlib import Path
import subprocess
import tempfile
import textwrap
import unittest


class MainEventTests(unittest.TestCase):
    compiler = None

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="main-event-")
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)

    def compile(self, source, *, enabled=True, syntax_only=False, extra_flags=()):
        path = self.directory / "test.cpp"
        path.write_text(textwrap.dedent(source))
        executable = self.directory / "test"
        command = [self.compiler, "--driver-mode=g++", "-std=c++26"]
        if enabled:
            command.append("-fthe-main-event")
        if syntax_only:
            command.append("-fsyntax-only")
        command += list(extra_flags)
        command += [str(path), "-o", str(executable)]
        result = subprocess.run(command, text=True, capture_output=True)
        return result, executable

    def run_program(self, source, *, arguments=(), status=0, enabled=True):
        result, executable = self.compile(source, enabled=enabled)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = subprocess.run(
            [str(executable), *arguments], text=True, capture_output=True
        )
        self.assertEqual(result.returncode, status, result.stderr)
        return result

    def reject(self, source, diagnostic, *, enabled=True, extra_flags=()):
        result, _ = self.compile(source, enabled=enabled, syntax_only=True,
                                 extra_flags=extra_flags)
        self.assertNotEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("PLEASE submit a bug report", result.stderr)
        self.assertIn(diagnostic, result.stderr)

    def test_range_construction_lifetime_and_no_copies(self):
        self.run_program("""
            extern "C" void abort();
            int state = 0;
            struct Check {
              ~Check() { if (state != 2) abort(); }
            } check;
            struct Arguments {
              char **first, **last;
              Arguments(char **b, char **e) : first(b), last(e) {
                if (state != 0 || e - b != 3 || *e != nullptr) abort();
                state = 1;
              }
              Arguments(const Arguments &) = delete;
              Arguments(Arguments &&) = delete;
              ~Arguments() { if (state != 1) abort(); state = 2; }
            };
            int main(Arguments args) {
              if (state != 1 || args.first[1][0] != 'a' ||
                  args.first[2][0] != 'b') abort();
              auto size = [&] { return args.last - args.first; };
              if (size() != 3) abort();
            }
        """, arguments=("alpha", "beta"))

    def test_constrained_constructor(self):
        self.run_program("""
            struct Arguments {
              int count;
              template<class I> requires __is_same(I, char **)
              Arguments(I b, I e) : count(e - b) {}
            };
            int main(Arguments args) { return args.count; }
        """, arguments=("alpha",), status=2)

    def test_existing_object_called_once_after_global_initialization(self):
        self.run_program("""
            extern "C" void abort();
            int state = 0;
            struct Result { ~Result() { state = 3; } };
            struct Parser {
              int count = 0;
              Parser() { state = 1; }
              Result operator()(int n, char **v) & {
                if (state != 1 || n != 2 || v[n] != nullptr) abort();
                count = n;
                state = 2;
                return {};
              }
              void operator()(char **, char **) = delete;
              ~Parser() { if (state != 3) abort(); }
            } parser;
            int main(parser) {
              if (state != 3 || parser.count != 2) abort();
              { auto nested = [] { return 7; }; if (nested() != 7) abort(); }
            }
        """, arguments=("alpha",))

    def test_callable_lambda(self):
        self.run_program("""
            int count;
            auto parser = [](int n, char **) { count = n; };
            int main(parser) { return count; }
        """, arguments=("alpha", "beta"), status=3)

    def test_constructor_exception_caught_by_function_try_block(self):
        self.run_program("""
            struct Arguments {
              Arguments(char **, char **) { throw 23; }
            };
            int main(Arguments args) try { return 99; }
            catch (int value) { return value; }
        """, status=23)

    def test_call_exception_caught_by_function_try_block(self):
        self.run_program("""
            struct Parser { void operator()(int, char **) { throw 24; } } parser;
            int main(parser) try { return 99; }
            catch (int value) { return value; }
        """, status=24)

    def test_destructor_exception_caught_by_function_try_block(self):
        self.run_program("""
            struct Arguments {
              Arguments(char **, char **) {}
              ~Arguments() noexcept(false) { throw 25; }
            };
            int main(Arguments args) try { return 0; }
            catch (int value) { return value; }
        """, status=25)

    def test_vector_and_existing_object_examples(self):
        for name in ("construct.cpp", "invoke.cpp", "insert-existing.cpp"):
            with self.subTest(name=name):
                source = (Path(__file__).parent / name).read_text()
                result = self.run_program(source, arguments=("alpha", "beta gamma"))
                self.assertEqual(result.stdout,
                                 "3 arguments (including the program name)\n"
                                 "alpha\nbeta gamma\n")

    def test_type_alias(self):
        self.run_program("""
            struct Arguments { Arguments(char **, char **) {} };
            using Args = Arguments;
            int main(Args args) {}
        """)

    def test_qualified_object_names(self):
        for name in ("app::parser", "::app::parser", "alias::parser",
                     "Application::parser"):
            with self.subTest(name=name):
                self.run_program("""
                    namespace app {
                    struct Parser {
                      int count;
                      void operator()(int n, char **) { count = n; }
                    } parser;
                    }
                    namespace alias = app;
                    struct Application { static inline app::Parser parser; };
                    int main(OBJECT) {
                      return OBJECT.count;
                    }
                """.replace("OBJECT", name), arguments=("alpha",), status=2)

    def test_qualified_type_names(self):
        for declaration in ("app::Arguments args", "::app::Arguments args",
                            "app::Args args", "app::Arguments"):
            with self.subTest(declaration=declaration):
                self.run_program("""
                    namespace app {
                    struct Arguments { Arguments(char **, char **) {} };
                    using Args = Arguments;
                    }
                    int main(DECLARATION) {}
                """.replace("DECLARATION", declaration))

    def test_existing_sequence_is_populated_in_order(self):
        for container in ("list", "vector", "forward_list"):
            with self.subTest(container=container):
                self.run_program("""
                    #include <algorithm>
                    #include <forward_list>
                    #include <iterator>
                    #include <list>
                    #include <ranges>
                    #include <string>
                    #include <vector>
                    namespace app {
                    std::CONTAINER<std::string> args{"existing"};
                    }
                    int main(app::args) {
                      if (std::ranges::distance(app::args) != 4) return 1;
                      auto it = app::args.begin();
                      if (it->empty()) return 2;
                      if (*++it != "alpha") return 3;
                      if (*++it != "beta gamma") return 4;
                      if (*++it != "existing") return 5;
                    }
                """.replace("CONTAINER", container),
                                 arguments=("alpha", "beta gamma"))

    def test_callable_sequence_is_invoked(self):
        self.run_program("""
            #include <algorithm>
            #include <iterator>
            #include <string>
            #include <vector>
            struct Parser : std::vector<std::string> {
              int count;
              void operator()(int n, char **) { count = n; }
            } parser;
            int main(parser) {
              if (!parser.empty()) return 99;
              return parser.count;
            }
        """, arguments=("alpha", "beta"), status=3)

    def test_custom_after_insertion_without_standard_library(self):
        self.run_program("""
            struct Arguments {
              int position = 99;
              char **first = nullptr, **last = nullptr;
              int before_begin() const { return -1; }
              void insert_after(int p, char **b, char **e) {
                position = p; first = b; last = e;
              }
            } args;
            int main(args) {
              if (args.position != -1 || *args.last != nullptr) return 99;
              return args.last - args.first;
            }
        """, arguments=("alpha", "beta"), status=3)

    def test_callable_precedes_after_insertion(self):
        self.run_program("""
            struct Parser {
              int count;
              int before_begin() = delete;
              void insert_after(int, char **, char **) = delete;
              void operator()(int n, char **) { count = n; }
            } parser;
            int main(parser) { return parser.count; }
        """, arguments=("alpha",), status=2)

    def test_after_insertion_exception_caught_by_function_try_block(self):
        self.run_program("""
            struct Arguments {
              int before_begin() const { return -1; }
              void insert_after(int, char **, char **) { throw 32; }
            } args;
            int main(args) try { return 99; }
            catch (int code) { return code; }
        """, status=32)

    def test_inherited_call_operator(self):
        self.run_program("""
            struct Base {
              int count;
              void operator()(int n, char **) { count = n; }
            };
            struct Parser : Base {};
            Parser parser;
            int main(parser) { return parser.count; }
        """, arguments=("alpha",), status=2)

    def test_function_pointer_conversion_is_invoked(self):
        self.run_program("""
            int count;
            void parse(int n, char **) { count = n; }
            struct Parser {
              using Function = void (*)(int, char **);
              operator Function() const { return parse; }
            } parser;
            int main(parser) { return count; }
        """, arguments=("alpha",), status=2)

    def test_insertion_exception_caught_by_function_try_block(self):
        self.run_program("""
            #include <algorithm>
            #include <iterator>
            #include <string>
            #include <vector>
            struct Arguments : std::vector<std::string> {
              iterator insert(const_iterator, const std::string &) { throw 31; }
            } args;
            int main(args) try { return 99; }
            catch (int code) { return code; }
        """, arguments=("alpha",), status=31)

    def test_invalid_call_is_not_replaced_with_insertion(self):
        self.reject("""
            #include <algorithm>
            #include <iterator>
            #include <string>
            #include <vector>
            struct Parser : std::vector<std::string> {
              void operator()(int) {}
            } parser;
            int main(parser) {}
        """, "no matching function")

    def test_private_call_is_not_replaced_with_insertion(self):
        self.reject("""
            #include <algorithm>
            #include <iterator>
            #include <string>
            #include <vector>
            class Parser : public std::vector<std::string> {
              void operator()(int, char **) {}
            } parser;
            int main(parser) {}
        """, "private")

    def test_insertion_requires_visible_library_declarations(self):
        self.reject("struct Sink {} sink; int main(sink) {}",
                    "undeclared identifier 'std'")

    def test_invalid_sequence_has_ordinary_diagnostic(self):
        self.reject("""
            #include <algorithm>
            #include <iterator>
            struct Sink {} sink;
            int main(sink) {}
        """, "no matching function")

    def test_unnamed_type(self):
        self.run_program("""
            struct Arguments { Arguments(char **, char **) {} };
            int main(Arguments) {}
        """)

    def test_standard_signatures(self):
        for source, arguments, status in (
            ("int main() {}", (), 0),
            ("int main(int n, char **) { return n; }", ("a",), 2),
            ("int main(int n) { return n; }", ("a",), 2),
            ("int main(int n, char **v, char **env) { return env ? n : 99; }",
             ("a",), 2),
        ):
            with self.subTest(source=source):
                self.run_program(source, arguments=arguments, status=status)

    def test_disabled_flag_preserves_standard_rejection(self):
        self.reject("""
            struct Arguments { Arguments(char **, char **) {} };
            int main(Arguments args) {}
        """, "first parameter", enabled=False)
        self.reject("""
            struct Parser { void operator()(int, char **) {} } parser;
            int main(parser) {}
        """, "main cannot be declared as a variable", enabled=False)

    def test_standard_library_with_flag_disabled(self):
        self.run_program("""
            #include <vector>
            int main() { std::vector<int> values{1, 2, 3}; return values.size(); }
        """, enabled=False, status=3)

    def test_function_pointer_declarators(self):
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                self.run_program("""
                    using Callback = int (*)(int);
                    int identity(int n) { return n; }
                    int invoke(int (*callback)(int)) { return callback(7); }
                    int main() { Callback callback = identity; return invoke(callback); }
                """, enabled=enabled, status=7)

    def test_precompiled_header_round_trip(self):
        sources = (
            """
                struct Arguments {
                  int count;
                  Arguments(char **b, char **e) : count(e - b) {}
                };
                int main(Arguments args) { return args.count; }
            """,
            """
                struct Parser {
                  int count;
                  void operator()(int n, char **) { count = n; }
                } parser;
                int main(parser) { return parser.count; }
            """,
            """
                #include <algorithm>
                #include <iterator>
                #include <vector>
                namespace app { std::vector<const char *> args; }
                int main(app::args) { return app::args.size(); }
            """,
            """
                #include <forward_list>
                #include <ranges>
                namespace app { std::forward_list<const char *> args; }
                int main(app::args) { return std::ranges::distance(app::args); }
            """,
        )
        for source in sources:
            with self.subTest(source=source):
                header = self.directory / "main.hpp"
                header.write_text(textwrap.dedent(source))
                pch = self.directory / "main.pch"
                empty = self.directory / "empty.cpp"
                empty.write_text("")
                executable = self.directory / "from-pch"
                command = [self.compiler, "--driver-mode=g++", "-std=c++26",
                           "-fthe-main-event"]
                result = subprocess.run(
                    [*command, "-x", "c++-header", str(header), "-o", str(pch)],
                    text=True, capture_output=True,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                result = subprocess.run(
                    [*command, "-include-pch", str(pch), str(empty),
                     "-o", str(executable)],
                    text=True, capture_output=True,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                result = subprocess.run([str(executable), "alpha"])
                self.assertEqual(result.returncode, 2)

    def test_invalid_constructor_has_ordinary_diagnostic(self):
        self.reject("""
            struct Arguments { Arguments() {} };
            int main(Arguments args) {}
        """, "no matching constructor")

    def test_private_constructor_has_ordinary_diagnostic(self):
        self.reject("""
            class Arguments { Arguments(char **, char **) {} };
            int main(Arguments args) {}
        """, "private constructor")

    def test_non_callable_object_has_ordinary_diagnostic(self):
        self.reject("int parser; int main(parser) {}", "not a function")

    def test_deleted_call_has_ordinary_diagnostic(self):
        self.reject("""
            struct Parser { void operator()(int, char **) = delete; } parser;
            int main(parser) {}
        """, "deleted")

    def test_reference_is_not_constructible_from_range(self):
        self.reject("""
            struct Arguments { Arguments(char **, char **) {} };
            int main(Arguments &args) {}
        """, "reference")

    def test_generated_local_is_out_of_scope_in_handler(self):
        self.reject("""
            struct Arguments { Arguments(char **, char **) {} };
            int main(Arguments args) try {} catch (...) { (void)args; }
        """, "undeclared identifier 'args'")

    def test_duplicate_local_is_rejected(self):
        self.reject("""
            struct Arguments { Arguments(char **, char **) {} };
            int main(Arguments args) { int args; }
        """, "redefinition")

    def test_standard_return_type_rule_is_preserved(self):
        self.reject("""
            struct Arguments { Arguments(char **, char **) {} };
            void main(Arguments args) {}
        """, "'main' must return 'int'")

    def test_redeclaration_preserves_definition_constness(self):
        for const in (False, True):
            with self.subTest(const=const):
                self.run_program("""
                    struct Arguments {
                      int count;
                      Arguments(char **b, char **e) : count(e - b) {}
                      Arguments(const Arguments &) = delete;
                      Arguments(Arguments &&) = delete;
                    };
                    using Alias = Arguments;
                    int main(FORWARD);
                    int main(DEFINITION turkey) {
                      static_assert(__is_same(decltype(turkey), DEFINITION));
                      MUTATE
                      return turkey.count;
                    }
                    int main(Arguments);
                """.replace("FORWARD", "Arguments" if const else "const Arguments")
                     .replace("DEFINITION", "const Alias" if const else "Alias")
                     .replace("MUTATE", "" if const else "++turkey.count;"),
                                 arguments=("alpha",), status=2 if const else 3)

    def test_conflicting_source_declarations_are_rejected_before_lowering(self):
        prefix = """
            struct A { A(char **, char **) {} };
            struct B { B(char **, char **) {} };
            using NativeEntry = int(int, char **);
        """
        for declarations in (
            "int main(A); int main(B args) {}",
            "int main(A args) {} int main(B);",
            "int main(int, char **); int main(A args) {}",
            "int main(A); int main(int, char **) {}",
            "int main(); int main(A args) {}",
            "int main(A); int main() {}",
            "NativeEntry main; int main(A args) {}",
            "int main(A); NativeEntry main;",
        ):
            with self.subTest(declarations=declarations):
                self.reject(prefix + declarations, "conflicting types for 'main'")

    def test_object_redeclarations_preserve_entity_identity(self):
        self.run_program("""
            namespace app {
            struct Parser {
              int count;
              void operator()(int n, char **) { count = n; }
            } parser;
            }
            namespace alias = app;
            int main(app::parser);
            int main(alias::parser) { return app::parser.count; }
            int main(::app::parser);
        """, arguments=("alpha",), status=2)
        prefix = """
            struct Parser {
              Parser() = default;
              Parser(char **, char **) {}
              void operator()(int, char **) {}
            } first, second;
        """
        for declarations in (
            "int main(first); int main(second) {}",
            "int main(first) {} int main(second);",
            "int main(first); int main(Parser args) {}",
            "int main(Parser); int main(first) {}",
            "int main(first); int main() {}",
            "int main(int, char **); int main(first) {}",
        ):
            with self.subTest(declarations=declarations):
                self.reject(prefix + declarations, "conflicting types for 'main'")

    def test_unnamed_const_object_lives_until_body_locals_are_destroyed(self):
        self.run_program("""
            extern "C" void abort();
            int state;
            constexpr int args = 91;
            struct Check { ~Check() { if (state != 3) abort(); } } check;
            struct Arguments {
              Arguments(char **b, char **e) {
                if (e - b != 2 || *e) abort();
                state = 1;
              }
              Arguments(const Arguments &) = delete;
              Arguments(Arguments &&) = delete;
              ~Arguments() { if (state != 2) abort(); state = 3; }
            };
            struct Local {
              ~Local() { if (state != 1) abort(); state = 2; }
            };
            int main(const Arguments) {
              static_assert(args == 91);
              if (state != 1) abort();
              Local local;
            }
        """, arguments=("alpha",))

    def test_native_inputs_do_not_shadow_user_names(self):
        self.run_program("""
            constexpr int argc = 17;
            constexpr int argv = 19;
            struct Arguments {
              int count;
              Arguments(char **b, char **e) : count(e - b) {}
            };
            int main(Arguments turkey) {
              static_assert(argc == 17 && argv == 19);
              return turkey.count;
            }
        """, arguments=("alpha",), status=2)

    def test_parser_result_is_discarded_with_ordinary_nodiscard_diagnostics(self):
        source = """
            struct Parser {
              [[nodiscard]] int operator()(int, char **) { return 63; }
            } parser;
            int main(parser) {}
        """
        result, executable = self.compile(source)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("ignoring return value", result.stderr)
        result = subprocess.run([str(executable)], capture_output=True)
        self.assertEqual(result.returncode, 0)
        self.reject(source, "ignoring return value",
                    extra_flags=("-Werror=unused-result",))

    def test_callback_can_record_failure_and_allow_body_to_run(self):
        self.run_program("""
            int reported;
            struct MagicArgs {
              using Handler = void (*)(int);
              Handler handler;
              bool failed_ = false;
              MagicArgs(Handler h) : handler(h) {}
              void operator()(int, char **) {
                try { throw 17; }
                catch (int error) { failed_ = true; handler(error); }
              }
              bool failed() const { return failed_; }
            } args([](int error) { reported = error; });
            int main(args) {
              if (reported != 17 || !args.failed()) return 99;
              return 2;
            }
        """, status=2)

    def test_existing_function_and_function_pointer(self):
        for name in ("parse", "parser"):
            with self.subTest(name=name):
                self.run_program("""
                    int count;
                    void parse(int n, char **) { count = n; }
                    auto parser = &parse;
                    int main(OBJECT) { return count; }
                """.replace("OBJECT", name), arguments=("alpha",), status=2)

    def test_object_form_requires_a_name(self):
        prefix = """
            struct Parser { void operator()(int, char **) {} } parser;
            Parser &get_parser() { return parser; }
        """
        for expression in ("get_parser()", "parser = parser"):
            with self.subTest(expression=expression):
                self.reject(prefix + "int main(" + expression + ") {}",
                            "expected identifier")

    def test_main_is_not_a_function_template(self):
        # Existing Clang rejects dependent main parameter types before reaching
        # its template-specific check; retain those standard diagnostics.
        self.reject("template<class T> int main(T args) {}", "first parameter")
        self.reject("int main(auto args) {}", "first parameter")

    def test_deferred_name_has_body_scope_in_the_function_header(self):
        self.reject("""
            struct Arguments { Arguments(char **, char **) {} };
            int main(Arguments turkey) noexcept(sizeof(turkey) > 0) {}
        """, "undeclared identifier 'turkey'")
        self.run_program("""
            constexpr bool turkey = false;
            struct Arguments { Arguments(char **, char **) {} };
            int main(Arguments turkey) noexcept(turkey) {
              static_assert(__is_same(decltype(turkey), Arguments));
            }
        """)

    def test_span_views_native_pointers_without_adapting_element_types(self):
        self.run_program("""
            #include <span>
            int main(const std::span<char* const> args) { return args.size(); }
        """, arguments=("alpha",), status=2)
        self.reject("""
            #include <span>
            #include <string_view>
            int main(std::span<std::string_view> args) {}
        """, "no matching constructor")

    def test_const_existing_sequence_is_not_reinitialized(self):
        self.reject("""
            #include <forward_list>
            #include <string>
            const std::forward_list<std::string> args;
            int main(args) {}
        """, "no matching member function")

    def test_source_declaration_checks_survive_precompiled_headers(self):
        prefix = """
            struct A {
              int count;
              A(char **b, char **e) : count(e - b) {}
            };
            struct B { B(char **, char **) {} };
            namespace app {
            struct Parser {
              int count;
              void operator()(int n, char **) { count = n; }
            } first, second;
            }
            namespace alias = app;
        """
        cases = (
            ("int main(A);", "int main(const A turkey) { return turkey.count; }", True),
            ("int main(A);", "int main(B turkey) {}", False),
            ("int main(A);", "int main(int, char **) {}", False),
            ("int main(int, char **);", "int main(A turkey) {}", False),
            ("int main(app::first);", "int main(alias::first) { return app::first.count; }", True),
            ("int main(app::first);", "int main(app::second) {}", False),
            ("int main(app::first);", "int main() {}", False),
        )
        for declaration, definition, accepted in cases:
            with self.subTest(declaration=declaration, definition=definition):
                header = self.directory / "entry.hpp"
                header.write_text(textwrap.dedent(prefix) + declaration)
                pch = self.directory / "entry.pch"
                source = self.directory / "entry.cpp"
                source.write_text(definition)
                executable = self.directory / "entry"
                command = [self.compiler, "--driver-mode=g++", "-std=c++26",
                           "-fthe-main-event"]
                result = subprocess.run(
                    [*command, "-x", "c++-header", str(header), "-o", str(pch)],
                    text=True, capture_output=True,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                result = subprocess.run(
                    [*command, "-include-pch", str(pch), str(source),
                     "-o", str(executable)], text=True, capture_output=True,
                )
                if accepted:
                    self.assertEqual(result.returncode, 0, result.stderr)
                    result = subprocess.run([str(executable), "alpha"])
                    self.assertEqual(result.returncode, 2)
                else:
                    self.assertNotEqual(result.returncode, 0, result.stderr)
                    self.assertIn("conflicting types for 'main'", result.stderr)
                    self.assertNotIn("PLEASE submit a bug report", result.stderr)


if __name__ == "__main__":
    options = argparse.ArgumentParser(description=__doc__)
    options.add_argument("--clang", required=True, type=Path)
    arguments, remaining = options.parse_known_args()
    MainEventTests.compiler = str(arguments.clang.resolve())
    unittest.main(argv=[__file__, *remaining])
