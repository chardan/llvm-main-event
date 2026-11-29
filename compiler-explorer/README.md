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
No public upstream integration PRs or godbolt.org deployment have been made.
CE source access, public submission, review and deployment remain outstanding.
