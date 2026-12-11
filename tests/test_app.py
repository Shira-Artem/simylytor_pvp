from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app.py"


def assert_clean(app):
    assert not app.exception, [e.message for e in app.exception]


def test_ui_full_experiment_balance_apply_and_repeat():
    app = AppTest.from_file(str(APP), default_timeout=60).run()
    assert_clean(app)
    assert len(app.tabs) == 6
    app.button(key="run").click().run()
    assert_clean(app)
    assert len(app.session_state.experiment.battles) == 1000
    assert len(app.get("plotly_chart")) >= 5
    assert len(app.get("download_button")) >= 4
    app.button(key="find_balance").click().run(timeout=60)
    assert_clean(app)
    assert len(app.session_state.balance.proposals) == 2
    chosen = app.session_state.balance.proposals[0]
    app.button(key="apply_1").click().run()
    assert_clean(app)
    assert app.session_state.classes == chosen.classes
    assert app.number_input(key=f"stat_{chosen.fighter_index}_{chosen.field}").value == chosen.new_value
    app.button(key="run").click().run()
    assert_clean(app)
    assert app.session_state.experiment.classes == chosen.classes
    assert app.session_state.previous.classes != chosen.classes
    assert app.session_state.experiment.seed == 38


def test_ui_settings_import_state_and_reset(defaults):
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    app.number_input(key="stat_0_hp").set_value(1300)
    app.button(key="FormSubmitter:class_settings-Сохранить настройки").click().run()
    assert_clean(app)
    assert app.session_state.classes[0].hp == 1300
    app.session_state.pending_configuration = defaults
    app.run()
    assert_clean(app)
    assert app.number_input(key="stat_0_hp").value == defaults[0][0].hp
    app.number_input(key="stat_0_hp").set_value(1400)
    app.button(key="FormSubmitter:class_settings-Сохранить настройки").click().run()
    app.button(key="reset").click().run()
    assert_clean(app)
    assert app.session_state.classes == defaults[0]
