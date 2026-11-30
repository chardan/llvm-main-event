# Experimental Compiler Explorer integration

**AI-generated integration and validation work**, prepared by OpenAI Codex
under Jesse Williamson's direction for *The main() Event*.

The five patches in `patches/` target clang-builder, gcc-builder,
compiler-workflows, infra and compiler-explorer. Their recorded upstream
revisions and resulting feature trees are in `validation.json`.
`pr-bodies/` contains the current descriptions with experimental and AI
disclosures. See [validation results](VALIDATION.md) for package and API checks.

Both compiler entries default to `-std=c++26 -fthe-main-event`. Clang also
selects its packaged libc++; GCC contracts additionally need `-fcontracts`.
Both compiler source repositories and their draft implementation PRs are public.
CE builders can clone the source branches without credentials. Upstream review
and production deployment remain outstanding.

The public integration PRs are open:

- [compiler-explorer/clang-builder#129](https://github.com/compiler-explorer/clang-builder/pull/129)
- [compiler-explorer/gcc-builder#66](https://github.com/compiler-explorer/gcc-builder/pull/66)
- [compiler-explorer/compiler-workflows#99](https://github.com/compiler-explorer/compiler-workflows/pull/99)
- [compiler-explorer/infra#2642](https://github.com/compiler-explorer/infra/pull/2642)
- [compiler-explorer/compiler-explorer#9714](https://github.com/compiler-explorer/compiler-explorer/pull/9714)

All five CE integration PRs are ready for maintainer review.
