"""What the services say: the terminal for the command line, the log for the web app."""
import logging

from wildintel_publisher.entrypoints import wiring
from wildintel_publisher.entrypoints.wiring.container import make_app_container
from wildintel_publisher.entrypoints.wiring.say import log_say, terminal_say
from wildintel_publisher.modules.flows.domain.ports import FlowsService
from wildintel_publisher.modules.publishing.domain.ports import PublishingService
from wildintel_publisher.modules.repositories.b2share.domain.ports import B2ShareService
from wildintel_publisher.modules.repositories.hfh.domain.ports import HFHService
from wildintel_publisher.modules.repositories.zenodo.domain.ports import ZenodoService
from wildintel_publisher.modules.sources.domain.ports import TrapperService


def test_the_command_line_says_it_on_the_terminal():
    assert wiring.build_hfh()._say is terminal_say
    assert wiring.build_zenodo()._say is terminal_say
    assert wiring.build_trapper()._say is terminal_say


def test_the_web_app_says_it_in_the_log_and_every_service_shares_the_same_say():
    container = make_app_container()
    try:
        hfh = container.get(HFHService)
        assert hfh._say is log_say
        assert container.get(ZenodoService)._say is log_say
        assert container.get(B2ShareService)._say is log_say
        assert container.get(TrapperService)._say is log_say
        # the repository B2SHARE and Zenodo hand the product to is the one of the app, not another that prints
        assert container.get(B2ShareService)._hfh is hfh
    finally:
        container.close()


def test_log_say_writes_to_the_progress_logger_in_plain_text(caplog):
    with caplog.at_level(logging.INFO, logger="wildintel_publisher.progress"):
        log_say("[green]✔[/green] Copying the product ...")
    assert [r.getMessage() for r in caplog.records] == ["✔ Copying the product ..."]


def test_the_wiring_and_the_products_share_the_two_channels():
    from wildintel_publisher.shared import output

    assert terminal_say == output.TERMINAL.say and log_say == output.LOG.say


def test_the_flows_of_the_web_app_build_no_service_that_prints_on_the_terminal():
    builders = (wiring.build_hfh, wiring.build_zenodo, wiring.build_b2share)
    for build in builders:
        build.cache_clear()
    container = make_app_container()
    try:
        container.get(FlowsService)
        container.get(PublishingService)
        # one of each, and it says in the log: none was made for the terminal by the flows or by publishing
        assert [build.cache_info().currsize for build in builders] == [1, 1, 1]
        assert container.get(HFHService)._say is log_say
    finally:
        container.close()
        for build in builders:
            build.cache_clear()


def test_the_wiring_exports_every_builder_and_provider_it_has():
    import inspect
    import pkgutil

    from wildintel_publisher.entrypoints.wiring import __all__ as exported

    found = set()
    for module in pkgutil.iter_modules(wiring.__path__):
        loaded = __import__(f"{wiring.__name__}.{module.name}", fromlist=["*"])
        found |= {
            name for name, member in inspect.getmembers(loaded)
            if getattr(member, "__module__", None) == loaded.__name__
            and (name.startswith("build_") or name.endswith("Provider")) and not name.startswith("_")
        }
    assert sorted(found - set(exported)) == []
