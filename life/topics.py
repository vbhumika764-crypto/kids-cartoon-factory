"""
Topic angles for Human Lessons TV - everyday psychology and self-improvement, explained by a stick figure.

WHY THIS MIX (December 2026 views report):
- Our relatable "you" videos got about 10x the views of the ancient-history ones:
  Shorts "Your phone can wait" 713, "Why You Wake Up Tired Every Morning" 428, "The 10-Minute Tidy" 197;
  long "What Really Happens When You Stop Chasing People" 274.  History Shorts averaged 12 views,
  history long videos 0.
- On YouTube, the stick-figure self-help videos that get millions of views are practical and personal:
  "how to actually quit any addiction in 9 minutes (explained by a stick figure)",
  "how to actually become disciplined in 9 minutes".
So: a real problem the viewer has TODAY -> why it happens (psychology / how the brain works; the
"caveman brain" origin is used as a twist, not as the topic) -> what to actually do about it.

Each line is "FORMAT: angle". The formats rotate so the videos never feel like one template:
  guide     - "How to actually X" : clear steps, mini-story of Leo trying them
  why       - "Why you X"         : the hidden reason (brain / psychology), then the fix
  happens   - "What really happens when you X" : day 1, week 1, month 1, year 1 timeline
  signs     - "N signs / habits"  : a countdown list, each with a mini-scene
  story     - Leo's story: one person changes one thing, and what it taught him
The AI writes the title. When a bank runs out, the full list is reused (titles are still checked).
"""
import random

LONG = [
    # guide - how to actually...
    "guide: how to actually stop procrastinating",
    "guide: how to actually become disciplined when you have no motivation",
    "guide: how to actually stop overthinking at night",
    "guide: how to actually stop scrolling your phone for hours",
    "guide: how to actually wake up early without hating it",
    "guide: how to actually build confidence from zero",
    "guide: how to actually stop caring what people think",
    "guide: how to actually focus for hours (deep work for normal people)",
    "guide: how to actually fix your sleep in one week",
    "guide: how to actually make friends as an adult",
    "guide: how to actually save money when you earn very little",
    "guide: how to actually get your life back on track",
    "guide: how to actually stop being lazy",
    "guide: how to actually learn anything fast",
    "guide: how to actually stay calm when someone is rude to you",
    "guide: how to actually talk to anyone without feeling awkward",
    "guide: how to actually quit a bad habit",
    "guide: how to actually feel less anxious every day",
    "guide: how to actually be happy alone",
    "guide: how to actually stop comparing yourself to others",
    # why you...
    "why: why you procrastinate even when you really want to do it",
    "why: why you feel tired all the time even after sleeping",
    "why: why you can't stop checking your phone",
    "why: why you overthink everything",
    "why: why you lose motivation after a few days",
    "why: why you feel lonely even around people",
    "why: why you remember embarrassing moments years later",
    "why: why you crave junk food when you're stressed",
    "why: why you can't say no to people",
    "why: why you feel anxious for no reason",
    "why: why Sunday evenings make you sad",
    "why: why time feels faster as you get older",
    "why: why you work better at the last minute",
    "why: why you feel bad after scrolling social media",
    "why: why you get angry so quickly",
    "why: why you keep attracting the wrong people",
    "why: why you feel behind everyone else in life",
    "why: why you can't focus anymore",
    # what really happens when you...
    "happens: what really happens when you stop chasing people",
    "happens: what really happens when you quit social media for 30 days",
    "happens: what really happens when you wake up at 5 AM for a month",
    "happens: what really happens when you stop complaining",
    "happens: what really happens when you walk every day",
    "happens: what really happens when you spend a day completely alone",
    "happens: what really happens when you stop eating sugar",
    "happens: what really happens when you read 10 pages every day",
    "happens: what really happens when you stop explaining yourself",
    "happens: what really happens when you keep your phone out of the bedroom",
    "happens: what really happens to your brain when you don't sleep",
    "happens: what really happens when you stop trying to please everyone",
    "happens: what really happens when you go silent for a week",
    "happens: what really happens when you start saying no",
    # signs / habits countdowns
    "signs: 7 signs you are smarter than you think",
    "signs: 7 habits that quietly ruin your day",
    "signs: 6 signs you are mentally exhausted (not lazy)",
    "signs: 7 small habits of calm people",
    "signs: 7 signs someone secretly doesn't respect you",
    "signs: 6 habits that make people respect you instantly",
    "signs: 7 things emotionally strong people never do",
    "signs: 7 signs you're growing even if it doesn't feel like it",
    "signs: 6 habits of people who always have money",
    "signs: 7 morning habits that change your whole day",
    "signs: 7 psychology tricks that work on everyone",
    "signs: 6 signs you need a break from people",
    # story
    "story: the man who changed one tiny habit every week for a year",
    "story: he stopped chasing her, and this is what happened",
    "story: two friends, same job, same pay - one became rich, one stayed broke",
    "story: the boy who was afraid of everyone, and how he changed",
    "story: why the quiet person in the room usually wins",
    "story: she deleted every app for a month - what she learned",
    "story: the lazy man who became disciplined without motivation",
    "story: what your 80-year-old self would tell you today",
]

