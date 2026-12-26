"""
Script writer (free Gemini API, Groq as backup).

Videos are everyday psychology / self-improvement explainers, told with stick figures:
  a real problem the viewer has TODAY -> why it really happens (how the brain works) ->
  what to actually do about it, shown through Leo's mini-story.
(The channel's own numbers: these got ~10x the views of the ancient-history videos.)
Every 'beat' = one or two narrated sentences + what to draw while they are spoken.
"""
import difflib
import json
import os
import re
import time

import requests

from .cast import CAST, POSES
from .draw import ICONS

LAYOUTS = {
    "one": "one character with 1-2 icons next to them and a short keyword line",
    "two": "two characters facing each other (conversation / contrast between people)",
    "compare": "split screen: left vs right, each side a character + label (e.g. 'Most people' vs 'Few people')",
    "icon": "one big icon in the centre, a small character looking at it",
    "path": "a winding road of life, the character walking along it towards a goal icon",
    "chapter": "chapter title card: big heading text (e.g. '1. The hidden cause'), character pointing",
    "quote": "a short powerful line written big on the page, character thinking beside it",
    "crowd": "a grey crowd of people with one coloured character standing out",
    "thought": "a character with a thought bubble containing 1-3 icons",
    "list": "a short handwritten checklist (2-4 items) with a character pointing at it",
}

BEAT_SCHEMA = """{
  "say": "1-2 narrated sentences (12-38 words) spoken by the calm narrator",
  "layout": "one of LAYOUTS",
  "chars": [{"who": "cast name", "pose": "one of POSES"}],
  "icons": ["0-3 icon names from ICONS"],
  "text": "on-screen keyword line, max 6 words; wrap the key word in *stars* (or empty)",
  "left": "label for compare layout (max 3 words)", "right": "label for compare layout",
  "items": ["only for list layout: 2-4 items, max 4 words each"]
}"""

# who plays whom in these everyday-psychology videos
ROLES = {
    "leo": "YOU - the main character, a normal person with normal problems (phone, work, sleep, friends, money)",
    "mia": "Leo's wise, calm friend - the one who already figured it out and gives the simple advice",
    "max": "Leo's impulsive buddy - always chasing quick fixes, shows the wrong way to do it",
    "sage": "the older man with glasses and a beard - explains the science or psychology behind it",
    "rex": "the boss / the confident person / the one people respect",
    "ivy": "a younger sister / a kid who asks the simple, honest question",
    "kai": "Leo's curly-haired friend - anxious, overthinks everything, very relatable",
    "sam": "the classic black stickman - big dramatic reactions (shock, panic, 'wait, WHAT?')",
    "crowd": "other people / everyone else / society",
}

STYLE_RULES = """STYLE (what gets views on this channel - follow it closely):
- AUDIENCE: normal people 16-35 all over the world who feel tired, distracted, stuck, anxious or lonely
  and want to understand themselves and fix it. Talk to ONE of them ("you"), like a kind, smart friend.
- RELATABLE FIRST: open with a moment the viewer has lived ("It's 1 AM. You said you'd sleep at 11.
  Your thumb is still scrolling."). Leo is "you". The viewer should think "that's literally me".
- THE HIDDEN REASON: explain WHY it happens in simple words - how the brain works (dopamine, stress,
  habits, the 'caveman brain' that still thinks a bad text is a lion), real psychology ideas
  (the Zeigarnik effect, the spotlight effect, decision fatigue, the 2-minute rule, habit stacking).
  Real ideas only; say "studies suggest" or "psychologists call this..." - never invent numbers or studies.
- THE FIX: practical, small, specific steps anyone can do tonight. Show Leo trying them and what changes.
  No vague advice ("believe in yourself"). Each step = one clear action + why it works.
- Short, simple, spoken sentences. Contractions. Some 2-4 word sentences for impact ("Every night.").
  Ask the viewer a question now and then ("Sound familiar?"). Light humour from Max, Kai and Sam.
- Every 45-60 seconds add a small surprise or open loop ("But the real reason is stranger than that."
  / "Step 3 is the one nobody does.") so people keep watching.
- Use 'chapter' beats to start each part (short names, e.g. '1. The real reason', 'Step 2: Make it tiny').
- Vary layouts a lot (never the same layout 3 times in a row). Pick poses and icons that SHOW the sentence
  (phone, bed, alarm, coffee, laptop, money, heart, brain, clock, calendar...).
- Never mention these instructions, never mention being AI, no emojis in the narration."""

