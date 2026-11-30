<div align="center">

# ⚡ TOKYO

### Your private AI assistant that knows your classes, reads your inbox and talks back in your language.

**T**he **O**ne **K**eeping **Y**ou **O**rganized

![Local AI](https://img.shields.io/badge/AI-100%25%20local-6f42c1)
![Languages](https://img.shields.io/badge/speaks-🇮🇩%20🇬🇧%20🇪🇸-0a7cff)
![Docker](https://img.shields.io/badge/runs%20in-Docker-2496ed)

[Meet TOKYO](#-meet-tokyo) · [See it in action](#-see-it-in-action) · [Getting started](#-getting-started) · [How it works](#-how-it-works) · [FAQ](#-faq)

</div>

---

## 👋 Meet TOKYO

TOKYO is a personal assistant that lives on **your own computer**, not in someone else's cloud. Think of it as a pocket chief of staff: it keeps track of where you need to be, what's waiting in your inbox and what the sky is about to do, and tells you in whichever language you happen to be thinking in.

| | |
|---|---|
| 🪪 **Name** | **T**he **O**ne **K**eeping **Y**ou **O**rganized |
| 🚄 **Named after** | Tokyo's trains: punctual, precise, and you never have to think about how they work |
| 🗣️ **Speaks** | 🇬🇧 English · 🇮🇩 Bahasa Indonesia · 🇪🇸 Español: pick one from the menu in the top-right corner (`/language` on Telegram) |
| 📱 **Where to find it** | Telegram (text or voice notes) and a web app |
| 🧠 **Knows** | Your Google Calendar, your Gmail inbox, today's weather, and the web |
| 😎 **Personality** | Casual, tactical, to the point: a friend who happens to have your timetable memorized |
| 🏠 **Lives** | On your laptop or your own server. Its AI brain, ears and voice all run locally |
| 🚫 **Won't** | Send or delete your emails, share your data, or make up your schedule |
| 🎂 **Born** | Madrid, 2026, for a Master's student juggling classes in three languages |

### A day with TOKYO

- **08:10** — Still in bed: 🎙️ *"Besok… eh, hari ini ada kelas apa?"* Classes, times and rooms, read out loud in Indonesian.
- **08:15** — *"What should I wear?"* Rain at 98%: waterproof jacket and an umbrella.
- **12:40** — Between lectures, a Spanish classmate asks about Wednesday. You ask TOKYO in Spanish; it answers in Spanish, midterm included.
- **18:30** — *"Cek emailku, ada yang penting?"* Two emails worth reading, one flagged as a possible phishing attempt.
- **21:00** — *"Tambahkan deadline Essay AI tanggal 30"* — and it's in your calendar.

---

## 💡 Why TOKYO exists

Studying abroad means juggling a timetable spread across rooms like MMB-602 and MMB-703, an inbox mixing university deadlines with promotions and security alerts, and a city where the weather decides between a coat and an umbrella. The information is all there, just scattered across apps and three languages.

The first TOKYO was a Streamlit dashboard on Gemini. It worked, but:

- **Privacy:** an assistant that reads your email shouldn't send it to a cloud AI.
- **Reliability:** the old code kept a list of five fallback models because servers were often busy. An assistant that sometimes isn't there isn't an assistant.
- **Learning:** building it locally means understanding every layer: speech, language detection, tool calling, OAuth, Docker. One API call teaches one thing; TOKYO teaches the whole stack.

---

## 🎬 See it in action

**🎙️ You:** *"Besok aku ada kelas apa?"*

```text
📅 Jadwalmu:
Senin 19/10 (BESOK):
  - 09:00-10:20 DATA MANAGEMENT I (Ses. 8) MMB-602
  - 10:30-11:50 INTRODUCTION TO AI AND MACHINE LEARNING (Ses. 8) MMB-602
  - 15:30-16:50 IS-RELATIONAL DATABASES-SQL LAB (Ses. 4) MMB-303
```

**🎙️ You:** *"¿Qué tengo el miércoles?"*

```text
📅 Tu horario:
miércoles 21/10:
  - 09:00-10:20 DATA MANAGEMENT I (Ses. 9) MMB-602
  - 10:30-11:50 INTRODUCTION TO AI AND MACHINE LEARNING (Ses. 9) MMB-602
  - 15:00-16:20 PROGRAMMING LAB (Ses. 2) MMB-703
```

**💬 You:** *"What should I wear today?"*

```text
🧥 Bring a jacket or a light sweater. It's a bit chilly with a high
   chance of rain, so a waterproof coat or umbrella would be wise.
```

**💬 You:** *"Cek emailku dong, ada yang penting?"*

```text
📬 Ada 2 email penting:
  1. Undangan dari kampus untuk career forum.
  2. Permintaan verifikasi akun.
     ⚠️ Cek langsung di aplikasi resminya, jangan klik link di email.
```

**💬 You:** *"Search the opening hours of Museo del Prado"*

```text
🔎 Monday to Saturday: 10:00-20:00
   Sundays and holidays: 10:00-19:00
   Source: the website TOKYO just read
```

Pick English, Indonesian or Spanish, and TOKYO **answers in that language, out loud**, on Telegram or in your browser. It understands all three, so your mum can ask in Indonesian while the page is in English.

---

## 🧭 What TOKYO stands for

A few principles shaped every decision in TOKYO, including the ones that made it slower or harder to build.

| | |
|---|---|
| 🔒 **Privacy by default** | Your emails, calendar and voice are processed on your own machine. Nothing is sent to an AI company. |
| 🎯 **Accuracy over eloquence** | When an answer must be exact, like class times and rooms, code reads it straight from your calendar. The AI only writes what can afford to sound human. |
| 🤝 **Honest about its limits** | If the calendar is unreachable or a search finds nothing, TOKYO says so instead of guessing. Web answers name their source. |
| 🛡️ **Least privilege** | Email is read-only. The calendar is only written to when you ask, and edits or deletes wait for your ✅. Only people you approve can see your schedule; email and calendar changes are locked to you by password and chat ID. |
| 🗣️ **Your language, not its own** | The whole app (buttons, menus and answers) switches to the language you pick, and everyone picks their own. |
| 🏠 **Yours to own** | Open models, free services, no subscription. It runs on hardware you control, and you can switch it off or remove it completely at any time. |

---

## 🚀 Getting started

Setting up your own TOKYO takes about 20 minutes. You'll connect **your own** Google account. You never need the author's files, and the author can never see your data.

> 🔐 **Your TOKYO is completely separate.** Cloning gives you the *code* (the blueprint), not anyone's *keys*. Your calendar access is created when **you** log in with **your** Google account, and it lives only on your computer. Never share your `.env` or `secrets/` folder, and never ask anyone for theirs.

### What you need

- A computer with **16 GB RAM** or more (TOKYO uses about 7 GB)
- **[Docker Desktop](https://www.docker.com/products/docker-desktop/)** (or OrbStack on Mac), with **at least 8 GB memory** assigned in Settings → Resources
- About **10 GB** of free disk space
- A Google account
- Telegram (optional, to use TOKYO from your phone)
- Windows users: run the commands in **Git Bash** or **WSL**

### Step 1 — Get the code

```bash
git clone https://github.com/VinsensiusF/TOKYO.git tokyo-assistant
cd tokyo-assistant
cp .env.example .env
mkdir -p secrets
```

Open `.env` and set at least:

```
WEB_PASSWORD=choose-a-strong-password   # you: everything
FAMILY_PASSWORD=another-password        # family: your schedule only (optional)
OWNER_NAME=Alex                         # how TOKYO names you to family
DEFAULT_LANG=en                         # en | id | es: starting language; switch it in the app
```

### Step 2 — Create your own Google key (one time, ~10 min)

This lets TOKYO read **your** calendar and email.

1. Go to **[console.cloud.google.com](https://console.cloud.google.com)** and create a new project (any name, e.g. `my-tokyo`).
2. **APIs & Services → Library:** enable **Google Calendar API** and **Gmail API**.
3. **Google Auth Platform → Branding:** fill in an app name (`TOKYO`) and your email.
4. **Audience:** choose **External**, then click **Publish app**.
   *Why publish?* In "Testing" mode Google logs you out every 7 days and TOKYO silently stops seeing your calendar. Personal use needs no verification.
5. **Clients → Create client → Desktop app**, then **Download JSON**.
6. Save that file as **`secrets/credentials.json`** inside the project folder.

### Step 3 — Start TOKYO

```bash
docker compose up -d --build                         # first time: ~5-10 min
docker compose exec ollama ollama pull qwen2.5:3b    # the AI brain, ~1.9 GB
```

### Step 4 — Log in with your Google account

```bash
docker compose run --rm -p 8765:8765 web python google_login.py
```

1. Open the link printed in the terminal.
2. Sign in with **your** Google account.
3. You'll see *"Google hasn't verified this app"*. That's expected, because the app is yours: click **Advanced → Go to TOKYO**.
4. Tick **both** Calendar and Gmail, then **Continue**.
5. Wait for `✅ TOKEN SAVED`, then run:

```bash
docker compose restart web bot
```

### Step 5 — Say hi 👋

Open **[http://localhost:8501](http://localhost:8501)**, enter your `WEB_PASSWORD`, and try:

- *"What do I have tomorrow?"*
- *"What should I wear today?"*
- *"Move Friday's meeting to 15:00"* or *"delete tomorrow's gym"*: TOKYO shows exactly what will change and waits for your ✅ (owner only; subscribed calendars like a campus timetable are read-only)
- 🎙️ Press the mic and ask anything in Indonesian, English or Spanish
- 🌐 Switch the language from the menu in the top-right corner

The first answer takes about a minute while the model loads into memory. After that it's much faster.

### Step 6 (optional) — Put it on your phone with Telegram

1. In Telegram, message **@BotFather**, send `/newbot`, and copy the token into `.env` as `TELEGRAM_TOKEN=...`
2. Run `docker compose up -d bot`
3. Send `/id` to your new bot. It replies with your **chat ID**.
4. Put that number in `.env` as `ALLOWED_CHAT_IDS=...`, then run `docker compose up -d bot` again. Your chat is now the **owner**.
5. **Family:** when someone else messages the bot, you get a message with **✅ Approve / ❌ Deny**. Until you approve, they see nothing. `/family` lists who has access and lets you remove them; `/activity` shows what they asked.

Now send it a voice note. 🎧

> 💡 After editing `.env`, always use `docker compose up -d <service>`. A plain `restart` doesn't reload `.env`.

### Make it yours (not in Madrid?)

TOKYO was built for a student in Madrid, so three things are set for Madrid. Change them for your city:

| What | Where |
|---|---|
| Timezone | `TZ_NAME=` in `.env` (e.g. `Asia/Jakarta`, `Europe/London`) |
| Weather location | latitude/longitude in the URL in `services/weather_svc.py` |
| Personality ("a Master's student in Madrid") | the first line of the prompt in `core/context.py` |

After editing code files, run `docker compose up -d --build web bot`.

### Turn it off or remove it

```bash
docker compose stop                 # pause TOKYO
docker compose down -v              # remove TOKYO and its downloaded models
```

To revoke TOKYO's access to your Google account at any time: **[myaccount.google.com/permissions](https://myaccount.google.com/permissions)**.

---

## 🧠 How it works

```mermaid
flowchart LR
    U[You] -->|text / voice| W[Web app]
    U -->|text / voice note| T[Telegram bot]
    W --> A[TOKYO core]
    T --> A
    A -->|voice in| STT[Whisper<br/>hears all 3 languages]
    A --> R{Router}
    R -->|email| G[Gmail<br/>read-only]
    R -->|search| S[Web search<br/>+ page reader]
    R -->|schedule| C[Google Calendar<br/>formatted by code]
    R -->|chat| L[Qwen 2.5 3B<br/>local AI]
    G --> L
    S --> L
    C --> A
    L --> A
    A -->|voice out| TTS[Piper<br/>id / en / es voices]
```

**One kitchen, two serving windows.** The web app and the Telegram bot are just windows; the cooking all happens in one shared core. Improve the kitchen once, and both windows get better.

**The life of a voice message:**
1. **Hear:** Whisper transcribes it and recognizes the language from your accent.
2. **Route:** keyword rules in 3 languages pick the path: email → web search → schedule → chat.
3. **Fetch:** Calendar, Gmail, weather or the web.
4. **Write:** code formats exact answers (schedules); the AI writes everything else, in your language.
5. **Speak:** Piper reads the reply in the matching voice.

### 🎯 The big lesson: code decides, the model writes

A small local AI is like a talented new intern: great at writing a friendly sentence, unreliable at precise bookkeeping. Every time we asked it to *choose* or *combine*, something broke:

| We asked the AI to… | What went wrong | Fix: let code decide |
|---|---|---|
| Summarize a week of classes | Mixed up times, shifted day labels by one | Code prints schedules directly |
| Understand *"minggu ini"* | Indonesian "minggu" means both *week* and *Sunday* | Code parses dates in 3 languages |
| Detect Spanish in *"¿Qué tengo el miércoles?"* | Too short for statistics | Count telltale words first (`qué`, `tengo`) |
| Notice the calendar was down | Said "no classes today" 😬 | Explicit "calendar not connected" message |
| Choose summer vs winter mass times | Blended both tables | Code drops the off-season table |
| Reconcile two websites that disagree | Stitched both together, cited the wrong one | Code keeps **one** best source |

> **If an answer must be exact, code produces it. If it must sound human, the model writes it.**

That's why schedule answers are instant (~0.1 s): the fastest, most accurate AI call is the one you don't make.

**Why Qwen 2.5 3B?** It's trained on 29+ languages including Indonesian, handles tool calling well, and fits a cheap 8 GB server. In our side-by-side test of TOKYO's AI jobs it scored 22/27 against 24/27 for the 7B, while answering about 2× faster (7 s vs 16 s on 4 cores). The 7B is better at email summaries and phishing warnings; switching is one line in `.env`.

---

## ❓ FAQ

Click a question to open it.

<details>
<summary><b>🔐 If my friend clones TOKYO, can they see or change my calendar?</b></summary>

<br>

**No.** The repository only contains code, never keys.

- Calendar access comes from a token created when **you** log in with **your** Google account.
- That token lives in your `secrets/` folder, which is never uploaded to Git.
- Your friend's TOKYO creates its own token, for **their** account only.

</details>

<details>
<summary><b>📬 Can TOKYO send, delete or change my emails?</b></summary>

<br>

**No.** Gmail access is **read-only**.

- ✅ It can read and summarize your inbox.
- ❌ It can't send, delete, archive or modify anything.
- ✍️ The only thing TOKYO ever writes is a new calendar event, and only when you ask.

</details>

<details>
<summary><b>☁️ Does anything go to the cloud?</b></summary>

<br>

**The AI itself never leaves your machine.**

| Runs on your machine | Talks to the internet |
|---|---|
| 🧠 AI model (Qwen) | 📅 Google APIs: your own calendar and email |
| 👂 Speech recognition (Whisper) | 🌦️ Open-Meteo: weather |
| 🗣️ Voice (Piper) | 💬 Telegram: only if you use it |
| | 🔎 Web search: only when you ask |

</details>

<details>
<summary><b>⏱️ How fast is it?</b></summary>

<br>

| Question type | Typical time |
|---|---|
| 📅 Schedule | Instant (~0.1 s) |
| 💬 Chat, weather, email | 15–40 s on a CPU |
| 🔎 Web search | A bit longer: it reads the pages first |
| 🚀 First answer after starting | ~1 minute (the AI is loading) |

</details>

<details>
<summary><b>🧠 Can I use a bigger, smarter model?</b></summary>

<br>

**Yes,** if you have 16 GB RAM. The 7B model is better at email summaries and phishing warnings, but about 2× slower:

1. In `.env`, set `LLM_MODEL=qwen2.5:7b`
2. Run:
   ```bash
   docker compose exec ollama ollama pull qwen2.5:7b
   docker compose up -d web bot
   ```

Schedules stay exactly the same either way, because code answers them, not the AI.

</details>

<details>
<summary><b>👥 Can several people share one TOKYO server?</b></summary>

<br>

**One owner, plus family you approve.** One installation = one person's calendar and email.

Family can ask about the owner's schedule (and the weather), but only once let in:

- **Telegram:** a stranger's first message sends the owner an **Approve / Deny** button; nothing is answered before that. Group chats are ignored. `/family` lists and removes people.
- **Activity log:** every family question (and whether it was blocked), access request, approval and web login is recorded. Read it with `/activity` on Telegram or in the owner's web sidebar. Family are told their questions are visible to the owner.
- **Web:** nobody gets in without a password. `FAMILY_PASSWORD` = schedule only; `WEB_PASSWORD` = owner.

Reading email and adding or changing events only works for the owner. This is enforced in code before the AI sees the message, and family chats have no calendar-writing tool at all.

For several people with their own calendars, each person runs their own copy (see [Getting started](#-getting-started)).

</details>

<details>
<summary><b>🌐 Is it safe to put the web app online?</b></summary>

<br>

**Yes.** TOKYO ships hardened; you only need to:

- ✅ Serve it over **HTTPS** (Caddy does this automatically on a VPS, with security headers).
- ✅ Set a **strong `WEB_PASSWORD`** (and `FAMILY_PASSWORD` only if family should use the web).

Already built in: nothing visible without a password; wrong-password limits per visitor *and* in total (a stranger can't lock you out); message limits for family; no error details or stack traces shown to visitors; containers run as a normal user, not root; the web port only listens on `localhost`; Streamlit usage statistics are off; the Telegram bot token is kept out of the logs.

⚠️ Anyone with `FAMILY_PASSWORD` can see your **schedule** (event names, times, locations), so share it only with family. Anyone with `WEB_PASSWORD` can read your email and change your calendar, so never share that one.

</details>

---

<details>
<summary><b>📁 Project structure</b></summary>

```
tokyo-assistant/
├── main.py                 # Web app (Streamlit): chat, mic, weather, agenda, map
├── bot.py                  # Telegram bot: text, voice, family approval, /family, /activity, /language
├── google_login.py         # One-time Google login (runs inside Docker)
├── config.py               # All settings, read from .env
├── core/
│   ├── assistant.py        # Shared core: routing, tools, replies, family/owner lock
│   ├── perf.py             # Timing of every answer + summaries (/perf, python -m core.perf)
│   ├── auth.py             # Web passwords (owner / family) + wrong-try lockout
│   ├── family.py           # Telegram family list (approved / pending / denied)
│   ├── edits.py            # Edit/delete events: AI proposes, owner confirms with ✅
│   ├── activity.py         # Family activity log (/activity, owner sidebar)
│   ├── brain.py            # Ollama client, tool loop, search-query rewriter
│   ├── context.py          # System prompt with live calendar + weather (5-min cache)
│   ├── dates.py            # "besok", "viernes", "this week" → actual dates
│   ├── intents.py          # Email / search / calendar-change keyword detection
│   ├── lang.py             # Language names + voice per language
│   ├── i18n.py             # Every button and message in English / Indonesian / Spanish
│   └── voice.py            # Whisper (ears) + Piper (mouth) + OGG conversion
├── services/
│   ├── calendar_svc.py     # Google login, all calendars, add/edit/delete events, formatting
│   ├── gmail_svc.py        # Recent inbox, important first, promos filtered
│   ├── search_svc.py       # Search, read pages, pick one source, season filter
│   ├── weather_svc.py      # Open-Meteo forecast
│   └── map_svc.py          # OpenStreetMap map for the web sidebar
├── scripts/download_voices.sh
├── secrets/                # YOUR token.json, credentials.json, family.json, activity.jsonl (never committed)
├── Dockerfile
├── docker-compose.yml      # ollama, web, bot, caddy (caddy only with --profile prod)
├── Caddyfile
└── .env.example
```
</details>

<details>
<summary><b>🛠 Tech stack</b></summary>

| Layer | Tool | Why |
|---|---|---|
| AI model | Ollama + `qwen2.5:3b` | Runs on CPU; swap models with one env var |
| Speech-to-text | faster-whisper `small` (int8) | Multilingual, detects language, fast on CPU |
| Text-to-speech | Piper | Local; Indonesian, English, Spanish voices |
| Language detection | Stopword vote + `langdetect` | Reliable on short questions |
| Calendar / email | Google Calendar API, Gmail API (read-only) | |
| Weather | Open-Meteo | Free, no key |
| Web search | `ddgs` (DuckDuckGo) + `trafilatura` | Free, no key; reads the actual page |
| Web UI | Streamlit | Built-in chat and microphone |
| Chat app | python-telegram-bot (long polling) | No domain or open port needed |
| HTTPS | Caddy | Automatic certificates |
| Packaging | Docker Compose | Clean machine, same setup everywhere |
</details>

<details>
<summary><b>⚙️ Configuration (.env)</b></summary>

| Variable | Default | Purpose |
|---|---|---|
| `LLM_MODEL` | `qwen2.5:3b` | AI model; `qwen2.5:7b` is smarter but needs 16 GB |
| `WHISPER_MODEL` | `small` | `base` = faster; `medium` = better with accents, ~1.5 GB |
| `DEFAULT_LANG` | `en` | Starting language (`en`, `id`, `es`); everyone can switch it in the app |
| `TELEGRAM_TOKEN` | — | From @BotFather |
| `OWNER_NAME` | `the owner` | How TOKYO names you to family |
| `ALLOWED_CHAT_IDS` | — | Comma-separated **owner** chat IDs; owners approve family with a button |
| `WEB_PASSWORD` | — | Owner password for the web app (**required**) |
| `FAMILY_PASSWORD` | — | Web password for family: schedule only. Empty = no family web access |
| `FAMILY_FILE` | `family.json` | Approved Telegram family (in `secrets/` under Docker, never committed) |
| `ACTIVITY_FILE` | `activity.jsonl` | Family activity log, newest 500–1000 entries (in `secrets/` under Docker, never committed) |
| `OLLAMA_URL` | `http://localhost:11434` | Overridden to `http://ollama:11434` in Docker |
| `TZ_NAME` | `Europe/Madrid` | Timezone for dates and schedules |

**Add a language:** add it to `LANGS` and `STOPWORDS` in `core/lang.py`, its day names in `services/calendar_svc.py`, and a Piper voice in `scripts/download_voices.sh`.
</details>

<details>
<summary><b>🌍 Deploy to a VPS (24/7 + phone access)</b></summary>

**Sizing (measured):** the 3B model uses about **2.5 GB RAM**, the whole app about 4 GB with voice.

| | Minimum (3B) | For the 7B model |
|---|---|---|
| RAM | **8 GB** + 2 GB swap | 16 GB |
| CPU | 4 vCPU | 8 vCPU |
| Disk | 30 GB | 40 GB |

x86 and ARM both work. Cheapest fit: Oracle Cloud Always Free (4 ARM cores, 24 GB, €0, but capacity is often full).

```bash
# On the VPS
git clone https://github.com/VinsensiusF/TOKYO.git tokyo-assistant
cd tokyo-assistant && mkdir -p secrets

# From your laptop: keys travel directly, never through GitHub
scp .env user@VPS_IP:~/tokyo-assistant/
scp secrets/token.json secrets/credentials.json user@VPS_IP:~/tokyo-assistant/secrets/

# On the VPS
nano Caddyfile                      # set your domain
sudo chown -R 1000:1000 secrets     # the app runs as user 1000, not root
docker compose --profile prod up -d --build
docker compose exec ollama ollama pull qwen2.5:3b
```

Add a DNS `A` record pointing your subdomain to the VPS IP; Caddy gets the HTTPS certificate automatically. HTTPS is required because browsers only allow the microphone on secure pages.

Swap safety net:

```bash
sudo fallocate -l 4G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

Update: `git pull && docker compose --profile prod up -d --build`
</details>

<details>
<summary><b>🧪 Testing</b></summary>

```bash
scripts/test.sh            # ~170 offline tests, ~30 s: no Google, no AI, no network
scripts/test.sh -m e2e     # end-to-end: real AI + real Google Calendar/Gmail + real voice
scripts/test.sh -k bot     # just the Telegram tests (any pytest option works)
```

The offline tests run inside the same Docker image as production and can never touch your Google account (they fail loudly if they try). They cover language/date understanding, the family/owner lock (including prompt-injection attempts), passwords and rate limits, the Telegram bot (strangers, approval, groups, buttons, spam), the web app (login, family vs owner, errors, confirm buttons), calendar edits, and files written by the web app and bot at the same time. They also run on GitHub for every push (`.github/workflows/tests.yml`).

The end-to-end tests create one `🧪 TOKYO e2e` event a few days ahead, have the AI move and delete it, check the result directly with Google, and always remove it again. Gmail is only read.
</details>

<details>
<summary><b>⏱️ Performance: tracking and benchmarks</b></summary>

Every answer records how long each stage took (calendar, email, web search, AI, speech) plus the AI's own speed. Only timings are stored, never what was asked.

- **Live:** owner sidebar → **⏱️ Performance**, or `/perf` on Telegram, or `docker compose exec web python -m core.perf`
- **Benchmark** (real services, read-only: nothing in your calendar changes):

```bash
scripts/benchmark.sh                          # every scenario, 3 runs
scripts/benchmark.sh --threads 8              # try another AI thread count
scripts/benchmark.sh --model qwen2.5:7b       # compare models (pull it first)
scripts/benchmark.sh --cold                   # include loading the AI from scratch
```

Results are saved in `benchmarks/` (system info, summary, every timing). Measured on an M4 Pro, 3B model: schedule answers 0 s, AI answers about 6.5 s, of which about 87% is the AI and about 63% of that is reading its instructions. Setting `OLLAMA_NUM_THREAD=8` in `.env` roughly halved AI time (3.3 s); our guess is that using all 14 cores drags in the slower efficiency cores.
</details>

<details>
<summary><b>🩺 Troubleshooting</b></summary>

| Symptom | Fix |
|---|---|
| `failed to connect to the docker API` | Open Docker Desktop / OrbStack first |
| `model "qwen2.5:3b" not found` | `docker compose exec ollama ollama pull qwen2.5:3b` |
| `token.json missing or invalid` | Run Step 4 (Google login) |
| `invalid_grant` | App still in "Testing": publish it, delete `secrets/token.json`, log in again |
| "Gmail connection failed" | Delete `secrets/token.json`, log in again, tick both boxes |
| `bot-1` keeps restarting | `TELEGRAM_TOKEN` is empty: fill it in or `docker compose stop bot` |
| `.env` change ignored | Use `docker compose up -d web bot`, not `restart` |
| AI stops mid-answer | Out of memory: give Docker more RAM or use the 3B model |
| "Search failed" | Search rate limit: wait a few minutes |
| Mic blocked on phone | The page needs HTTPS: deploy with a domain |

Logs: `docker compose logs --tail 50 web` (or `bot`, `ollama`).
</details>

<details>
<summary><b>🔒 Security model</b></summary>

- **Keys never touch Git:** `.env`, `secrets/`, `token.json`, `credentials.json` are in `.gitignore`.
- **Least privilege:** Gmail is read-only; calendar writes only happen when you ask.
- **Locked doors:** nothing is shown without a password (web) or your approval (Telegram); family can only read the schedule; email and calendar changes need `WEB_PASSWORD` or an owner chat ID; 5 wrong web passwords = 10 min lockout; the AI has no public port; the web app binds to `127.0.0.1` and is exposed only through Caddy.
- **Phishing awareness:** emails asking you to log in, verify, pay or reset a password come with a warning.
- **Revoke anytime:** [myaccount.google.com/permissions](https://myaccount.google.com/permissions).
</details>

<details>
<summary><b>⚠️ Known limitations</b></summary>

- **Speed:** 15–40 s per AI answer on CPU; schedules are instant.
- **Web answers are only as good as the web:** for one church, three listing sites published two different mass schedules. TOKYO names its source; verify important facts there.
- **Seasonal schedules** are filtered by month (Jul–Aug summer, Oct–May winter; June and September keep both).
- **"Next week"** isn't supported yet; schedules cover 7 days.
- **Whisper `small`** sometimes mishears words; `medium` is more accurate but heavier.
- **Google Tasks / Reminders** aren't read, only Calendar events.
- **One owner** per installation (family can be approved for schedule-only access).
</details>

---

## 🗺 Roadmap

- [ ] ☀️ Morning briefing at 07:00 on Telegram: classes, weather, outfit, important emails
- [ ] ⏰ Alarm 2 hours before the first class
- [ ] ⚡ Streaming replies (see text while the AI is still writing)
- [ ] ✅ Google Tasks for assignments
- [x] 📆 "Next week" ("minggu depan", "semana que viene")
- [ ] 📆 Specific dates ("12 December") and ranges
- [x] 👨‍👩‍👧 Family access: approved people can ask about your schedule
- [x] ✏️ Edit and delete events, confirmed with a button
- [ ] 👥 Multi-user: one server, separate Google login per person
- [ ] 🔎 Self-hosted SearXNG search (no rate limits)

---

<div align="center">

<sub>Built in Madrid, one bug at a time.</sub>

</div>