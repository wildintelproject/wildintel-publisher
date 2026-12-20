"""The flows, put together."""
from __future__ import annotations

from dishka import Provider, Scope, provide

from wildintel_publisher.entrypoints.wiring.b2share import build_b2share
from wildintel_publisher.entrypoints.wiring.hfh import build_hfh
from wildintel_publisher.entrypoints.wiring.products import build_product_metadata, build_yolo
from wildintel_publisher.entrypoints.wiring.publications import build_publications
from wildintel_publisher.entrypoints.wiring.publishing import build_publishing
from wildintel_publisher.entrypoints.wiring.say import Say, log_say, terminal_say
from wildintel_publisher.entrypoints.wiring.sessions import build_sessions
from wildintel_publisher.entrypoints.wiring.zenodo import build_zenodo
from wildintel_publisher.modules.flows.application.use_cases import FlowsUseCases
from wildintel_publisher.modules.flows.domain.ports import FlowsService


def build_flows(say: Say = terminal_say) -> FlowsService:
    """The flows.

    Args:
        say: Where the repositories say their progress; the terminal by default.

    Returns:
        The service.
    """
    hfh, zenodo, b2share = build_hfh(say), build_zenodo(say), build_b2share(say)
    return FlowsUseCases(
        publications=build_publications(), yolo=build_yolo(), products=build_product_metadata(),
        publishing=build_publishing(say), sessions=build_sessions(),
        tokens={
            "hfh": lambda environment: hfh.resolve_token(None),
            "zenodo": lambda environment: zenodo.resolve_token(None, environment),
            "b2share": lambda environment: b2share.resolve_token(None, environment),
        },
    )


class FlowsProvider(Provider):
    """What Dishka gives of the flows."""
    def __init__(self, say: Say = log_say) -> None:
        """Gives services that say what they do somewhere.

        Args:
            say: Where; the log, as the web app has no terminal.
        """
        super().__init__()
        self._say = say

    @provide(scope=Scope.APP)
    def service(self) -> FlowsService:
        """The service, one for the whole app.

        Returns:
            ``build_flows(say)``.
        """
        return build_flows(self._say)
