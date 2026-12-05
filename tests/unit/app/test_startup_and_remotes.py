"""Remotes copied by hand, and the browser opened once the server answers."""
import socket

from wildintel_publisher.modules.settings.infrastructure.schema import S3Remote, S3Settings
from wildintel_publisher.web import app_entry


def test_remotes_with_the_same_id_are_told_apart_and_keep_their_own_keys():
    remotes = [S3Remote(id="a", secret_key="one"), S3Remote(id="a", secret_key="two"), S3Remote(id="a-2")]

    settings = S3Settings(remotes=remotes)

    assert [r.id for r in settings.remotes] == ["a", "a-2", "a-2-2"]
    assert [r.secret_key for r in settings.remotes] == ["one", "two", None]


def test_the_wait_ends_when_something_listens():
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        assert app_entry._wait_until_listening(server.getsockname()[1], timeout=2)


def test_the_wait_gives_up_when_nothing_listens():
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))  # bound but not listening: connections are refused
        assert not app_entry._wait_until_listening(taken.getsockname()[1], timeout=0.5)