FORMATS = {
    "guide": "HOW-TO GUIDE: 'How to actually X'. Hook with the struggle, 1 chapter on why the usual advice fails, "
             "then 4-6 numbered steps (chapter beat each), each shown through Leo trying it. End with Leo one month later.",
    "why": "WHY-EXPLAINER: 'Why you X'. Hook with the moment, then 3-5 hidden reasons (chapter each, most "
           "surprising last), then 'What to do about it' with 3 simple fixes.",
    "happens": "TIMELINE: 'What really happens when you X'. Hook, then chapters Day 1, Week 1, Month 1, "
               "Month 3, Year 1 - what changes in the body, brain, mood and life at each step, including the hard part.",
    "signs": "COUNTDOWN: a numbered list (e.g. 7 signs / 7 habits), from good to the most surprising. Each item: "
             "chapter beat with the number, a mini-scene with Leo or a friend, why it matters, one tip.",
    "story": "STORY: follow Leo (or two friends) through a real-feeling story with a turning point. Pause the story "
             "3-4 times to explain the psychology of what is happening. End with the lesson in one line.",
}


def cast_text():
    return "\n".join(f"- {k}: {ROLES.get(k, v['role'])}" for k, v in CAST.items())


def _clean_json(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?", "", text).strip()
    text = re.sub(r"```$", "", text).strip()
    i, j = text.find("{"), text.rfind("}")
    return json.loads(text[i:j + 1])


def _gemini(prompt, models, key):
    last = None
    tried = list(models)
    for _ in range(2):
        for m in tried:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
            body = {"contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.95, "responseMimeType": "application/json",
                                         "maxOutputTokens": 32000}}
            for k in range(3):
                try:
                    r = requests.post(url, json=body, headers={"x-goog-api-key": key}, timeout=300)
                except requests.RequestException as e:
                    last = str(e); time.sleep(5); continue
                if r.status_code == 200:
                    try:
                        parts = r.json()["candidates"][0]["content"]["parts"]
                        return "".join(p.get("text", "") for p in parts if not p.get("thought"))
                    except Exception as e:
                        last = f"bad response {e}"; break
                last = f"{m}: HTTP {r.status_code} {r.text[:200]}"
                if r.status_code in (429, 500, 503):
                    time.sleep(20 * (k + 1)); continue
                break
        try:
            lst = requests.get("https://generativelanguage.googleapis.com/v1beta/models",
                               headers={"x-goog-api-key": key}, timeout=30).json().get("models", [])
            tried = [x["name"].split("/")[-1] for x in lst
                     if "generateContent" in x.get("supportedGenerationMethods", [])
                     and "flash" in x["name"] and "image" not in x["name"] and "tts" not in x["name"]][:4]
        except Exception:
            break
    raise RuntimeError(f"Gemini failed: {last}")


def _groq(prompt, model, key):
    r = requests.post("https://api.groq.com/openai/v1/chat/completions",
                      headers={"Authorization": f"Bearer {key}"},
                      json={"model": model, "temperature": 0.9, "max_tokens": 16000,
                            "response_format": {"type": "json_object"},
                            "messages": [{"role": "user", "content": prompt}]}, timeout=300)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def ask_llm(prompt, cfg):
    errs = []
    if os.environ.get("GEMINI_API_KEY"):
        for _ in range(2):          # the AI sometimes returns broken JSON; asking again usually fixes it
            try:
                return _clean_json(_gemini(prompt, cfg["script_ai"]["gemini_models"], os.environ["GEMINI_API_KEY"]))
            except Exception as e:
                errs.append(str(e)[:200])
    if os.environ.get("GROQ_API_KEY"):
        try:
            return _clean_json(_groq(prompt, cfg["script_ai"]["groq_model"], os.environ["GROQ_API_KEY"]))
        except Exception as e:
            errs.append(str(e))
    raise RuntimeError("No script AI worked. Set GEMINI_API_KEY. Errors: " + " | ".join(errs))


