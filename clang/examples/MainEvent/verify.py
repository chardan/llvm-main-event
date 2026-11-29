#!/usr/bin/env python3
"""Check paper listings and generated main bindings against handwritten C++."""

import argparse
from collections import Counter
from dataclasses import asdict, dataclass, field, replace
import hashlib
import itertools
import json
import os
from pathlib import Path
import random
import re
import resource
import signal
import subprocess
import sys
import time


@dataclass
class Case:
    name: str
    source: str
    reference: str | None
    accepted: bool = True
    arguments: list[str] = field(default_factory=list)
    contracts: bool = False
    flags: list[str] = field(default_factory=list)
    expected_stdout: str = ""
    spec: dict | None = None
    origin: str = "generated"


@dataclass
class Compiler:
    name: str
    executable: Path
    feature: str
    flags: list[str] = field(default_factory=list)
    contracts: bool = False


def cpp(value):
    return json.dumps(value, ensure_ascii=False)


def native_checks(arguments):
    checks = [f'demand(n == {len(arguments) + 1});', 'demand(v[n] == nullptr);',
              'demand(__builtin_strcmp(v[0], "main-event-test") == 0);']
    checks += [f'demand(__builtin_strcmp(v[{i}], {cpp(a)}) == 0);'
               for i, a in enumerate(arguments, 1)]
    return "\n".join(checks)


def support(arguments, final_phase, contracts=False):
    return f"""
int phase = 0, operation = 0, pre_checks = 0, post_checks = 0;
void demand(bool value) {{ if (!value) __builtin_abort(); }}
void check_native(int n, char** v) {{ {native_checks(arguments)} }}
bool before() {{ ++pre_checks; return phase == 0; }}
bool after() {{ ++post_checks; return phase == {final_phase}; }}
struct ExitCheck {{
    ~ExitCheck() {{
        demand(phase == {final_phase});
        {'demand(pre_checks > 0 && post_checks > 0);' if contracts else ''}
    }}
}} exit_check;
"""


def entry_pair(prefix, header, statement, body, *, handlers="", contracts=False,
               forward="", reference_forward=""):
    contract = " pre(before()) post(after())" if contracts else ""
    protected = " try" if handlers else ""
    source = f"{prefix}\n{forward}\nint main({header}){contract}{protected} {{\n{body}\n}}{handlers}\n"
    reference = (f"{prefix}\n{reference_forward}\n"
                 f"int main(int argc, char** argv){contract}{protected} {{\n"
                 f"{statement}\n{body}\n}}{handlers}\n")
    return source, reference


