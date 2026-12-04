"""Where the modules are put together: the one place that chooses each adapter."""
from wildintel_publisher.entrypoints.wiring.container import make_app_container
from wildintel_publisher.entrypoints.wiring.reports import ReportsProvider, build_reports
from wildintel_publisher.entrypoints.wiring.sessions import SessionsProvider, build_sessions

__all__ = ["ReportsProvider", "SessionsProvider", "build_reports", "build_sessions", "make_app_container"]
