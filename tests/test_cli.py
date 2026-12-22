from agent_herald.cli import main


def test_shows_help(capsys):
    assert main([]) == 0
    assert "herald" in capsys.readouterr().out