def construct_case(spec):
    kind = spec["kind"]
    arguments = spec["arguments"]
    cv = spec.get("cv", "")
    named = spec.get("named", True)
    contracts = spec.get("contracts", False)
    throwing = spec.get("throw", "none")
    accepted = kind not in ("deleted", "private", "wrong", "constrained-bad")
    final = 4 if throwing != "none" else 3
    prefix = support(arguments, final, contracts)
    if kind == "initializer-list":
        prefix = '#include <initializer_list>\n' + prefix
    initialization = "check_native(int(e - b), b); demand(phase == 0); phase = 1;"
    if throwing == "constructor":
        initialization += "phase = 4; throw 17;"
    ctor = f"explicit Arguments(char** b, char** e) {{ {initialization} }}"
    if kind.startswith("constrained"):
        condition = "__is_same(I, char**)" if kind == "constrained" else "!__is_same(I, char**)"
        ctor = f"template<class I> requires ({condition}) Arguments(I b, I e) {{ {initialization} }}"
    elif kind == "template":
        ctor = f"template<class I> Arguments(I b, I e) {{ {initialization} }}"
    elif kind == "deleted":
        ctor = "Arguments(char**, char**) = delete;"
    elif kind == "private":
        ctor = f"private: {ctor} public:"
    elif kind == "wrong":
        ctor = "Arguments(int) {}"
    elif kind == "initializer-list":
        ctor += " Arguments(std::initializer_list<char**>) { __builtin_abort(); }"
    destructor = "demand(phase == 2); phase = 3;"
    if throwing == "destructor":
        destructor = "demand(phase == 2); phase = 4; throw 17;"
    definition = f"""
struct Arguments {{
    int marker = 0;
    {ctor}
    Arguments(const Arguments&) = delete;
    Arguments(Arguments&&) = delete;
    ~Arguments() noexcept(false) {{ {destructor} }}
}};
"""
    if kind == "inherited":
        definition = definition.replace("Arguments", "Base")
        definition += "struct Arguments : Base { using Base::Base; };\n"
    prefix += f"namespace app {{ {definition} using Alias = Arguments; using ConstAlias = const Arguments; using VolatileAlias = volatile Arguments; }}\n"
    qualification = spec.get("qualification", "app::Arguments")
    type_name = f"{cv} {qualification}".strip()
    variable = spec.get("name_in_body", "args") if named else ""
    body = "demand(phase == 1);"
    if named:
        body += f"static_assert(__is_same(decltype({variable}), {type_name}));"
        if "const" not in cv and "volatile" not in cv and "ConstAlias" not in qualification and "VolatileAlias" not in qualification:
            body += f"{variable}.marker = 23; demand({variable}.marker == 23);"
    body += "phase = 2; return 0;"
    handlers = " catch (int value) { demand(value == 17 && phase == 4); return 0; }" if throwing != "none" else ""
    forward_contracts = " pre(before()) post(after())" if contracts and not spec.get("add_contracts") else ""
    forward = f"int main(const app::Alias){forward_contracts};" if spec.get("redeclare") else ""
    reference_forward = f"int main(int, char**){forward_contracts};" if spec.get("redeclare") else ""
    accepted &= not (contracts and spec.get("redeclare") and spec.get("add_contracts"))
    local_name = variable or "unnamed_argument_object"
    pair = entry_pair(prefix, f"{type_name} {variable}".strip(),
                      f"{type_name} {local_name}(argv, argv + argc);", body,
                      handlers=handlers, contracts=contracts, forward=forward,
                      reference_forward=reference_forward)
    return Case(spec["name"], *pair, accepted, arguments, contracts, spec=spec)


