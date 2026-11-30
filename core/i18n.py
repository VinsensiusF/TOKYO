"""Interface text in every supported language (web app + Telegram).

The chosen language sets both the interface and the language TOKYO answers in.
To add a language: add it to LANG_NAMES, give every key below a translation,
and see core/lang.py for the voice."""
from __future__ import annotations

LANG_NAMES = {"en": "🇬🇧 English", "id": "🇮🇩 Bahasa Indonesia", "es": "🇪🇸 Español"}
LANGS = list(LANG_NAMES)

TEXT: dict[str, dict[str, str]] = {
    # --- web: login + header ---
    "language": {"en": "Language", "id": "Bahasa", "es": "Idioma"},
    "password": {"en": "Password", "id": "Kata sandi", "es": "Contraseña"},
    "log_in": {"en": "Log in", "id": "Masuk", "es": "Entrar"},
    "wrong_password": {"en": "Wrong password.", "id": "Password salah.",
                       "es": "Contraseña incorrecta."},
    "locked": {"en": "Too many attempts. Try again later.",
               "id": "Terlalu banyak percobaan. Coba lagi nanti.",
               "es": "Demasiados intentos. Inténtalo más tarde."},
    "family_banner": {
        "en": "👋 Family mode: ask about {owner}'s schedule here. {owner} can see your questions.",
        "id": "👋 Mode keluarga: tanya jadwal {owner} di sini. Pertanyaanmu bisa dilihat oleh {owner}.",
        "es": "👋 Modo familia: pregunta aquí por el horario de {owner}. {owner} puede ver tus preguntas."},
    "greeting": {"en": "Hi! TOKYO here. How can I help you today?",
                 "id": "Halo! TOKYO online. Ada yang bisa kubantu hari ini?",
                 "es": "¡Hola! Soy TOKYO. ¿En qué te ayudo hoy?"},

    # --- web: sidebar ---
    "feels_like": {"en": "feels {t}°C", "id": "terasa {t}°C", "es": "sensación {t}°C"},
    "weather_line": {"en": "{condition} · {low}–{high}°C · rain {rain}%",
                     "id": "{condition} · {low}–{high}°C · hujan {rain}%",
                     "es": "{condition} · {low}–{high}°C · lluvia {rain}%"},
    "agenda": {"en": "📅 Agenda", "id": "📅 Agenda", "es": "📅 Agenda"},
    "calendar_off": {"en": "⚠️ Google Calendar is not connected.",
                     "id": "⚠️ Google Calendar belum terhubung.",
                     "es": "⚠️ Google Calendar no está conectado."},
    "no_upcoming": {"en": "No upcoming events.", "id": "Tidak ada agenda mendatang.",
                    "es": "No hay eventos próximos."},
    "activity": {"en": "👀 Family activity", "id": "👀 Aktivitas keluarga",
                 "es": "👀 Actividad familiar"},
    "performance": {"en": "⏱️ Performance", "id": "⏱️ Performa", "es": "⏱️ Rendimiento"},
    "add_event": {"en": "➕ Add event", "id": "➕ Tambah agenda", "es": "➕ Añadir evento"},
    "title": {"en": "Title", "id": "Judul", "es": "Título"},
    "date": {"en": "Date", "id": "Tanggal", "es": "Fecha"},
    "save_event": {"en": "Save event", "id": "Simpan agenda", "es": "Guardar evento"},
    "edit_event": {"en": "✏️ Edit / delete event", "id": "✏️ Ubah / hapus agenda",
                   "es": "✏️ Editar / borrar evento"},
    "event": {"en": "Event", "id": "Agenda", "es": "Evento"},
    "start": {"en": "Start", "id": "Mulai", "es": "Inicio"},
    "end": {"en": "End", "id": "Selesai", "es": "Fin"},
    "save_changes": {"en": "💾 Save changes", "id": "💾 Simpan perubahan",
                     "es": "💾 Guardar cambios"},
    "no_changes": {"en": "Nothing changed.", "id": "Tidak ada yang berubah.",
                   "es": "No ha cambiado nada."},
    "none_editable": {
        "en": "No events you can change in the next two weeks (subscribed calendars, "
              "like a campus timetable, are read-only).",
        "id": "Tidak ada agenda yang bisa diubah dalam dua minggu ke depan (kalender "
              "langganan, seperti jadwal kampus, hanya bisa dibaca).",
        "es": "No hay eventos que puedas cambiar en las próximas dos semanas (los "
              "calendarios suscritos, como el del campus, son de solo lectura)."},
    "confirm_delete": {"en": "Delete '{title}'?", "id": "Yakin hapus '{title}'?",
                       "es": "¿Borrar '{title}'?"},
    "yes_delete": {"en": "🗑️ Yes, delete", "id": "🗑️ Ya, hapus", "es": "🗑️ Sí, borrar"},
    "cancel": {"en": "Cancel", "id": "Batal", "es": "Cancelar"},
    "delete_event": {"en": "🗑️ Delete this event", "id": "🗑️ Hapus agenda ini",
                     "es": "🗑️ Borrar este evento"},
    "speak": {"en": "🔊 Reply with voice", "id": "🔊 Jawab dengan suara",
              "es": "🔊 Responder con voz"},
    "clear_chat": {"en": "🧹 Clear chat", "id": "🧹 Hapus percakapan", "es": "🧹 Borrar chat"},
    "role_owner": {"en": "🔓 Owner", "id": "🔓 Pemilik", "es": "🔓 Propietario"},
    "role_family": {"en": "👨‍👩‍👧 Family", "id": "👨‍👩‍👧 Keluarga", "es": "👨‍👩‍👧 Familia"},
    "log_out": {"en": "🔒 Log out", "id": "🔒 Keluar", "es": "🔒 Salir"},
    "map": {"en": "🗺️ Madrid map", "id": "🗺️ Peta Madrid", "es": "🗺️ Mapa de Madrid"},
    "search_place": {"en": "Search a place", "id": "Cari lokasi", "es": "Buscar un lugar"},

    # --- web: chat ---
    "mic": {"en": "Talk to TOKYO", "id": "Bicara ke TOKYO", "es": "Habla con TOKYO"},
    "listening": {"en": "Listening & thinking...", "id": "Mendengarkan & berpikir...",
                  "es": "Escuchando y pensando..."},
    "thinking": {"en": "TOKYO is thinking...", "id": "TOKYO sedang berpikir...",
                 "es": "TOKYO está pensando..."},
    "not_heard": {"en": "(not heard)", "id": "(tidak terdengar)", "es": "(no se oyó)"},
    "chat_placeholder": {"en": "Message TOKYO...", "id": "Ketik pesan untuk TOKYO...",
                         "es": "Escribe a TOKYO..."},
    "error": {"en": "⚠️ Sorry, TOKYO is having trouble. Please try again in a moment.",
              "id": "⚠️ Maaf, TOKYO sedang bermasalah. Coba lagi sebentar lagi.",
              "es": "⚠️ Lo siento, TOKYO tiene un problema. Inténtalo de nuevo en un momento."},
    "too_many": {"en": "⏳ Too many messages. Try again in a few minutes.",
                 "id": "⏳ Terlalu banyak pesan. Coba lagi beberapa menit lagi.",
                 "es": "⏳ Demasiados mensajes. Inténtalo en unos minutos."},

    # --- Telegram ---
    "tg_start_owner": {
        "en": "⚡ TOKYO online (owner). /family manages who can see your schedule, "
              "/activity shows what they asked.",
        "id": "⚡ TOKYO online (pemilik). /family mengatur siapa yang bisa melihat jadwalmu, "
              "/activity menunjukkan apa yang mereka tanyakan.",
        "es": "⚡ TOKYO en línea (propietario). /family gestiona quién ve tu horario, "
              "/activity muestra lo que preguntaron."},
    "tg_start_family": {
        "en": "⚡ Hi! I'm TOKYO, {owner}'s assistant. Ask me about {owner}'s schedule, "
              "e.g. \"what's on tomorrow?\"",
        "id": "⚡ Halo! Aku TOKYO, asisten {owner}. Tanya jadwal {owner}, "
              "misalnya \"besok ada apa?\"",
        "es": "⚡ ¡Hola! Soy TOKYO, el asistente de {owner}. Pregúntame por el horario de "
              "{owner}, p. ej. \"¿qué hay mañana?\""},
    "tg_commands": {
        "en": "/language changes the language, /voice turns spoken replies on or off, "
              "/reset clears memory.",
        "id": "/language mengganti bahasa, /voice menyalakan atau mematikan balasan suara, "
              "/reset menghapus ingatan.",
        "es": "/language cambia el idioma, /voice activa o desactiva las respuestas "
              "habladas, /reset borra la memoria."},
    "tg_voice_on": {"en": "🔊 Spoken replies for text messages: ON",
                    "id": "🔊 Balasan suara untuk pesan teks: AKTIF",
                    "es": "🔊 Respuestas habladas para mensajes de texto: ACTIVADAS"},
    "tg_voice_off": {"en": "🔇 Spoken replies for text messages: OFF",
                     "id": "🔇 Balasan suara untuk pesan teks: MATI",
                     "es": "🔇 Respuestas habladas para mensajes de texto: DESACTIVADAS"},
    "tg_reset": {"en": "🧹 Memory cleared.", "id": "🧹 Ingatan dihapus.",
                 "es": "🧹 Memoria borrada."},
    "tg_too_long": {"en": "🎙️ That recording is too long. Keep it under 2 minutes, please.",
                    "id": "🎙️ Rekamannya terlalu panjang. Maksimal 2 menit, ya.",
                    "es": "🎙️ La grabación es demasiado larga. Máximo 2 minutos, por favor."},
    "tg_error": {"en": "⚠️ Something went wrong", "id": "⚠️ Ada yang salah",
                 "es": "⚠️ Algo salió mal"},
    "tg_choose_language": {"en": "🌐 Choose a language:", "id": "🌐 Pilih bahasa:",
                           "es": "🌐 Elige un idioma:"},
    "tg_language_set": {"en": "✅ Language: English. I'll reply in English from now on.",
                        "id": "✅ Bahasa: Indonesia. Mulai sekarang aku membalas dalam "
                              "bahasa Indonesia.",
                        "es": "✅ Idioma: español. A partir de ahora responderé en español."},
}

