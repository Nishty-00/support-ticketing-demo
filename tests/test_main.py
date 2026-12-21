from ticketing.__main__ import main


def test_demo_runs(capsys):
    main()
    out = capsys.readouterr().out
    assert "Open tickets by priority:" in out
    assert "#1 Card charged twice (urgent)" in out
    assert "Audit trail for #1:" in out
