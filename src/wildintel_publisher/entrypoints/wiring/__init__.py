"""Where the modules are put together: the one place that chooses each adapter."""
from wildintel_publisher.entrypoints.wiring.container import make_app_container
from wildintel_publisher.entrypoints.wiring.reports import ReportsProvider, build_reports
from wildintel_publisher.entrypoints.wiring.sessions import SessionsProvider, build_sessions
from wildintel_publisher.entrypoints.wiring.settings import SettingsProvider, build_settings

__all__ = ["ReportsProvider", "SessionsProvider", "SettingsProvider", "build_reports", "build_sessions",
           "build_settings", "make_app_container"]
