# Human Lessons TV – daily video factory

Every day this repo writes, draws, voices and posts **2 long videos (8–9 min) + 4 Shorts/Reels** for
**Human Lessons TV** – on [Facebook](https://facebook.com/HumanLessonsTV) and [YouTube](https://youtube.com/@HumanLessonsTV).
Everything runs by itself on GitHub Actions. Nothing needs to be done by hand.

## What the videos are about

**Everyday psychology and self-improvement, explained by a stick figure.**
A real problem the viewer has today → the hidden reason (how the brain works) → what to actually do about it.

- Long videos rotate 5 formats so they never feel like one template: *How to actually…* (steps),
  *Why you…* (hidden reasons), *What really happens when you…* (day 1 → year 1), countdowns
  (*7 habits that…*), and short stories about Leo.
- Shorts: one feeling-based hook in the first 2 seconds, one reason, one tiny fix. The last Short of each day
  is a personality **quiz** ("Pick a door…") to get comments.
- **Why this topic (views report, 26 Dec 2026):** the relatable "you" videos got about 10x the views of the
  ancient-history videos (Shorts: 713 / 428 / 197 views vs 12 on average for history Shorts).

## How it looks

- Hand-drawn stick figures on a white page, with handwritten captions and calm background music.
- **The cast:**
  - **Leo** (blue, always the same look): "you".
  - **Kai**: curly hair.
  - **Sam**: the classic black stickman.
  - **Sage**: the elder with glasses and a beard.
  - **Mia, Max, Rex, Ivy**: the rest of the cast. Their colours and hair change in every video.
- **Icons:** everyday ones (phone, bed, alarm, coffee, laptop, money, heart, brain…) plus extra ones (fire, tree, rain…).
- **Voice:** a natural Microsoft Edge voice (Andrew). If that voice isn't available, the Kokoro voice is used instead.
- **Thumbnails:**
  - White background with big bold words, one of them in red.
  - Leo plus 1–2 friends reacting, with a speech bubble, an arrow or an icon.
  - Each video gets a different thumbnail.

## Daily timetable (India time)

| | Facebook | YouTube (US evening = next morning in India) |
|---|---|---|
| Shorts | 17:30 · 18:30 · 20:30 · 22:30 | 05:00 · 06:30 · 07:30 · 08:30 |
| Long videos | 19:00 · 21:30 | 06:00 · 08:00 |

- The run starts at **13:00 IST** and makes everything, then each post waits for its time.
- Each run is named **HL-<number>** in the Actions tab.
- The videos stay in the run's **Artifacts** for 3 days.
- A Claude scheduled task checks both sites every night at about 22:52 IST and sends an email if anything failed.

## Shorts layout (why it looks this way)

- The **first frame already shows the full scene and the hook headline** – that frame decides whether people swipe.
- Captions are big and sit **above the bottom 21%** of the screen, where YouTube and Facebook put the title,
  channel name and buttons (captions there could not be read).

## Buttons (GitHub → Actions → choose one → *Run workflow*)

| Workflow | What it does |
|---|---|
| **Daily life-lesson videos** | The daily run. You can also run it by hand: `only` = how many items (`-1` = one Short), `no_upload` = make but don't post, `post_now`, `youtube`, `skip_facebook` |
| **Post an earlier run's videos to Facebook** | Posts the videos from an earlier run (give its run ID) to Facebook right away |
| **Post an earlier run's videos to YouTube** | Same, for YouTube. It schedules or publishes depending on the time |
| **Views report** | Views, likes and comments of every video on both sites, grouped by Short / long video and topic style |
| **Apply code patch** | Used by Claude to update the code: it applies files put in `patches/` and removes them |
| **Check both socials** | Lists what is really posted or scheduled on Facebook and YouTube and compares it with the used-topics list. Set `update` = `true` to remove topics that are on neither site, so they can be made again |

## Where things are

| File | What it controls |
|---|---|
| `config.yaml` | How many videos, posting times, voice, music volume, YouTube settings |
| `life/topics.py` | The list of topics for long videos (with their format), Shorts and quizzes |
| `life/script.py` | How the AI writes each script (hook, hidden reason, the fix, titles, descriptions) |
| `life/cast.py` | The stick-figure characters |
| `life/icons_ancient.py` | Extra icons (fire, tree, rain, globe…) |
| `life/thumbs.py` | Thumbnails |
| `main.py` | The daily run, hashtags and the description footer |
| `data/life_history.json` | Topics already used, so they are not repeated |

## Keys (GitHub → Settings → Secrets → Actions)

`GEMINI_API_KEY` (script writer) · `GROQ_API_KEY` (backup writer) · `FB_PAGE_ID` · `FB_PAGE_TOKEN` ·
`YT_CLIENT_ID` · `YT_CLIENT_SECRET` · `YT_REFRESH_TOKEN`

- Never paste keys into chats or files. Add them only as GitHub secrets.
- The Facebook key lasts about 60 days, so renew it around **mid-February**. See [SETUP.md](SETUP.md).

**First-time setup: [SETUP.md](SETUP.md)**
