"""Auto-loaded by UE 5.4 PythonScriptPlugin when SpfToolkit is enabled."""

from __future__ import annotations

try:
    import unreal  # type: ignore

    from spf_toolkit import menus, session

    if session.is_interactive_editor():
        menus.register_menus()
    session.log_info("SpfToolkit v0.3.0 loaded (https://github.com/ssice-a/SPF-ue)")
except Exception as exc:
    try:
        import unreal  # type: ignore

        unreal.log_error(f"[SpfToolkit] Startup failed: {exc}")
    except Exception:
        pass