def call_case(spec):
    kind = spec["kind"]
    const = spec.get("const", False)
    result = spec.get("result", "void")
    arguments = spec["arguments"]
    contracts = spec.get("contracts", False)
    prefix = support(arguments, 3, contracts)
    prefix += "struct Result { ~Result() { demand(phase == 1); phase = 2; } };\n"
    return_type = {"void": "void", "integer": "int", "object": "Result"}[result]
    returned = {"void": "", "integer": "return 41;", "object": "return {};"}[result]
    action = f"check_native(n, v); demand(phase == 0); operation = 1; phase = 1; {returned}"
    prefix += f"{return_type} target(int n, char** v) {{ {action} }}\n"
    fallback = "int before_begin() const { return -1; } void insert_after(int p, char** b, char** e) const { demand(p == -1); check_native(int(e-b), b); operation = 2; phase = 1; }"
    method = f"{return_type} operator()(int n, char** v) {{ {action} }}"
    accepted = not const
    fallback_selected = kind == "explicit-conversion"
    if kind == "const":
        method = f"{return_type} operator()(int n, char** v) const {{ {action} }}"
        accepted = True
    elif kind == "lvalue":
        method = f"{return_type} operator()(int n, char** v) & {{ {action} }}"
    elif kind == "rvalue":
        method = f"{return_type} operator()(int n, char** v) && {{ {action} }}"
        accepted = False
    elif kind == "deleted":
        method = f"{return_type} operator()(int, char**) = delete;"
        accepted = False
    elif kind == "private":
        method = f"private: {method} public:"
        accepted = False
    elif kind == "wrong":
        method = "void operator()(char**, char**) {}"
        accepted = False
    elif kind == "overloaded":
        method += " void operator()(char**, char**) = delete;"
    elif kind.startswith("constrained"):
        condition = "__is_same(V, char**)" if kind == "constrained" else "!__is_same(V, char**)"
        method = f"template<class V> requires ({condition}) {return_type} operator()(int n, V v) const {{ {action} }}"
        accepted = kind == "constrained"
    elif kind in ("conversion", "explicit-conversion", "conversion-private", "conversion-deleted"):
        method = f"using Callback = {return_type} (*)(int, char**); {'explicit' if fallback_selected else ''} operator Callback() const {{ return target; }}"
        accepted = True
        if kind == "conversion-private":
            method = "private: " + method + " public:"
            accepted = False
        elif kind == "conversion-deleted":
            method = f"using Callback = {return_type} (*)(int, char**); operator Callback() const = delete;"
            accepted = False
    elif kind == "conversion-reference":
        method = f"using Function = {return_type}(int, char**); operator Function&() const {{ return target; }}"
        accepted = True
    prefix += "namespace app {\n"
    if kind in ("function", "pointer", "reference"):
        declaration = {"function": "using ::target;", "pointer": f"auto {'const ' if const else ''}parser = &target;",
                       "reference": "auto& parser = target;"}[kind]
        entity = "target" if kind == "function" else "parser"
        prefix += declaration
        accepted = True
    elif kind in ("lambda", "mutable-lambda", "captured-mutable-lambda", "generic-lambda"):
        signature = "int n, auto v" if kind == "generic-lambda" else "int n, char** v"
        mutable = "mutable" if "mutable-lambda" in kind else ""
        capture = "configuration = 7" if kind == "captured-mutable-lambda" else ""
        capture_check = "demand(configuration == 7);" if capture else ""
        prefix += f"{'const ' if const else ''}auto parser = [{capture}]({signature}) {mutable} -> {return_type} {{ {capture_check} {action} }};"
        entity = "parser"
        # Captureless mutable lambdas can call through their const conversion
        # to a function pointer, even when operator() itself is non-const.
        accepted = not (const and kind == "captured-mutable-lambda")
    else:
        if kind == "inherited":
            prefix += f"struct Base {{ {method} }}; struct Parser : Base {{ {fallback} }};"
        else:
            prefix += f"struct Parser {{ {fallback} {method} }};"
        prefix += f"{'const ' if const else ''}Parser parser;"
        entity = "parser"
    prefix += "}\nnamespace alias = app;\n"
    qualification = spec.get("qualification", "app")
    name = f"{qualification}::{entity}"
    statement = (f"{name}.insert_after({name}.before_begin(), argv, argv + argc);" if fallback_selected
                 else f"{name}(argc, argv);")
    after_call = 2 if result == "object" and not fallback_selected else 1
    body = f"demand(phase == {after_call} && operation == {2 if fallback_selected else 1}); phase = 3; return 0;"
    pair = entry_pair(prefix, name, statement, body, contracts=contracts)
    return Case(spec["name"], *pair, accepted, arguments, contracts, spec=spec)


def after_case(spec):
    kind = spec["kind"]
    const = spec.get("const", False)
    arguments = spec["arguments"]
    contracts = spec.get("contracts", False)
    throwing = spec.get("throw", False)
    final = 4 if throwing else 3
    prefix = support(arguments, final, contracts)
    qualifier = "const" if kind == "const" else ""
    before = f"int before_begin() {qualifier} {{ return -7; }}"
    insertion = f"void insert_after(int p, char** b, char** e) {qualifier} {{ demand(p == -7); check_native(int(e-b), b); demand(phase == 0); phase = 1; {'phase = 4; throw 17;' if throwing else ''} }}"
    accepted = not const or kind == "const"
    if kind == "private-before":
        before = "private: " + before + " public:"
        accepted = False
    elif kind == "data-before":
        before = "int before_begin = -7;"
        accepted = False
    elif kind == "deleted-insert":
        insertion = "void insert_after(int, char**, char**) = delete;"
        accepted = False
    elif kind == "wrong-insert":
        insertion = "void insert_after(int, int, int) {}"
        accepted = False
    prefix += "namespace app {\n"
    if kind == "inherited":
        prefix += f"struct Base {{ {before} {insertion} }}; struct Sink : Base {{}};"
    else:
        prefix += f"struct Sink {{ {before} {insertion} }};"
    prefix += f"{'const ' if const else ''}Sink sink;\n}}\nnamespace alias = app;\n"
    name = spec.get("qualification", "app") + "::sink"
    body = "demand(phase == 1); phase = 3; return 0;"
    handlers = " catch (int value) { demand(value == 17 && phase == 4); return 0; }" if throwing else ""
    pair = entry_pair(prefix, name, f"{name}.insert_after({name}.before_begin(), argv, argv + argc);",
                      body, handlers=handlers, contracts=contracts)
    return Case(spec["name"], *pair, accepted, arguments, contracts, spec=spec)


