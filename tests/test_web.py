"""Web app, driven with Streamlit's test runner (no browser, no real AI)."""
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from conftest import FAMILY_PW, OWNER_PW, event
from core import activity, assistant, i18n


@pytest.fixture(autouse=True)
def fresh_web(monkeypatch, calendar):
  st.cache_resource.clear()
  calendar([event("Gym", days=1, start="18:00", end="19:00"),
            event("TECH TRENDS", writable=False, n=2)])
  monkeypatch.setattr(assistant, "speak", lambda reply: b"RIFF")


def en(key, **kw):
  return i18n.t(key, "en", **kw)


def open_app(password=None) -> AppTest:
  at = AppTest.from_file("../main.py", default_timeout=60).run()
  if password is not None:
    at.text_input[0].input(password)
    at.button[0].click()
    at.run()
  return at


def labels(at):
  return [e.label for e in at.sidebar.expander]


def test_nothing_is_shown_without_a_password():
  at = open_app()
  assert not at.exception
  assert at.session_state["role"] is None
  assert len(at.sidebar.markdown) == 0 and len(at.chat_input) == 0
  assert [t.label for t in at.text_input] == ["Password"]


def test_wrong_password_and_lockout():
  at = open_app("wrong")
  assert [e.value for e in at.error] == [en("wrong_password")]
  for _ in range(5):
    at = open_app("wrong")
  at = open_app(OWNER_PW)   # same visitor, now locked even with the right password
  assert at.session_state["role"] is None and at.error[0].value == en("locked")
  assert [e["event"] for e in activity.recent(10)].count("login_failed") == 5


def test_family_view():
  at = open_app(FAMILY_PW)
  assert at.session_state["role"] == "family" and not at.exception
  assert at.info[0].value in en("family_banner", owner="Alex")   # Streamlit drops the leading emoji
  assert not {en("edit_event"), en("add_event"), en("activity")} & set(labels(at))
  assert activity.recent(1)[0]["event"] == "login"


def test_owner_view():
  at = open_app(OWNER_PW)
  assert at.session_state["role"] == "owner"
  assert {en("edit_event"), en("add_event"), en("activity")} <= set(labels(at))
  assert activity.recent(1)[0]["event"] == "owner_login"


def test_owner_editor_only_lists_writable_events():
  at = open_app(OWNER_PW)
  options = at.sidebar.selectbox[0].options
  assert len(options) == 1 and options[0].startswith("Gym")


def test_family_question_is_answered_and_logged(monkeypatch):
  seen = []
  monkeypatch.setattr(assistant, "ask_text",
                      lambda t, h, l, owner: seen.append(owner) or assistant.Reply("Gym 18:00", "id"))
  at = open_app(FAMILY_PW)
  at.chat_input[0].set_value("jadwal besok?").run()
  assert seen == [False] and at.chat_message[-1].markdown[0].value == "Gym 18:00"
  assert activity.recent(1)[0] == {**activity.recent(1)[0], "event": "asked", "text": "jadwal besok?"}


def test_errors_show_a_friendly_message_not_a_traceback(monkeypatch):
  monkeypatch.setattr(assistant, "ask_text",
                      lambda *a, **k: (_ for _ in ()).throw(ConnectionError("ollama:11434 refused")))
  at = open_app(OWNER_PW)
  at.chat_input[0].set_value("hi").run()
  assert not at.exception
  assert at.chat_message[-1].markdown[0].value == en("error")
  assert "11434" not in str([m.markdown[0].value for m in at.chat_message])


def test_voice_failure_still_shows_the_answer(monkeypatch):
  monkeypatch.setattr(assistant, "ask_text", lambda *a, **k: assistant.Reply("Hello", "en"))
  monkeypatch.setattr(assistant, "speak", lambda r: (_ for _ in ()).throw(OSError("no voice")))
  at = open_app(OWNER_PW)
  at.chat_input[0].set_value("hi").run()
  assert not at.exception and at.chat_message[-1].markdown[0].value == "Hello"


def test_family_message_flood_is_limited(monkeypatch):
  monkeypatch.setattr(assistant, "ask_text", lambda *a, **k: assistant.Reply("ok", "en"))
  at = open_app(FAMILY_PW)
  for i in range(22):
    at.chat_input[0].set_value(f"q{i}").run()
  assert any(w.value and w.value in en("too_many") for w in at.warning)


