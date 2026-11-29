# Experimental Compiler Explorer integration

**AI-generated integration and validation work**, prepared by OpenAI Codex
under Jesse Williamson's direction for *The main() Event*.

The five patches in `patches/` target clang-builder, gcc-builder,
compiler-workflows, infra and compiler-explorer. Recorded upstream revisions
and resulting feature trees are in `validation.json`. Proposed PR descriptions
are in `pr-bodies/`, with explicit experimental and AI disclosures.

Both compiler entries use `-std=c++26 -fthe-main-event`; Clang also selects its
packaged libc++. GCC contracts additionally need `-fcontracts`.

See [validation status](VALIDATION.md): Clang package checks passed; GCC package
and local CE API checks are pending. The source repositories remain private.
Five public integration draft PRs are open, listed below. CE source access,
review and deployment remain outstanding. Nothing has been deployed on godbolt.org.

- [compiler-explorer/clang-builder#129](https://github.com/compiler-explorer/clang-builder/pull/129)
- [compiler-explorer/gcc-builder#66](https://github.com/compiler-explorer/gcc-builder/pull/66)
- [compiler-explorer/compiler-workflows#99](https://github.com/compiler-explorer/compiler-workflows/pull/99)
- [compiler-explorer/infra#2642](https://github.com/compiler-explorer/infra/pull/2642)
- [compiler-explorer/compiler-explorer#9714](https://github.com/compiler-explorer/compiler-explorer/pull/9714)
