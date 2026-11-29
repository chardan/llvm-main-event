The main() Event experiment
==========================

This branch implements experimental C++ forms behind ``-fthe-main-event``:

* ``int main(T args)`` generates a local declaration equivalent to
  ``T args(argv, argv + argc);`` at the start of the body.
  ``const T`` constructs a const local directly; ``T`` constructs a mutable
  local. Deleted copy/move constructors do not interfere with direct
  construction. An unnamed declaration still constructs an object that lives
  through the body, without introducing an ``args`` name.
* ``int main(object)`` generates ``object(argc, argv);`` when the object's
  type has a call operator or a conversion to a function pointer. Function
  pointers and function names also use invocation. The result is discarded.
* For other record types, ``int main(object)`` generates the equivalent of
  ``std::copy(argv, argv + argc, std::inserter(object, std::begin(object)));``.
  Arguments are inserted before the existing contents, preserving their order.
  Include ``<algorithm>`` and ``<iterator>`` to make these library operations
  available, just as when writing the expression by hand.
* A non-callable type with a ``before_begin`` member instead generates
  ``object.insert_after(object.before_begin(), argv, argv + argc);``.
  This supports forward-style sequences without naming specific container
  types. The range insertion preserves argument order and existing contents.

Object names can be qualified, for example ``main(app::arguments)``,
``main(::app::arguments)``, or ``main(Application::arguments)`` for a static
member. Qualified type names, such as ``main(app::Arguments args)``, retain
construction behavior. Objects must be declared before ``main``.
The object form accepts a name, rather than arbitrary expressions such as
``main(begin(args))``. Qualified names keep their ordinary meaning; they do not
introduce an unqualified alias into the body.

Invocation is selected from the object's type, without checking whether the
particular call will succeed first. Deleted or private call operators, failing
constraints, and wrong argument lists get normal C++ diagnostics; they do not
silently switch to insertion.

The generated expressions undergo ordinary C++ semantic analysis. There is no
table of supported containers or parsing libraries. The range includes the
program name. Construction creates a local object without an intervening copy
or move. A function-try-block covers the generated construction, invocation,
or insertion. The local is outside the scope of function-try-block handlers;
its lifetime and destruction follow the ordinary body-local rules. Existing
objects retain their ordinary initialization and storage duration; the
selected operation acts on their state.
The deferred local's name is also outside the scope of the function header,
including ``noexcept`` and trailing return types; ordinary outer-scope names
remain available there.

Invocation has exactly the meaning of ``object(argc, argv);`` as the first
body statement. Its return value is discarded, with ordinary ``[[nodiscard]]``
diagnostics. No return value is converted into an exit status. Libraries can
use exceptions, stored failure state, or callbacks to choose their own error
policy. The hidden native inputs do not introduce visible ``argc`` or ``argv``
names or shadow existing declarations.

Source declarations are checked before ABI lowering. Distinct argument types,
distinct named entities, and mixtures of native and deferred forms conflict.
Type aliases, renamed declarations, and the usual top-level parameter
cv-qualification differences are accepted. The definition's declared type
controls the local's constness. Internal AST metadata preserves these checks
across precompiled headers.

The entry point emitted for either form has the usual ``int(int, char **)``
ABI. Existing main signatures and the implicit return of zero are retained.
The feature applies to hosted C++ compilation. ``main`` remains a non-template
function: neither explicit nor abbreviated function templates are enabled.
There is no element adaptation for ``span<string_view>``; a view of the native
pointer sequence can use ``span<char* const>``.

This LLVM/Clang checkout does not implement C++26 contracts. Consequently,
``pre``, ``post``, and ``contract_assert`` from the paper cannot yet be compiled
or tested here. The implementation keeps the startup operation inside the body
and gives the declared object body-local scope, as required by the paper; it
adds no contract timing or lifetime extensions. Additional startup arguments
in the paper's possible-extensions discussion are not implemented or required.

Build and try it
---------------

From the llvm-project directory, check for any other active compiler/build
before starting. Keep one build active and limit it to eight jobs::

  nice -n 10 ninja -C build-main -j8 clang FileCheck not count llvm-config
  build-main/bin/clang++ -std=c++26 -fthe-main-event \
    clang/examples/MainEvent/construct.cpp -o build-main/main-event-construct
  build-main/main-event-construct alpha "beta gamma"

Compile ``invoke.cpp`` or ``insert-existing.cpp`` in the same way to try the
existing-object forms. The insertion example uses a qualified object name.
Its output uses ``std::ranges::distance``, so it also works with unsized ranges.
``insert.cpp`` is the user's scratch example and may intentionally contain an
unnamed declaration whose body still tries to use ``args``. Such a body
correctly fails lookup; the integration checks use ``insert-existing.cpp``.

Run the integration checks after the compiler build finishes::

  python3 clang/examples/MainEvent/check.py --clang build-main/bin/clang -v

The integration checks compile and run programs sequentially, covering argument
contents, constrained constructors, deleted copies, callable objects, lambdas,
qualified names, insertion order, destruction, function-try-blocks, precompiled
headers, source declaration compatibility, callbacks, unnamed object lifetime,
constness, discarded results, and ordinary diagnostics.

Run the frontend and IR regression checks with LLVM's test runner::

  python3 build-main/bin/llvm-lit -j8 -v \
    clang/test/SemaCXX/main-event-construct.cpp \
    clang/test/SemaCXX/main-event-invoke.cpp \
    clang/test/SemaCXX/main-event-errors.cpp \
    clang/test/SemaCXX/main-event-qualified.cpp \
    clang/test/SemaCXX/main-event-redeclarations.cpp \
    clang/test/SemaCXX/main-event-semantics.cpp \
    clang/test/CodeGenCXX/main-event.cpp \
    clang/test/CodeGenCXX/main-event-insert.cpp \
    clang/test/CodeGenCXX/main-event-insert-after.cpp

For source-generating properties and checks extracted directly from the paper,
see `VERIFYING.rst <VERIFYING.rst>`_. ``verify.py`` can check both patched
compilers sequentially, comparing each generated form with handwritten C++.

Where to experiment
-------------------

``clang/lib/Sema/SemaDecl.cpp`` contains the entry-signature lowering and
``Sema::BuildMainEventStartup``, which builds the generated declaration or call.
Change the arguments there to experiment with other expansions.
``clang/include/clang/Basic/Attr.td`` defines the internal ``MainEvent`` AST
attribute that records the original entry form for declaration checks and PCH.

``clang/lib/Parse/ParseDecl.cpp`` recognizes ``main(object)`` and keeps the
resolved expression on the function declarator. ``ParseStmt.cpp`` requests the
startup statement when entering the body, giving the generated local the
ordinary body scope, including inside a function-try-block.

Rebuild with the same bounded Ninja command after changing compiler sources.
