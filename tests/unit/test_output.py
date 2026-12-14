"""What the preparation of a product says: on the terminal for the command line, in the log for the web app."""
import logging

from fastapi.testclient import TestClient

from wildintel_publisher.shared import output


def test_on_the_terminal_it_prints_with_its_markup_and_goes_through_the_items(capsys):
    output.use_terminal()
    output.say("[green]✔[/green]  done")
    assert "✔  done" in capsys.readouterr().out
    assert list(output.track([1, 2, 3], description="Counting")) == [1, 2, 3]


def test_in_the_log_it_writes_plain_text_and_no_progress_bar(caplog, capsys):
    output.use_log()
    try:
        with caplog.at_level(logging.INFO, logger="wildintel_publisher.progress"):
            output.say("[red]✘  Could not download a.jpg[/red]")
            assert list(output.track(iter([1, 2]), description="Fetching images", total=2)) == [1, 2]
        assert [r.getMessage() for r in caplog.records] == ["✘  Could not download a.jpg", "Fetching images ..."]
        assert capsys.readouterr().out == ""
    finally:
        output.use_terminal()


def test_the_web_app_says_it_in_the_log_while_it_runs_and_goes_back_to_the_terminal_after(capsys):
    from wildintel_publisher.web.main import app

    with TestClient(app):
        output.say("while running")
        assert "while running" not in capsys.readouterr().out
    output.say("after")
    assert "after" in capsys.readouterr().out
