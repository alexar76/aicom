import sys, runpy
import codex_plugin_scanner.guard.extension_builder.native_source_compiler as nsc
orig = nsc.run_source_compiler
def wrapped(command, payload, *a, **k):
    try:
        return orig(command, payload, *a, **k)
    except Exception as exc:
        print("SOURCE COMPILER", command, "raised", type(exc).__name__, "| code:", getattr(exc, "code", None), "| message:", str(exc)[:600], file=sys.stderr)
        for attr in ("detail", "details", "stderr", "payload"):
            if getattr(exc, attr, None): print("   ", attr, ":", str(getattr(exc, attr))[:800], file=sys.stderr)
        print("    payload sent:", {k: v for k, v in payload.items() if k != "root"}, file=sys.stderr)
        raise
nsc.run_source_compiler = wrapped
sys.argv = ["hol-guard", "extensions", "apply", "/work/kit2", "--repo", sys.argv[1], "--json"]
runpy.run_path("/work/venv/bin/hol-guard", run_name="__main__")
