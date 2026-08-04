# Implementation notes - Issue #1 desktop analysis failure

## Decisions

- `cli/standalone_cmd.py`: expose an internal `standalone --self-check` path that loads `o200k_base` without starting the server or desktop window, so CI can test the frozen executable rather than source Python.
- `scripts/build_standalone.py`: collect `tiktoken` plus every `tiktoken_ext` submodule on all build platforms.
- Release the fix as `v0.1.1`; the only existing release predates the corrected DeepSeek defaults.

## Surprises

- The existing PyInstaller analysis includes the `tiktoken_ext` namespace but omits `tiktoken_ext.openai_public`, while the `--help` smoke test still passes.
- Invoking a windowed executable directly from PowerShell can return before the process exits, so both workflows use `subprocess.run(..., check=True)` to wait for the self-check and propagate failures.

## Verification

- The PyInstaller analysis and PYZ manifests include `tiktoken_ext.openai_public`.
- The frozen Windows executable completed `standalone --self-check` with exit code 0 and left no TaiJianICU process running.
- The source self-check, all 174 tests, Ruff on changed Python files, Python compilation, workflow YAML parsing, and whitespace validation pass before release.