def test_confirm_buttons_cancel_without_touching_calendar(monkeypatch):
  from core import edits
  monkeypatch.setattr(edits, "execute", lambda a: pytest.fail("executed"))
  action, _ = edits.propose_delete([event("Gym")], 1, "id")
  monkeypatch.setattr(assistant, "ask_text",
                      lambda *a, **k: assistant.Reply("Hapus Gym?", "id", actions=[action]))
  at = open_app(OWNER_PW)
  at.chat_input[0].set_value("hapus gym").run()
  assert [b.label for b in at.button if b.key and action["id"] in b.key] == ["✅ Ya, lakukan", "❌ Batal"]
  [b for b in at.button if b.key == f"no_{action['id']}"][0].click()
  at.run()
  assert at.chat_message[-1].markdown[0].value.startswith("Dibatalkan")


def test_confirm_button_executes_once(monkeypatch):
  from core import edits
  done = []
  monkeypatch.setattr(edits, "execute", lambda a: done.append(a) or "✅ Dihapus: Gym")
  action, _ = edits.propose_delete([event("Gym")], 1, "id")
  monkeypatch.setattr(assistant, "ask_text",
                      lambda *a, **k: assistant.Reply("Hapus Gym?", "id", actions=[action]))
  at = open_app(OWNER_PW)
  at.chat_input[0].set_value("hapus gym").run()
  [b for b in at.button if b.key == f"yes_{action['id']}"][0].click()
  at.run()
  assert len(done) == 1 and at.chat_message[-1].markdown[0].value == "✅ Dihapus: Gym"
  assert not [b for b in at.button if b.key and action["id"] in b.key]   # buttons gone


def test_logout_forgets_everything(monkeypatch):
  monkeypatch.setattr(assistant, "ask_text", lambda *a, **k: assistant.Reply("Your emails: ...", "en"))
  at = open_app(OWNER_PW)
  at.chat_input[0].set_value("emails?").run()
  [b for b in at.sidebar.button if b.label == en("log_out")][0].click()
  at.run()
  assert at.session_state["role"] is None and "messages" not in at.session_state
  assert len(at.chat_message) == 0


# --- language picker -------------------------------------------------------------

def test_english_is_the_default():
  at = open_app(OWNER_PW)
  assert at.session_state["lang"] == "en"
  assert at.selectbox[0].value == "en" and at.selectbox[0].options[0] == "🇬🇧 English"
  assert at.chat_message[0].markdown[0].value == en("greeting")


@pytest.mark.parametrize("lang", ["id", "es"])
def test_switching_language_changes_interface_and_answers(lang, monkeypatch):
  seen = []
  monkeypatch.setattr(assistant, "ask_text",
                      lambda t, h, l, owner: seen.append(l) or assistant.Reply("ok", l))
  at = open_app(OWNER_PW)
  at.selectbox[0].set_value(lang).run()
  assert at.query_params["lang"] in (lang, [lang])
  assert {i18n.t("edit_event", lang), i18n.t("add_event", lang)} <= set(labels(at))
  assert at.chat_message[0].markdown[0].value == i18n.t("greeting", lang)
  at.chat_input[0].set_value("what's on tomorrow?").run()
  assert seen == [lang]   # the AI is told to answer in the picked language


def test_language_can_be_picked_before_login_and_survives_logout():
  at = open_app()
  at.selectbox[0].set_value("es").run()
  assert at.text_input[0].label == i18n.t("password", "es")
  at.text_input[0].input(OWNER_PW)
  at.button[0].click()
  at.run()
  assert at.session_state["role"] == "owner" and at.session_state["lang"] == "es"
  [b for b in at.sidebar.button if b.label == i18n.t("log_out", "es")][0].click()
  at.run()
  assert at.session_state["role"] is None and at.session_state["lang"] == "es"


def test_language_from_link_and_bad_values():
  at = AppTest.from_file("../main.py", default_timeout=60)
  at.query_params["lang"] = "id"
  assert at.run().session_state["lang"] == "id"
  at = AppTest.from_file("../main.py", default_timeout=60)
  at.query_params["lang"] = "<script>"
  assert at.run().session_state["lang"] == "en"


def test_performance_panel_is_owner_only():
  assert en("performance") not in labels(open_app(FAMILY_PW))
  assert en("performance") in labels(open_app(OWNER_PW))