def sequence_case(spec):
    container = spec["container"]
    element = spec.get("element", "string")
    const = spec.get("const", False)
    existing = spec.get("existing", False)
    arguments = spec["arguments"]
    prefix = ("#include <algorithm>\n#include <iterator>\n#include <ranges>\n"
              "#include <string>\n#include <string_view>\n" + f"#include <{container}>\n")
    type_name = f"std::{container}<std::{element}>"
    if spec.get("allocator"):
        prefix += """
#include <memory>
int allocations = 0;
void demand(bool value) { if (!value) __builtin_abort(); }
struct AllocationCheck { ~AllocationCheck() { demand(allocations == 0); } } allocation_check;
template<class T> struct TaggedAllocator {
    using value_type = T;
    int identity = 7;
    TaggedAllocator() = default;
    explicit TaggedAllocator(int identity) : identity(identity) {}
    template<class U> TaggedAllocator(const TaggedAllocator<U>& other) : identity(other.identity) {}
    T* allocate(std::size_t count) { ++allocations; return std::allocator<T>{}.allocate(count); }
    void deallocate(T* p, std::size_t count) { --allocations; std::allocator<T>{}.deallocate(p, count); }
    template<class U> bool operator==(const TaggedAllocator<U>& other) const { return identity == other.identity; }
};
"""
        type_name = f"std::{container}<std::{element}, TaggedAllocator<std::{element}>>"
    if container == "span":
        type_name = "std::span<char* const>" if element == "pointer" else "std::span<std::string_view>"
    qualified_type = ("const " if const else "") + type_name
    expected = ["main-event-test", *arguments] + (["existing tail"] if existing else [])
    if existing:
        initializer = f'{{"existing tail"}}, TaggedAllocator<std::{element}>(37)' if spec.get("allocator") else '"existing tail"'
        prefix += f"{qualified_type} args{{{initializer}}};\n"
        header = "args"
        if container == "forward_list":
            statement = "args.insert_after(args.before_begin(), argv, argv + argc);"
        else:
            statement = "std::copy(argv, argv + argc, std::inserter(args, std::begin(args)));"
    else:
        header = qualified_type + " args"
        statement = qualified_type + " args(argv, argv + argc);"
    body = f"""
const char* expected[] = {{{', '.join(cpp(a) for a in expected)}}};
const auto view = [](const auto& value) {{ return std::string_view(value); }};
if (!std::ranges::equal(args, expected, {{}}, view, view)) __builtin_abort();
"""
    if spec.get("allocator"):
        body += f"demand(args.get_allocator().identity == {37 if existing else 7}); demand(allocations > 0);"
    pair = entry_pair(prefix, header, statement, body)
    accepted = not (existing and const) and not (container == "span" and element != "pointer")
    return Case(spec["name"], *pair, accepted, arguments, spec=spec)


def inserter_case(spec):
    kind = spec["kind"]
    const = spec.get("const", False)
    arguments = spec["arguments"]
    prefix = """
#include <algorithm>
#include <iterator>
#include <ranges>
#include <string_view>
#include <vector>
int insertions = 0;
struct Storage {
    using value_type = std::string_view;
    using iterator = std::vector<value_type>::iterator;
    std::vector<value_type> values{"existing tail"};
    int configuration = 37;
    auto begin() { return values.begin(); }
    auto begin() const { return values.begin(); }
    auto insert(iterator position, value_type value) {
        ++insertions;
        return values.insert(position, value);
    }
};
"""
    before = {
        "plain": "", "inherited": "",
        "private-before": "private: int before_begin() { return -1; } public:",
        "data-before": "int before_begin = -1;",
        "deleted-after": "int before_begin() { return -1; } void insert_after(int, char**, char**) = delete;",
        "wrong-after": "int before_begin() { return -1; } void insert_after(int) {}",
    }[kind]
    sink = "using Sink = Storage;" if kind == "plain" else f"struct Sink : Storage {{ {before} }};"
    prefix += f"{sink}\n{'const ' if const else ''}Sink args;\n"
    forward = kind not in ("plain", "inherited")
    statement = ("args.insert_after(args.before_begin(), argv, argv + argc);" if forward else
                 "std::copy(argv, argv + argc, std::inserter(args, std::begin(args)));")
    expected = ["main-event-test", *arguments, "existing tail"]
    body = f"""
const std::string_view expected[] = {{{', '.join(cpp(a) for a in expected)}}};
if (args.configuration != 37 || insertions != {len(arguments) + 1} ||
    !std::ranges::equal(args.values, expected)) __builtin_abort();
"""
    pair = entry_pair(prefix, "args", statement, body)
    return Case(spec["name"], *pair, not forward and not const, arguments, spec=spec)


