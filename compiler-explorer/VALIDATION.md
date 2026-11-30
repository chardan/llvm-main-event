Both real CE container builder scripts completed successfully. Each archive
was relocated to a new prefix and checked in its CE Ubuntu image with matching
runtime libraries. Builds and test configurations ran sequentially; builds used
six jobs with a 32 GiB container memory cap and no container swap.

Package checks used CE's Ubuntu 22.04 Clang image, which supplies Python for the
test harness; the GCC builder image omits Python. The tested compilers and runtime
libraries came from their respective relocated archives.

| Package | Integration checks | Generated + example checks | Second seed at `-O2` |
|---|---:|---:|---:|
| clang | 51 passed | 255 passed; 18 contracts unsupported | 61 passed; 3 contracts unsupported |
| gcc | 58 passed | 273 passed | 64 passed |

All 16 local CE API checks passed, covering compiler registration, default
feature options, assembly generation, compile/link/execute for the construction,
callable and insertion demos, a noncopyable const custom type, a function-try-block,
classic main, and rejection of a reference parameter. The API server listened
only on loopback with one concurrent compilation. Browser assets were not tested.

The generated cases include expected rejections and comparisons against
handwritten expansions; compiler crashes and timeouts fail validation. The
Clang checkout does not implement C++26 contracts, so those cases are reported
as unsupported and excluded from pass counts. GCC tested them with -fcontracts.

Other completed checks: builder shell syntax and ShellCheck error checks;
selector/revision smoke checks; generated workflow checks; 43 infrastructure
configuration tests; CE TypeScript and lint checks, 2,924 unit tests and 97
property checks; exact reconstruction of all five feature trees from patches.
Lint reported one pre-existing warning. Native tests also passed after renaming
the switch, and both standalone compiler patches were refreshed and checked.

These are local validation results. Both compiler source repositories are public,
and CE builders can clone the source branches without credentials.
Upstream review and deployment are still required.
No godbolt.org deployment has been performed.

Public experimental integration PRs:

- [compiler-explorer/clang-builder#129](https://github.com/compiler-explorer/clang-builder/pull/129)
- [compiler-explorer/gcc-builder#66](https://github.com/compiler-explorer/gcc-builder/pull/66)
- [compiler-explorer/compiler-workflows#99](https://github.com/compiler-explorer/compiler-workflows/pull/99)
- [compiler-explorer/infra#2642](https://github.com/compiler-explorer/infra/pull/2642)
- [compiler-explorer/compiler-explorer#9714](https://github.com/compiler-explorer/compiler-explorer/pull/9714)
All five CE integration PRs are ready for maintainer review.