SHORT = [
    # why you... (quick reason + one fix)
    "why you wake up tired every morning",
    "why you can't stop checking your phone",
    "why you feel tired after doing nothing all day",
    "why you procrastinate on easy things",
    "why you remember cringe moments at night",
    "why you feel sad on Sunday evenings",
    "why you overthink before sleeping",
    "why you crave sugar at night",
    "why you can't focus for more than 10 minutes",
    "why you get nervous before calls",
    "why you feel lazy in winter",
    "why you check the fridge when you're bored",
    "why you feel behind everyone else",
    "why you can't say no",
    "why your mind goes blank when someone asks you a question",
    "why you feel better after cleaning your room",
    # stop doing this / do this instead
    "stop saying sorry so much - say this instead",
    "stop checking your phone first thing in the morning",
    "stop explaining yourself to everyone",
    "stop waiting for motivation",
    "stop replying instantly to every message",
    "stop trying to fix your whole life in one day",
    "stop scrolling in bed - do this instead",
    "stop comparing your chapter 1 to someone's chapter 20",
    # tiny tricks / rules
    "your phone can wait - the first hour rule",
    "the two-minute rule that kills procrastination",
    "the 10-minute tidy that resets your brain",
    "the 5-second rule to stop overthinking",
    "the one-minute reset when you feel overwhelmed",
    "the 3-breath trick to calm down instantly",
    "the 20-20-20 rule for tired eyes",
    "the pause trick that makes you sound confident",
    "the name trick that makes people like you",
    "the notebook trick for racing thoughts at night",
    "the 1% rule that changes your year",
    "the walk trick when you feel stuck",
    # psychology facts with a caveman-brain twist
    "your brain thinks a bad text is a lion attack",
    "why your brain loves bad news",
    "why you feel watched when you're alone at night",
    "why silence feels awkward",
    "why you hate hearing your own voice",
    "why being left out hurts like real pain",
    "why you can't stop eating chips once you start",
    "why you jerk awake when falling asleep",
]

QUIZ = [
    "QUIZ: pick a door - what it says about you",
    "QUIZ: what your first choice says about your personality",
    "QUIZ: which one would you save first - what it says about you",
    "QUIZ: what you see first says how you think",
    "QUIZ: pick a path - what it says about your future",
    "QUIZ: which morning are you - what it says about you",
    "QUIZ: pick a gift - what it says about what you need right now",
    "QUIZ: which friend are you in the group",
    "QUIZ: pick a light - what it says about your stress",
    "QUIZ: pick a bag for a trip - what it says about you",
    "QUIZ: which word stands out to you first",
    "QUIZ: how would you react - what it says about your confidence",
]


def pick(bank, used_titles_or_topics, n, seed=None):
    used = {u.lower() for u in used_titles_or_topics}
    free = [t for t in bank if t.lower() not in used]
    rnd = random.Random(seed)
    if len(free) < n:
        free = list(bank)
    rnd.shuffle(free)
    if bank is LONG:                                  # never two long videos of the same format on one day
        out, seen = [], set()
        for t in free:
            f = t.split(":")[0]
            if f not in seen or len(seen) >= 5:
                out.append(t); seen.add(f)
            if len(out) == n:
                break
        out += [t for t in free if t not in out][:n - len(out)]
        return out
    out = free[:n]
    if bank is SHORT and n >= 3:                      # make the last Short of the day a quiz
        quiz = [q for q in QUIZ if q.lower() not in used] or list(QUIZ)
        out[-1] = rnd.choice(quiz)
    return out