RENDERERS = {"construct": construct_case, "call": call_case,
             "after": after_case, "sequence": sequence_case, "inserter": inserter_case}


def render(spec):
    return RENDERERS[spec["family"]](spec)


def generated_cases(seed, count):
    rng = random.Random(seed)
    specs = []
    def add(family, **settings):
        settings.update(family=family, name=f"{family}-{len(specs):04d}")
        settings.setdefault("arguments", ["alpha", "beta gamma"])
        specs.append(settings)

    for kind, cv, named in itertools.product(
            ("direct", "template", "constrained", "constrained-bad", "inherited",
             "initializer-list", "private", "deleted", "wrong"), ("", "const"), (False, True)):
        add("construct", kind=kind, cv=cv, named=named,
            qualification=rng.choice(("app::Arguments", "::app::Alias")),
            redeclare=rng.choice((False, True)))
    for cv, throwing, named in itertools.product(("", "const", "volatile", "const volatile"),
                                                ("constructor", "destructor"), (False, True)):
        add("construct", kind="direct", cv=cv, named=named, throw=throwing)
    for qualification, named in itertools.product(("app::ConstAlias", "app::VolatileAlias"), (False, True)):
        add("construct", kind="direct", qualification=qualification, named=named, redeclare=True)
    for kind, const in itertools.product(
            ("direct", "const", "lvalue", "rvalue", "deleted", "private", "wrong",
             "constrained", "constrained-bad", "inherited", "conversion", "explicit-conversion",
             "function", "pointer", "reference", "lambda", "mutable-lambda", "generic-lambda",
             "captured-mutable-lambda", "overloaded", "conversion-reference",
             "conversion-private", "conversion-deleted"),
            (False, True)):
        add("call", kind=kind, const=const, result=rng.choice(("void", "integer", "object")),
            qualification=rng.choice(("app", "::app", "alias")))
    for kind, const in itertools.product(("direct", "const", "inherited", "private-before",
                                        "data-before", "deleted-insert", "wrong-insert"), (False, True)):
        add("after", kind=kind, const=const, throw=rng.choice((False, True)))
    for container, element, const, existing in itertools.product(
            ("vector", "list", "deque", "forward_list"), ("string", "string_view"),
            (False, True), (False, True)):
        add("sequence", container=container, element=element, const=const, existing=existing)
    for element, const in itertools.product(("pointer", "string_view"), (False, True)):
        add("sequence", container="span", element=element, const=const)
    for container, existing in itertools.product(("vector", "list", "deque", "forward_list"), (False, True)):
        add("sequence", container=container, element="string", existing=existing, allocator=True)
    for kind, const in itertools.product(("plain", "inherited", "private-before", "data-before",
                                        "deleted-after", "wrong-after"), (False, True)):
        add("inserter", kind=kind, const=const)
    for family, kind in (("construct", "direct"), ("construct", "inherited"),
                         ("call", "const"), ("call", "conversion"), ("after", "const")):
        for const in (False, True):
            add(family, kind=kind, const=const, cv="const" if const else "", contracts=True)
    add("construct", kind="direct", named=False, contracts=True, redeclare=True)
    add("construct", kind="direct", named=True, contracts=True, redeclare=True, add_contracts=True)
    mandatory = len(specs)
    alphabet = ["", "-", "--help", "alpha", "two words", "a\tb", "line\nbreak",
                'quote"slash\\', "café", "λ", "日本語", "x" * 257]
    for i in range(count):
        family = rng.choice(tuple(RENDERERS))
        # Mutate an actual type/interface configuration as well as its runtime arguments.
        template = rng.choice([s for s in specs[:mandatory] if s["family"] == family])
        spec = dict(template)
        spec.update(name=f"random-{i:04d}-{family}",
                    arguments=[rng.choice(alphabet) for _ in range(rng.randrange(0, 9))])
        if family == "construct":
            spec.update(cv=rng.choice(("", "const", "volatile", "const volatile")),
                        named=rng.choice((False, True)), name_in_body=rng.choice(("args", "turkey")),
                        qualification=rng.choice(("app::Arguments", "::app::Alias", "app::ConstAlias", "app::VolatileAlias")),
                        redeclare=rng.choice((False, True)))
        elif family in ("call", "after"):
            spec.update(const=rng.choice((False, True)), qualification=rng.choice(("app", "::app", "alias")))
        specs.append(spec)
    return [render(s) for s in specs]


