"""TOKYO web app (Streamlit). Run: streamlit run main.py"""
import logging

import streamlit as st
from streamlit_folium import st_folium

import config
from core import activity, assistant, context, edits, i18n, perf
from core.auth import check_password
from core.ratelimit import RateLimiter
from services.calendar_svc import add_deadline, get_deadlines_list
from services.map_svc import get_madrid_map

st.set_page_config(page_title="TOKYO", page_icon="⚡", layout="wide")
log = logging.getLogger("tokyo.web")
ss = st.session_state


@st.cache_resource
def family_limit() -> RateLimiter:  # shared by all sessions of this server
  return RateLimiter(20, 600)


def visitor() -> str:
  """Client IP. Behind Caddy, X-Forwarded-For is set by Caddy itself (it ignores
  the client's own value), and port 8501 is only reachable from this machine."""
  forwarded = (st.context.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
  ip = st.context.ip_address
  # Only ever key limits on a real string: anything else is one shared "unknown".
  return forwarded or (ip if isinstance(ip, str) and ip else "unknown")


def tr(key: str, **values) -> str:
  return i18n.t(key, ss.lang, **values)


# --- HEADER: title left, language picker top right (on every screen) ---
# The choice lives in the URL too (?lang=id), so a bookmark keeps the language.
if "lang" not in ss:
  ss.lang = i18n.valid(st.query_params.get("lang"), config.DEFAULT_LANG)
title_col, lang_col = st.columns([5, 1.4], vertical_alignment="center")
title_col.title("⚡ TOKYO")
lang_col.selectbox("🌐", i18n.LANGS, key="lang", format_func=i18n.LANG_NAMES.get,
                   label_visibility="collapsed")
st.query_params["lang"] = ss.lang

# --- LOGIN: nothing is shown without a password. Family password = schedule
# only; owner password = email + calendar changes too (checked again in
# core.assistant, so hiding buttons is not the only lock). ---
ss.setdefault("role", None)  # None | "family" | "owner"
if not ss.role:
  with st.form("login", clear_on_submit=True):
    pw = st.text_input(tr("password"), type="password")
    if st.form_submit_button(tr("log_in")) and pw:
      role = check_password(pw, visitor())
      if role:
        ss.role = role
        activity.log("owner_login" if role == "owner" else "login",
                     "Owner" if role == "owner" else "Family", "web")
        st.rerun()
      if role is False:
        activity.log("login_failed", "Someone", "web")
      st.error(tr("locked") if role is None else tr("wrong_password"))
  st.stop()
ss.owner = ss.role == "owner"

ss.setdefault("messages", [{"role": "assistant", "greeting": True}])
ss.setdefault("mic_key", 0)
ss.setdefault("speak_text", True)
ss.setdefault("pending", {})  # owner: proposed edits/deletes waiting for ✅

st.caption("Tracks Obligations, Keeps You On-time")
if not ss.owner:
  st.info(tr("family_banner", owner=config.OWNER_NAME))

# --- SIDEBAR ---
with st.sidebar:
  w = context.weather()
  if w:
    st.metric("Madrid", f"{w['temperature']}°C", tr("feels_like", t=w["feels_like"]),
              delta_color="off")
    st.caption(tr("weather_line", condition=i18n.weather_word(w["condition"], ss.lang),
                  low=w["min"], high=w["max"], rain=w["rain_chance"]))

  st.divider()
  st.subheader(tr("agenda"))
  events = context.events()
  st.markdown(get_deadlines_list(events, ss.lang) if events is not None else tr("calendar_off"))

  if ss.owner:
    with st.expander(tr("activity")):
      st.text(activity.format_recent(20))
    with st.expander(tr("performance")):
      st.code(perf.format_summary(perf.recent(500)), language=None)
    with st.expander(tr("add_event")):
      title = st.text_input(tr("title"))
      date = st.date_input(tr("date"))
      if st.button(tr("save_event")) and title:
        st.success(add_deadline(title, str(date)))
        context.invalidate("agenda")
        st.rerun()

    with st.expander(tr("edit_event")):
      if ss.get("flash"):
        st.info(ss.pop("flash"))
      editable = [e for e in (events or []) if e.get("writable")]
      if not editable:
        st.caption(tr("none_editable"))
      else:
        i = st.selectbox(
            tr("event"), range(len(editable)),
            format_func=lambda i: f"{editable[i]['summary']} · " + editable[i]["start"].strftime(
                "%d/%m" if editable[i]["all_day"] else "%d/%m %H:%M"))
        ev = editable[i]
        with st.form(f"edit_{ev['id']}"):
          new_title = st.text_input(tr("title"), ev["summary"])
          new_date = st.date_input(tr("date"), ev["start"].date())
          if not ev["all_day"]:
            t1 = st.time_input(tr("start"), ev["start"].time())
            t2 = st.time_input(tr("end"), ev["end"].time())
          saved = st.form_submit_button(tr("save_changes"))
        if saved:
          changes = {}
          if new_title.strip() and new_title.strip() != ev["summary"]:
            changes["new_title"] = new_title.strip()
          if new_date != ev["start"].date():
            changes["new_date"] = new_date.isoformat()
          if not ev["all_day"]:
            if t1 != ev["start"].time():
              changes["new_start"] = t1.strftime("%H:%M")
            if t2 != ev["end"].time():
              changes["new_end"] = t2.strftime("%H:%M")
          if changes:  # the form itself is the confirmation
            action, error = edits.propose_edit([ev], 1, ss.lang, **changes)
            ss.flash = error or edits.execute(action)
          else:
            ss.flash = tr("no_changes")
          st.rerun()
        if ss.get("confirm_delete") == ev["id"]:
          st.warning(tr("confirm_delete", title=ev["summary"]))
          c1, c2 = st.columns(2)
          if c1.button(tr("yes_delete")):
            action, error = edits.propose_delete([ev], 1, ss.lang)
            ss.flash = error or edits.execute(action)
            ss.confirm_delete = None
            st.rerun()
          if c2.button(tr("cancel")):
            ss.confirm_delete = None
            st.rerun()
        elif st.button(tr("delete_event")):
          ss.confirm_delete = ev["id"]
          st.rerun()

  st.divider()
  ss.speak_text = st.toggle(tr("speak"), value=ss.speak_text)
  if st.button(tr("clear_chat")):
    ss.messages = ss.messages[:1]
    st.rerun()

  st.divider()
  st.caption(tr("role_owner") if ss.owner else tr("role_family"))
  if st.button(tr("log_out")):
    for key in list(ss.keys()):  # forget role and chat (emails!), keep the language
      if key != "lang":
        del ss[key]
    st.rerun()

  with st.expander(tr("map")):
    place = st.text_input(tr("search_place"), "Gran Via")
    if place:
      st_folium(get_madrid_map(place), height=220, width=280)

# --- CHAT HISTORY ---
for m in ss.messages:
  with st.chat_message(m["role"]):
    st.markdown(tr("greeting") if m.get("greeting") else m["content"])
    if m.get("audio"):
      # Autoplay only the newest reply, once.
      st.audio(m["audio"], format="audio/wav", autoplay=m.pop("autoplay", False))
    for action in m.get("actions", []):
      if not ss.owner or action["id"] not in ss.pending:
        continue
      w = edits.words(action["lang"])
      st.info(action["label"])
      yes, no = st.columns(2)
      if yes.button(w["yes"], key=f"yes_{action['id']}"):
        ss.pending.pop(action["id"])
        with st.spinner("..."):
          ss.messages.append({"role": "assistant", "content": edits.execute(action)})
        st.rerun()
      if no.button(w["no"], key=f"no_{action['id']}"):
        ss.pending.pop(action["id"])
        ss.messages.append({"role": "assistant", "content": w["cancelled"]})
        st.rerun()


def history() -> list:
  return [{"role": m["role"], "content": m["content"]} for m in ss.messages[1:]]


def ask(fn, *args) -> assistant.Reply | None:
  """Never show a stack trace to the user (family included); log it instead."""
  if not ss.owner and not family_limit().hit(visitor()):
    st.warning(tr("too_many"))
    return None
  try:
    return fn(*args, owner=ss.owner)
  except Exception:
    log.exception("Answer failed")
    reply = assistant.Reply(tr("error"), ss.lang)
    reply.failed = True
    return reply


def respond(reply: assistant.Reply, user_text: str, voice_in: bool) -> None:
  if not ss.owner:
    activity.log("blocked" if reply.blocked else "asked", "Family", "web",
                 ("🎙️ " if voice_in else "") + user_text)
  ss.messages.append({"role": "user", "content": ("🎙️ " if voice_in else "") + user_text})
  msg = {"role": "assistant", "content": reply.text, "actions": reply.actions}
  ss.pending.update({a["id"]: a for a in reply.actions})
  if (voice_in or ss.speak_text) and not getattr(reply, "failed", False):
    try:
      msg["audio"], msg["autoplay"] = assistant.speak(reply), True
    except Exception:  # no voice is fine; no answer is not
      log.exception("Speech failed")
  for old in ss.messages:  # keep audio only on the latest reply to save memory
    old.pop("audio", None)
  ss.messages.append(msg)


# --- INPUTS ---
# Changing the widget key after use resets the recorder, so one recording
# is processed exactly once even though Streamlit reruns the script.
audio = st.audio_input(tr("mic"), key=f"mic_{ss.mic_key}")
if audio:
  with st.spinner(tr("listening")):
    reply = ask(assistant.ask_voice, audio.getvalue(), history(), ss.lang)
  ss.mic_key += 1
  if reply:
    respond(reply, reply.heard or tr("not_heard"), voice_in=True)
    st.rerun()

if prompt := st.chat_input(tr("chat_placeholder")):
  with st.spinner(tr("thinking")):
    reply = ask(assistant.ask_text, prompt, history(), ss.lang)
  if reply:
    respond(reply, prompt[:assistant.MAX_INPUT], voice_in=False)
    st.rerun()
