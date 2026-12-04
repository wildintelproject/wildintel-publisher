"""Where the modules are put together: the one place that chooses each adapter."""
from wildintel_publisher.entrypoints.wiring.container import make_app_container
from wildintel_publisher.entrypoints.wiring.reports import ReportsProvider, build_reports

__all__ = ["ReportsProvider", "build_reports", "make_app_container"]