PARSER_FIXTURE = """
struct parse_error {};
struct argument_parser {
    bool ready = false;
    argument_parser() = default;
    argument_parser(char** first, char** last) : ready(last >= first) {}
    void operator()(int n, char** v) { ready = n >= 0 && v[n] == nullptr; }
    bool valid() const { return ready; }
    bool failed() const { return !ready; }
};
template<class T> void run(const T& args) { if (!args.valid()) __builtin_abort(); }
template<class T> void report(const T&) {}
"""


def paper_cases(path, manifest):
    text = path.read_text()
    blocks = list(re.finditer(r"\\begin\{codeblock\}\n(.*?)\\end\{codeblock\}", text, re.S))
    entries = json.loads(manifest.read_text())
    if len(blocks) != len(entries):
        raise ValueError("Paper listing count changed: review/update paper-examples.json")
    cases, omissions = [], []
    for index, (block, entry) in enumerate(zip(blocks, entries), 1):
        snippet = block.group(1)
        digest = hashlib.sha256(snippet.encode()).hexdigest()
        if digest != entry["sha256"]:
            raise ValueError(f"Paper listing {index} changed: review its fixture and expected outcome; new SHA256 {digest}")
        location = f"{path}:{text.count(chr(10), 0, block.start()) + 1}"
        if entry.get("schematic"):
            omissions.append({"name": entry["name"], "reason": entry["schematic"], "location": location})
            continue
        variants = snippet.split("// An alternative definition using the new form:\n")
        for variant, fragment in enumerate(variants):
            fixture = entry.get("fixture", "")
            prefix = ""
            if fixture == "parser":
                prefix = PARSER_FIXTURE
            elif fixture == "list":
                prefix = "#include <list>\n#include <string>\n"
            elif fixture == "vector":
                prefix = "#include <vector>\n#include <string>\n"
            elif fixture == "forward-list":
                prefix = "#include <forward_list>\n#include <string>\n"
            elif fixture == "T":
                prefix = "#include <vector>\n#include <string>\nusing T = std::vector<std::string>;\n"
            elif fixture == "allocator":
                prefix = "#include <memory>\n#include <vector>\n#include <string>\nusing StrT = std::string; using AllocT = std::allocator<StrT>;\n"
            elif fixture == "span":
                prefix = "#include <span>\n"
            elif fixture == "conflict":
                prefix = "struct A { A(char**, char**) {} }; struct B { B(char**, char**) {} };\n"
            elif fixture == "callback":
                prefix = PARSER_FIXTURE + "struct error_t {}; struct magic_args : argument_parser { template<class F> explicit magic_args(F) {} };\n"
            wrapper = entry.get("wrapper")
            if wrapper == "call":
                prefix += "argument_parser args;\n"
            elif wrapper in ("copy", "after"):
                container = "list" if wrapper == "copy" else "forward_list"
                prefix = ("#include <algorithm>\n#include <iterator>\n#include <string>\n"
                          f"#include <{container}>\nstd::{container}<std::string> args;\n")
            if wrapper:
                fragment = "int main(int argc, char** argv) {\n" + fragment + "\n}\n"
            name = f"paper-{index:02d}-{entry['name']}" + (f"-{variant}" if len(variants) > 1 else "")
            cases.append(Case(name, prefix + fragment, None, entry.get("accepted", True),
                              ["alpha", "beta gamma"], entry.get("contracts", False),
                              expected_stdout=entry.get("stdout", ""), origin=location))
    return cases, omissions


