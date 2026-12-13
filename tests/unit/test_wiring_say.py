"""What the services say: the terminal for the command line, the log for the web app."""
import logging

from wildintel_publisher.entrypoints import wiring
from wildintel_publisher.entrypoints.wiring.container import make_app_container
from wildintel_publisher.entrypoints.wiring.say import log_say, terminal_say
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


def test_log_say_writes_to_the_progress_logger(caplog):
    with caplog.at_level(logging.INFO, logger="wildintel_publisher.progress"):
        log_say("Copying the product ...")
    assert [r.getMessage() for r in caplog.records] == ["Copying the product ..."]