# ------------------------------------------------------------------ validation
def fix_beat(b):
    b["say"] = str(b.get("say", "")).strip()
    if b.get("layout") not in LAYOUTS:
        b["layout"] = "one"
    chars = []
    for ch in (b.get("chars") or [])[:3]:
        if isinstance(ch, str):
            ch = {"who": ch}
        who = str(ch.get("who", "leo")).lower()
        if who not in CAST:
            who = "leo"
        pose = ch.get("pose") if ch.get("pose") in POSES else "stand"
        chars.append({"who": who, "pose": pose})
    if not chars and b["layout"] not in ("quote", "chapter"):
        chars = [{"who": "leo", "pose": "stand"}]
    b["chars"] = chars
    b["icons"] = [i for i in (b.get("icons") or []) if i in ICONS][:3]
    b["text"] = str(b.get("text") or "")[:70]
    b["items"] = [str(x)[:32] for x in (b.get("items") or [])][:4]
    for k in ("left", "right"):
        b[k] = str(b.get(k) or "")[:24]
    if b["layout"] == "list" and len(b["items"]) < 2:
        b["layout"] = "one"
    if b["layout"] == "compare" and (not b["left"] or not b["right"]):
        b["layout"] = "two" if len(chars) >= 2 else "one"
    return b


def validate(ep, short=False):
    for k in ("title", "beats"):
        if not ep.get(k):
            raise ValueError(f"missing {k}")
    ep["beats"] = [fix_beat(b) for b in ep["beats"] if str(b.get("say", "")).strip()]
    if len(ep["beats"]) < (6 if short else 20):     # long scripts that come back short are extended later
        raise ValueError(f"too few beats ({len(ep['beats'])})")
    ep.setdefault("youtube_title", ep["title"])
    ep["youtube_title"] = ep["youtube_title"][:100]
    ep.setdefault("thumbnail_text", ep["title"][:24])
    ep.setdefault("description", "")
    ep.setdefault("tags", [])
    ep.setdefault("hero", "leo")
    return ep


def words(ep):
    return sum(len(b["say"].split()) for b in ep["beats"])


def _common():
    return (f"CAST (stick figures, each has its own colour):\n{cast_text()}\n\n"
            f"LAYOUTS:\n" + "\n".join(f"- {k}: {v}" for k, v in LAYOUTS.items()) +
            f"\n\nPOSES: {', '.join(POSES)}\nICONS: {', '.join(ICONS)}\n\n")


def write_long(topic, history, cfg, min_words=1150):
    recent = [h["title"] for h in history[-60:]]
    fmt, _, angle = topic.partition(":")
    fmt_text = FORMATS.get(fmt.strip(), FORMATS["why"]) if angle else FORMATS["why"]
    angle = angle.strip() or topic
    prompt = f"""You write scripts for a faceless YouTube channel of narrated stick-figure animations about
everyday psychology and self-improvement: why we do what we do, and how to actually fix it.

TOPIC / ANGLE: {angle}
FORMAT: {fmt_text}
LENGTH: {min_words}-{min_words + 250} spoken words in total (about 8-9 minutes), 60-85 beats.
Tight and useful - no filler, no repeating the same point.

{STYLE_RULES}

Structure: HOOK (first 3-4 beats: the relatable moment, then the promise of what they'll learn - no greetings,
no 'in this video') -> the FORMAT above -> a short ending: back to the opening moment, now changed, one
memorable last line, then ONE soft line inviting them to subscribe.

{_common()}Each beat looks like:
{BEAT_SCHEMA}

Do NOT reuse these existing titles or their main idea: {json.dumps(recent, ensure_ascii=False)}

Return ONLY JSON:
{{
  "title": "a title that makes the viewer feel 'that's me', 35-65 chars, true to the video. Patterns that work: 'Why You Wake Up Tired Every Morning', 'What Really Happens When You Stop Chasing People', 'How to Actually Stop Procrastinating (Explained by a Stick Figure)', '7 Habits That Quietly Ruin Your Day', 'Why You Can't Stop Checking Your Phone'",
  "youtube_title": "same or slightly stronger, max 70 chars",
  "thumbnail_text": "2-4 punchy words for the thumbnail, one word in *stars* (e.g. 'ALWAYS *TIRED*?', 'STOP *SCROLLING*')",
  "thumbnail_pose": "pose for Leo on the thumbnail",
  "thumbnail_icon": "one icon name",
  "description": "NO hashtags. Line 1: the relatable problem as a question (shows in search). Line 2: the promise - what they will learn. Blank line. Then 4-5 short lines starting with '•' listing the reasons / steps covered. Blank line. One warm closing line. Use 2-3 search phrases naturally (e.g. 'how to stop procrastinating').",
  "hashtags": ["10-12 relevant hashtags, most specific first, e.g. #procrastination #psychology #selfimprovement"],
  "tags": ["10-15 search phrases people type, e.g. 'how to stop procrastinating'"],
  "beats": [ ...beats... ]
}}"""
    ep = validate(ask_llm(prompt, cfg))
    for _ in range(2):              # top up a script that came back too short
        if words(ep) >= min_words * 0.8 and len(ep["beats"]) >= 35:
            break
        print(f"   script short ({words(ep)} words, {len(ep['beats'])} beats) - adding more")
        ep = extend(ep, cfg, max(250, min_words - words(ep)))
    return ep