CRASH_TEXT = ("internal compiler error", "PLEASE submit a bug report", "LLVM ERROR:", "Assertion `")


def execute(command, timeout, **kwargs):
    start = time.monotonic()
    process = subprocess.Popen(command, text=True, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, start_new_session=True, **kwargs)
    try:
        stdout, stderr = process.communicate(timeout=timeout)
        return {"command": command, "status": process.returncode,
                "stdout": stdout, "stderr": stderr,
                "seconds": round(time.monotonic() - start, 3)}
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        stdout, stderr = process.communicate()
        return {"command": command, "status": None, "stdout": stdout,
                "stderr": f"timeout after {timeout}s\n" + stderr,
                "seconds": round(time.monotonic() - start, 3)}
    except BaseException:
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
        process.communicate()
        raise


def check_case(compiler, case, directory):
    directory.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, LC_ALL="C.UTF-8")
    results = {}
    for variant, source in (("handwritten", case.reference), ("prototype", case.source)):
        if source is None:
            continue
        path = directory / (variant + ".cpp")
        path.write_text(source)
        binary = directory / "program"
        command = ["nice", "-n", "10", str(compiler.executable), "-std=c++26", *compiler.flags, *case.flags]
        if variant == "prototype":
            command.append(compiler.feature)
        if case.contracts:
            command += ["-fcontracts", "-fcontract-evaluation-semantic=enforce"]
        command += [str(path), "-o", str(binary)]
        result = execute(command, 60, env=env)
        results[variant] = result
        if result["status"] is None or result["status"] < 0 or any(t.lower() in result["stderr"].lower() for t in CRASH_TEXT):
            return "compiler crash or timeout", results
        if (result["status"] == 0) != case.accepted:
            return f"{variant} unexpectedly {'accepted' if result['status'] == 0 else 'rejected'}", results
        if case.accepted:
            run = execute(["main-event-test", *case.arguments], 5, env=env, executable=str(binary))
            result["run"] = run
            if run["status"] != 0:
                return f"{variant} runtime status {run['status']}", results
            if run["stdout"] != case.expected_stdout:
                return f"{variant} unexpected output", results
    if case.accepted and case.reference:
        left, right = (results[k]["run"] for k in ("handwritten", "prototype"))
        if (left["status"], left["stdout"], left["stderr"]) != (right["status"], right["stdout"], right["stderr"]):
            return "runtime behavior differs from handwritten expansion", results
    return None, results