# Weather words from services/weather_svc.py (written in English there).
WEATHER = {
    "clear": {"id": "cerah", "es": "despejado"},
    "mostly clear": {"id": "cerah berawan", "es": "mayormente despejado"},
    "partly cloudy": {"id": "berawan sebagian", "es": "parcialmente nublado"},
    "overcast": {"id": "mendung", "es": "cubierto"},
    "fog": {"id": "kabut", "es": "niebla"},
    "drizzle": {"id": "gerimis", "es": "llovizna"},
    "rain": {"id": "hujan", "es": "lluvia"},
    "heavy rain": {"id": "hujan lebat", "es": "lluvia fuerte"},
    "snow": {"id": "salju", "es": "nieve"},
    "heavy snow": {"id": "salju lebat", "es": "nevada fuerte"},
    "showers": {"id": "hujan lokal", "es": "chubascos"},
    "heavy showers": {"id": "hujan lokal lebat", "es": "chubascos fuertes"},
    "thunderstorm": {"id": "badai petir", "es": "tormenta"},
    "unknown": {"id": "tidak diketahui", "es": "desconocido"},
}


def valid(lang: str | None, fallback: str = "en") -> str:
  return lang if lang in LANG_NAMES else fallback


def t(key: str, lang: str, **values) -> str:
  """Text for `key` in `lang` (English if missing), with {placeholders} filled."""
  entry = TEXT[key]
  return entry.get(lang, entry["en"]).format(**values)


def weather_word(condition: str, lang: str) -> str:
  return WEATHER.get(condition, {}).get(lang, condition)
