"""TOKYO web app (Streamlit). Run: streamlit run main.py"""
import logging

import streamlit as st
from streamlit_folium import st_folium

import config
from core import activity, assistant, context, edits
from core.auth import check_password
from core.ratelimit import RateLimiter
from services.calendar_svc import add_deadline, get_deadlines_list
from services.map_svc import get_madrid_map

st.set_page_config(page_title="TOKYO", page_icon="⚡", layout="wide")
log = logging.getLogger("tokyo.web")
ERROR = "⚠️ Maaf, TOKYO sedang bermasalah. Coba lagi sebentar lagi."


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

# --- LOGIN: nothing is shown without a password. Family password = schedule
# only; owner password = email + calendar changes too (checked again in
# core.assistant, so hiding buttons is not the only lock). ---
ss = st.session_state
ss.setdefault("role", None)  # None | "family" | "owner"
if not ss.role:
  st.title("⚡ TOKYO")
  with st.form("login", clear_on_submit=True):
    pw = st.text_input("Password", type="password")
    if st.form_submit_button("Masuk") and pw:
      role = check_password(pw, visitor())
      if role:
        ss.role = role
        activity.log("owner_login" if role == "owner" else "login",
                     "Owner" if role == "owner" else "Family", "web")
        st.rerun()
      if role is False:
        activity.log("login_failed", "Someone", "web")
      st.error("Terlalu banyak percobaan. Coba lagi nanti." if role is None
               else "Password salah.")
  st.stop()
ss.owner = ss.role == "owner"

ss.setdefault("messages", [{"role": "assistant",
                            "content": "Halo! TOKYO online. Ada yang bisa kubantu hari ini?"}])
ss.setdefault("lang", config.DEFAULT_LANG)
ss.setdefault("mic_key", 0)
ss.setdefault("speak_text", True)
ss.setdefault("pending", {})  # owner: proposed edits/deletes waiting for ✅

st.title("⚡ TOKYO")
st.caption("Tracks Obligations, Keeps You On-time")
if not ss.owner:
  st.info(f"👋 Mode keluarga: tanya jadwal {config.OWNER_NAME} di sini. "
          f"Pertanyaanmu bisa dilihat oleh {config.OWNER_NAME}.")

# --- SIDEBAR ---
with st.sidebar:
  w = context.weather()
  if w:
    st.metric("Madrid", f"{w['temperature']}°C", f"terasa {w['feels_like']}°C",
              delta_color="off")
    st.caption(f"{w['condition']} · {w['min']}–{w['max']}°C · hujan {w['rain_chance']}%")

  st.divider()
  st.subheader("📅 Agenda")
  events = context.events()
  st.markdown(get_deadlines_list(events) if events is not None
              else "⚠️ Google Calendar belum terhubung.")

  if ss.owner:
    with st.expander("👀 Aktivitas keluarga"):
      st.text(activity.format_recent(20))
    with st.expander("➕ Tambah agenda"):
      title = st.text_input("Judul")
      date = st.date_input("Tanggal")
      if st.button("Simpan agenda") and title:
        st.success(add_deadline(title, str(date)))
        context.invalidate("agenda")
        st.rerun()

    with st.expander("✏️ Ubah / hapus agenda"):
      if ss.get("flash"):
        st.info(ss.pop("flash"))
      editable = [e for e in (events or []) if e.get("writable")]
      if not editable:
        st.caption("Tidak ada agenda yang bisa diubah minggu ini "
                   "(kalender langganan, seperti jadwal kampus, hanya bisa dibaca).")
      else:
        i = st.selectbox(
            "Agenda", range(len(editable)),
            format_func=lambda i: f"{editable[i]['summary']} · " + editable[i]["start"].strftime(
                "%a %d/%m" if editable[i]["all_day"] else "%a %d/%m %H:%M"))
        ev = editable[i]
        with st.form(f"edit_{ev['id']}"):
          new_title = st.text_input("Judul", ev["summary"])
          new_date = st.date_input("Tanggal", ev["start"].date())
          if not ev["all_day"]:
            t1 = st.time_input("Mulai", ev["start"].time())
            t2 = st.time_input("Selesai", ev["end"].time())
          saved = st.form_submit_button("💾 Simpan perubahan")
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
            ss.flash = "Tidak ada yang berubah."
          st.rerun()
        if ss.get("confirm_delete") == ev["id"]:
          st.warning(f"Yakin hapus '{ev['summary']}'?")
          c1, c2 = st.columns(2)
          if c1.button("🗑️ Ya, hapus"):
            action, error = edits.propose_delete([ev], 1, ss.lang)
            ss.flash = error or edits.execute(action)
            ss.confirm_delete = None
            st.rerun()
          if c2.button("Batal"):
            ss.confirm_delete = None
            st.rerun()
        elif st.button("🗑️ Hapus agenda ini"):
          ss.confirm_delete = ev["id"]
          st.rerun()

  st.divider()
  ss.speak_text = st.toggle("🔊 Jawab dengan suara", value=ss.speak_text)
  if st.button("🧹 Hapus percakapan"):
    ss.messages = ss.messages[:1]
    st.rerun()

  st.divider()
  st.caption("🔓 Pemilik" if ss.owner else "👨‍👩‍👧 Keluarga")
  if st.button("🔒 Keluar"):
    ss.clear()  # forget role and chat, so emails don't stay on screen
    st.rerun()

  with st.expander("🗺️ Peta Madrid"):
    place = st.text_input("Cari lokasi", "Gran Via")
    if place:
      st_folium(get_madrid_map(place), height=220, width=280)

# --- CHAT HISTORY ---
for i, m in enumerate(ss.messages):
  with st.chat_message(m["role"]):
    st.markdown(m["content"])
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
    st.warning("⏳ Terlalu banyak pesan. Coba lagi beberapa menit lagi.")
    return None
  try:
    return fn(*args, owner=ss.owner)
  except Exception:
    log.exception("Answer failed")
    return assistant.Reply(ERROR, ss.lang)


def respond(reply: assistant.Reply, user_text: str, voice_in: bool) -> None:
  if not ss.owner:
    activity.log("blocked" if reply.blocked else "asked", "Family", "web",
                 ("🎙️ " if voice_in else "") + user_text)
  ss.lang = reply.lang
  ss.messages.append({"role": "user", "content": ("🎙️ " if voice_in else "") + user_text})
  msg = {"role": "assistant", "content": reply.text, "actions": reply.actions}
  ss.pending.update({a["id"]: a for a in reply.actions})
  if (voice_in or ss.speak_text) and reply.text != ERROR:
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
audio = st.audio_input("Bicara ke TOKYO", key=f"mic_{ss.mic_key}")
if audio:
  with st.spinner("Mendengarkan & berpikir..."):
    reply = ask(assistant.ask_voice, audio.getvalue(), history(), ss.lang)
  ss.mic_key += 1
  if reply:
    respond(reply, reply.heard or "(tidak terdengar)", voice_in=True)
    st.rerun()

if prompt := st.chat_input("Ketik pesan untuk TOKYO..."):
  with st.spinner("TOKYO sedang berpikir..."):
    reply = ask(assistant.ask_text, prompt, history(), ss.lang)
  if reply:
    respond(reply, prompt[:assistant.MAX_INPUT], voice_in=False)
    st.rerun()