def shrink(compiler, case, directory, original_issue):
    if not case.spec:
        return None
    best = dict(case.spec)
    attempts = 0
    directory.mkdir(parents=True, exist_ok=True)
    transformations = [lambda s: dict(s, arguments=[]),
                       lambda s: dict(s, arguments=[""]) if s["arguments"] else s,
                       lambda s: dict(s, qualification="app::Arguments" if s["family"] == "construct" else "app") if "qualification" in s else s,
                       lambda s: dict(s, redeclare=False) if s.get("redeclare") else s]
    for transform in transformations:
        candidate = transform(best)
        if candidate == best:
            continue
        test = render(candidate)
        if test.accepted != case.accepted or test.contracts != case.contracts:
            continue
        attempts += 1
        issue, results = check_case(compiler, test, directory / f"attempt-{attempts}")
        if issue == original_issue:
            best = candidate
            (directory / "replay.json").write_text(json.dumps(best, indent=2, ensure_ascii=False) + "\n")
            (directory / "prototype.cpp").write_text(test.source)
            (directory / "handwritten.cpp").write_text(test.reference or "")
            (directory / "result.json").write_text(json.dumps({"issue": issue, "results": results}, indent=2) + "\n")
    return {"attempts": attempts, "spec": best}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clang", type=Path)
    parser.add_argument("--gxx", type=Path)
    parser.add_argument("--feature-flag", default="-fthe-main-event")
    parser.add_argument("--proposal", type=Path)
    parser.add_argument("--seed", type=lambda s: int(s, 0), default=0x4D41494E)
    parser.add_argument("--random-cases", type=int, default=64)
    parser.add_argument("--random-only", action="store_true", help="Omit the fixed matrix when exploring another seed")
    parser.add_argument("--cxxflag", action="append", default=[], help="Extra flag for both compilers; for example --cxxflag=-O2")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--case", help="Only run cases whose name contains this text")
    parser.add_argument("--replay", type=Path, help="Replay a saved generated specification")
    parser.add_argument("--no-shrink", action="store_true")
    parser.add_argument("--max-failures", type=int, default=3)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if not args.clang and not args.gxx:
        parser.error("Specify --clang and/or --gxx")
    if args.random_cases < 0 or args.max_failures < 1:
        parser.error("Counts must be nonnegative; max failures must be positive")
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=True)
    compilers = []
    if args.clang:
        compilers.append(Compiler("clang", args.clang.absolute(), args.feature_flag,
                                  ["--driver-mode=g++"]))
    if args.gxx:
        compiler = args.gxx.absolute()
        library = compiler.parent.parent / "lib64"
        compilers.append(Compiler("gcc", compiler, args.feature_flag,
                                  ["-fdiagnostics-plain-output", "-Wl,-rpath," + str(library)], True))
    cases = [render(json.loads(args.replay.read_text()))] if args.replay else generated_cases(args.seed, args.random_cases)
    if args.random_only and not args.replay:
        cases = [case for case in cases if case.name.startswith("random-")]
    for compiler in compilers:
        compiler.flags += args.cxxflag
    omissions = []
    if args.proposal:
        paper, omissions = paper_cases(args.proposal, Path(__file__).with_name("paper-examples.json"))
        cases = paper + cases
    if args.case:
        cases = [c for c in cases if args.case in c.name]
    if not cases:
        parser.error("No cases selected")
    report = {"seed": args.seed, "random_cases": args.random_cases,
              "schematic_examples": omissions, "compilers": {}, "results": []}
    print(f"Seed {args.seed:#x}; {len(cases)} cases; compiler runs are sequential", flush=True)
    total_failures = 0
    for compiler in compilers:
        version = execute([str(compiler.executable), "--version"], 10)
        report["compilers"][compiler.name] = version
        counts = Counter()
        for index, case in enumerate(cases, 1):
            if case.contracts and not compiler.contracts:
                counts["unsupported-contracts"] += 1
                report["results"].append({"compiler": compiler.name, "case": case.name,
                                          "status": "unsupported-contracts", "origin": case.origin})
                continue
            folder = args.output / compiler.name / case.name
            issue, results = check_case(compiler, case, folder)
            record = {"compiler": compiler.name, "case": case.name, "origin": case.origin,
                      "expected_acceptance": case.accepted, "status": "fail" if issue else "pass",
                      "issue": issue, "results": results}
            (folder / "case.json").write_text(json.dumps(asdict(case), indent=2, ensure_ascii=False) + "\n")
            (folder / "result.json").write_text(json.dumps(record, indent=2) + "\n")
            report["results"].append(record)
            if issue:
                total_failures += 1
                counts["fail"] += 1
                print(f"FAIL {compiler.name} {case.name}: {issue}; sources/logs in {folder}", flush=True)
                if case.spec:
                    (folder / "replay.json").write_text(json.dumps(case.spec, indent=2, ensure_ascii=False) + "\n")
                    if not args.no_shrink:
                        record["shrink"] = shrink(compiler, case, folder / "minimized", issue)
                if total_failures >= args.max_failures:
                    break
            else:
                counts["pass"] += 1
            if index % 10 == 0:
                print(f"{compiler.name}: {index}/{len(cases)}; {dict(counts)}", flush=True)
        print(f"{compiler.name}: {dict(counts)}", flush=True)
        if total_failures >= args.max_failures:
            break
    (args.output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"Report: {args.output / 'report.json'}", flush=True)
    return bool(total_failures)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        sys.exit(str(error))
