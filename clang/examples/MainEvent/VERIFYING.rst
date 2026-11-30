Checking the paper and generated programs
========================================

``verify.py`` is a source-generating property driver for Linux and Python 3.10
or newer. It uses the Python standard library and the supplied compilers.
The same driver and paper manifest are distributed with both prototypes.

From the shared workspace, check both compilers and the current proposal::

  python3 llvm-project/clang/examples/MainEvent/verify.py \
    --clang llvm-project/build-main/bin/clang++ \
    --gxx gcc-main-install/bin/g++ \
    --proposal /home/jfw/cpp/main-event/the-main-event.tex \
    --seed 0x4d41494e --random-cases 64 \
    --output main-event-validation/full

Either compiler option can be omitted. The GCC copy of the driver is
``gcc-main-event/contrib/main-event/verify.py`` and accepts the same options.
The driver currently defaults to ``-fthe-main-event``; ``--feature-flag=...``
selects another spelling when testing a renamed compiler option.

Run one driver at a time. It compiles and executes each case sequentially,
finishing one compiler before starting the next. Compiler processes use
``nice -n 10``. Compilations have a 60-second timeout and executions have a
5-second timeout. Timed-out process groups are stopped, and core dumps are
disabled in the driver and its children.

The paper listings
------------------

The driver extracts every ``codeblock`` from the actual LaTeX source.
``paper-examples.json`` records each listing's hash, any missing context,
and its expected outcome. Changing or reordering a listing stops the run
until its fixture and expected outcome have been reviewed. Prose-only edits
do not invalidate the manifest.

Complete programs compile and run directly. Fragments receive explicit
fixtures for the includes, library-specific declarations, or surrounding
function that the paper omits. The fixtures are in ``paper_cases`` and
``PARSER_FIXTURE``; they do not implement a production argument parser.
The two alternative definitions in the unnamed-parameter listing are tested
as separate translation units.

The invalid reference, invalid contract name, and conflicting-declaration
examples must be rejected. Rejection due to an internal compiler error or
timeout is always a failure. The ``OtherParamsToMain...`` listing is recorded
as non-proposed extension pseudocode, rather than counted as compilable C++.

This Clang checkout does not support contracts. Its two contract listings,
and generated contract cases, are explicitly reported as unsupported. GCC
checks them using ``-fcontracts -fcontract-evaluation-semantic=enforce``.
Unsupported checks are separate from passes. An invalid example does not
pass merely because its compiler cannot parse contracts.

Generated properties
--------------------

Each generated specification produces an extended-main translation unit and
a classical-main translation unit with the handwritten first statement.
The reference compilation does not enable the feature switch. Both must
match an independently specified acceptance/rejection expectation. Accepted
programs must satisfy their runtime assertions and have identical exit
status, output, and error output. Each process receives the same explicit
program name, ``main-event-test``, and exact argument bytes.

The fixed matrix covers:

* Direct, explicit, templated, constrained, inaccessible, deleted, inherited,
  and initializer-list-overloaded constructors; copy and move operations
  deleted; named and unnamed declarations; cv-qualification, including
  qualification hidden in aliases; compatible source redeclarations.
* Function names, pointers and references, ordinary/generic/captured lambdas,
  inherited and overloaded call operators, ref qualifiers, constraints,
  deleted/private operators, function-pointer/reference conversions, and
  explicit conversions that must leave insertion selected.
* Discarded integer and class results, including destruction of the class
  result before the body begins. Returning a parser result must not return
  that value from main.
* Custom forward-insertion objects, including const-qualified interfaces;
  generic custom insert-iterator containers; inaccessible/data members named
  before_begin and invalid insert_after operations. The generic containers
  have a working insert interface so that an improper fallback is detected.
* vector, list, deque, forward_list; string and string_view elements; pointer
  spans and invalid string_view spans; const existing objects; nonempty
  existing contents; custom stateful allocators with identity and allocation
  accounting.
* Argument order and bytes, the program-name entry, exclusion of the null
  sentinel, preservation of pre-existing contents and allocator state,
  construction/destruction timing, exception handlers, and contract order.

Seeded cases combine those type configurations with additional cv qualifiers,
names, aliases, namespace qualifications and redeclarations. Argument vectors
include no extra arguments, empty strings, option-like strings, spaces, tabs,
newlines, quotes, backslashes, Unicode, and long strings. They are passed
directly to the process, without shell interpolation. An empty vector means
no user arguments; it does not pretend to exercise a platform supplying argc=0.

For another seed and optimized code, without repeating the fixed matrix::

  python3 llvm-project/clang/examples/MainEvent/verify.py \
    --clang llvm-project/build-main/bin/clang++ \
    --gxx gcc-main-install/bin/g++ \
    --random-only --random-cases 64 --seed 0xc0ffee --cxxflag=-O2 \
    --output main-event-validation/optimized

Debugging failures
------------------

Every case retains its sources, commands, diagnostics and results under the
output directory. ``report.json`` records passes, failures, unsupported
contracts, the seed, compiler versions and schematic paper listings.

A failing generated case also retains ``replay.json``. Unless ``--no-shrink``
is used, the driver tries smaller argument vectors, simpler qualifications
and removal of a redeclaration. It preserves the expected outcome and the
kind of failure. A successful reduction is saved under ``minimized/``.
This is a bounded reduction of the generated specification, not a general
C++ source reducer.

Replay a saved specification with either compiler::

  python3 path/to/verify.py --gxx path/to/g++ \
    --replay path/to/failure/replay.json --output replay-results

Use ``--case TEXT`` to select case names containing TEXT. A replay or seed
should be used with the same generator revision; complete source and command
artifacts remain available if the generator subsequently changes.

The existing ``check.py`` and native frontend tests remain the targeted
regression suites for diagnostics, native signatures, scope, templates,
precompiled headers and other specific language rules. Generated differential
tests complement those tests. They are not an exhaustive proof of the design.