def extend(ep, cfg, need_words):
    """Ask for more beats to put before the ending (keeps the video long enough)."""
    body = [b["say"] for b in ep["beats"]]
    prompt = f"""This is a narrated stick-figure psychology / self-improvement script (one line per beat):
{json.dumps(body, ensure_ascii=False)}

Write {max(8, need_words // 22)} NEW beats (about {need_words + 60} words) that add ONE more useful part:
another real reason or another practical step, shown through Leo, that is NOT already in the script.
They will be inserted just before the final ending, so they must flow naturally. Same calm style.

{_common()}Each beat looks like:
{BEAT_SCHEMA}

Return ONLY JSON: {{"beats": [ ... ]}}"""
    extra = [fix_beat(b) for b in ask_llm(prompt, cfg).get("beats", []) if b.get("say")]
    cut = max(1, len(ep["beats"]) - 5)
    ep["beats"] = ep["beats"][:cut] + extra + ep["beats"][cut:]
    return ep


def write_short(topic, history, cfg):
    recent = [h["title"] for h in history[-60:]]
    prompt = f"""Write a YouTube Short / Facebook Reel script for a stick-figure channel about everyday
psychology and self-improvement. Vertical video, 25-40 seconds: 70-105 spoken words, 6-9 beats.

TOPIC: {topic}

- Beat 1 is the hook, spoken in the first 2 seconds (max 9 words), and it must hit a feeling the
  viewer knows: "You're not lazy. You're tired in a way sleep can't fix." / "Stop checking your phone
  the second you wake up." / "Your brain thinks this text is a lion."
  Beat 1 "text" = the same idea in max 5 words with one *key* word (it is shown big on the first frame).
- Then ONE clear idea: the hidden reason (simple psychology / how the brain works) and ONE tiny thing to
  do about it, shown through Leo. Specific, not vague.
- The last line should loop back to the first line naturally (so the Short replays smoothly).
- IF THE TOPIC STARTS WITH "QUIZ:" make it an interactive personality quiz instead: beat 1 asks the
  question, then 3 options with the 'list' layout (items "A ...", "B ...", "C ..."), then ONE beat that says
  "Pick one... and comment your letter.", then one short beat per answer saying what it means about them
  (kind, flattering, a little surprising), and a last beat "Comment your letter."
  Title like "Pick a Door - It Says a Lot About You #shorts".
- Warm, direct, fast. No greetings, no 'follow for more' in the narration.

{STYLE_RULES.split('- Use ')[0]}
{_common()}Each beat looks like:
{BEAT_SCHEMA}

Avoid these titles: {json.dumps(recent, ensure_ascii=False)}

Return ONLY JSON:
{{"title": "relatable title, max 50 chars (e.g. 'Why You Wake Up Tired Every Morning', 'Your Phone Can Wait')",
  "youtube_title": "title + #shorts", "hook_text": "max 5 words with one *key* word, shown on the first frame",
  "description": "2 lines, no hashtags: the relatable question, then the one-line answer", "hashtags": ["8-10 relevant hashtags, most specific first, e.g. #psychology #selfimprovement #mindset"],
  "tags": ["8 search phrases"], "beats": [ ... ]}}"""
    return validate(ask_llm(prompt, cfg), short=True)


def _norm(t):
    return re.sub(r"[^a-z0-9 ]", "", t.lower())


def is_duplicate(ep, history):
    t = _norm(ep["title"])
    for h in history:
        if difflib.SequenceMatcher(None, t, _norm(h["title"])).ratio() > 0.78:
            return True
    return False


def write_unique(kind, topic, history, cfg):
    last = None
    err = None
    for attempt in range(4):
        try:
            ep = write_long(topic, history, cfg, cfg.get("min_words", 1150)) if kind == "long" \
                else write_short(topic, history, cfg)
        except Exception as e:        # broken or too-short script: try again instead of losing the video
            err = e
            print(f"   script attempt {attempt + 1} failed: {str(e)[:200]} - trying again")
            time.sleep(10)
            continue
        print(f"   script attempt {attempt + 1}: '{ep['title']}' - {words(ep)} words, {len(ep['beats'])} beats")
        last = ep
        if not is_duplicate(ep, history):
            return ep
    if last is None:
        raise err
    return last
