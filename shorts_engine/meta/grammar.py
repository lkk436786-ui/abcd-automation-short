"""Title, description, hashtag and tag grammar. Every Short gets its own text."""
from __future__ import annotations

import random
import re
from dataclasses import dataclass

TITLE_PATTERNS: dict[str, list[str]] = {
    "abc": [
        "{L1} is for {w1}! Learn {letters} with {words}",
        "Can you say {w1}, {w2} and {w3}? Letter sounds {letters}",
        "Learn the letters {letters} | {words}",
        "What starts with {L1}? {w1}! ABC phonics for kids",
        "Say it loud: {words}! Alphabet sounds for toddlers",
        "{letters}: letter sounds and first words for kids",
    ],
    "quiz": [
        "Guess the word! {w1}, {w2} or {w3}? Quick kids quiz",
        "Can you name them all? {words}",
        "Quick quiz for little learners: {words}",
        "Say it with me: {words} | first words for kids",
    ],
    "count": [
        "Let's count {n}! {words} counting for toddlers",
        "Count to {n} with {words}",
        "How many can you count? {words} | numbers for kids",
        "1 to {n}: counting fun with {words}",
    ],
    "vehicles": [
        "Vroom vroom! Name these vehicles: {words}",
        "{words}: learn vehicle names for kids",
        "Can you spot the {w1}? Vehicle words for toddlers",
        "Beep beep! Say {w1}, {w2} and {w3}",
    ],
    "animals": [
        "Which animal is this? {words}",
        "Animal names for kids: {words}",
        "Can you say {w1}? Animal words for toddlers",
        "Meet the {w1}, {w2} and {w3}! Animals for kids",
    ],
    "colors": [
        "Colours and words: {words} for kids",
        "What colour is the {w1}? Look and say it!",
        "Colour time! Learn {words}",
        "Look and learn: {words} (colours for toddlers)",
    ],
}
EMOJIS = ["⭐", "🌈", "🎈", "🎵", "✨", "🧸", "🎉"]

LEARN_OPENERS = [
    "Today your little learner will meet", "Learn the words", "In this Short:", "Look, listen and repeat:", "A quick lesson on",
    "Let's explore", "Time to discover", "Come and meet", "Little learners, say hello to", "Here is a fun look at",
    "Say hi to", "Get ready to learn",
]
LEARN_CLOSERS = [
    "", "", " with clear pictures and a friendly voice.", " in under a minute.", " one step at a time.", " together.",
    " and say each one out loud!", " with bouncy music.", " the playful way.",
]
DESC_QUESTION = [
    "Which one was your favourite? Tell us in the comments!",
    "Can you say {w1} three times fast? Comment when you did!",
    "What starts with the same sound as {w1}? Tell us below!",
    "Which word was the hardest to say? Let us know!",
    "Can your family guess the next word? Comment your guess!",
    "Do you know another word that starts with {L1}? Write it below!",
    "Did you shout the answer before the countdown ended? Tell us!",
    "How many of the words could you say today? Comment your score!",
    "What should we teach next? Leave an idea below.",
    "Who is watching with you today? Say hello in the comments!",
    "Can you find {w2} somewhere in your home? Tell us where!",
    "Which picture made you smile? Comment below!",
    "Did {w3} surprise you? Share it in the comments!",
    "What sound does {w1} start with? Type it below!",
]
DESC_WORDS = [
    "Words in this video: {words_all}.",
    "You will hear: {words_all}.",
    "Today's words: {words_all}.",
    "Say these with us: {words_all}.",
    "Spot them all: {words_all}.",
    "On screen today: {words_all}.",
    "Our word list: {words_all}.",
    "Watch out for {words_all}.",
]
TRY_STEMS = ["Try this at home:", "Play along:", "Parents, you can:", "Extra practice:", "Make it a game:", "After watching:"]
TRY_ACTIVITIES = [
    "point to each picture and say the word together.", "find something in your house that starts with {L1}.",
    "clap once for each sound in {w1}.", "pause the video and let your child answer first.", "draw {w1} and say its name.",
    "whisper the word, then say it loud!", "hop like {w1} while you say it.", "line up toys and name them one by one.",
    "say {w2} in a funny voice.", "listen for the first sound in every word.",
]
EXTRA_LINES = [
    "Pause, listen, then say it back!", "Short, bright and made for little ears.", "Perfect for a quick learning break.",
    "New words every day, one Short at a time.", "Wave to the screen when you hear your favourite word!", "Great for toddlers and preschoolers.",
    "Keep practising: little voices get louder every day!", "Learning is better with a smile.",
]
HASHTAGS = [
    "#KidsLearning", "#Phonics", "#ABC", "#AlphabetSong", "#Toddlers", "#Preschool", "#LearnEnglish", "#EarlyLearning",
    "#KidsEducation", "#LearningIsFun", "#FirstWords", "#ABCforKids", "#PhonicsForKids", "#KidsShorts", "#EducationalShorts",
    "#BabyLearning", "#Kindergarten", "#HomeSchool", "#LetterSounds", "#WordsForKids", "#VocabularyForKids", "#ToddlerLearning",
    "#SayItLoud", "#KidsQuiz", "#CountingForKids", "#NumbersForKids", "#AnimalsForKids", "#VehiclesForKids", "#ColorsForKids",
    "#LearnWithMe", "#PlayAndLearn", "#KidsActivity", "#ToddlerActivities", "#PreschoolLearning", "#ReadingReadiness",
    "#SpeechPractice", "#EnglishForKids", "#SmartKids", "#LittleLearners",
]
THEME_HASHTAG = {"abc": "#ABCforKids", "quiz": "#KidsQuiz", "count": "#CountingForKids", "vehicles": "#VehiclesForKids", "animals": "#AnimalsForKids", "colors": "#ColorsForKids"}
TAG_POOL = [
    "phonics", "abc", "alphabet", "kids learning", "preschool", "kindergarten", "toddlers", "letter sounds", "learn english",
    "english for kids", "early learning", "kids education", "first words", "vocabulary for kids", "phonics for kids", "educational",
    "kids shorts", "learning videos for kids", "toddler learning", "baby learning", "words for kids", "say the word", "kids quiz",
    "learn with me", "play and learn", "home learning", "speech practice", "reading readiness", "little learners", "children",
    "abc for kids", "alphabet for kids", "learn to talk", "toddler words", "preschool learning",
]


@dataclass(frozen=True)
class MetaContext:
    theme: str
    words: list[str]
    letters: list[str]


@dataclass(frozen=True)
class Metadata:
    title: str
    description: str
    tags: list[str]
    pattern: str


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _values(ctx: MetaContext) -> dict[str, str]:
    words = [w.lower() for w in ctx.words]
    letters = [x.upper() for x in ctx.letters]
    pad = (words + words + words)[:3]
    if len(words) <= 3:
        shown = _join(words)
    else:
        shown = ", ".join(words[:3]) + " and more"
    return {
        "words": shown, "words_all": _join(words), "letters": ", ".join(letters[:4]),
        "w1": pad[0], "w2": pad[1], "w3": pad[2], "L1": letters[0] if letters else "A", "n": str(len(words)),
    }


def _trim(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return re.sub(r"[\s,;:!|(-]+\S*$", "", text[:limit]).rstrip(" ,;:|(-") or text[:limit]


def generate_metadata(ctx: MetaContext, rng: random.Random, avoid_titles: set[str] | None = None, avoid_patterns: set[str] | None = None) -> Metadata:
    """Draw a title/description/tags set. Raises ValueError if no unused title exists."""
    avoid_titles = avoid_titles or set()
    avoid_patterns = avoid_patterns or set()
    vals = _values(ctx)
    patterns = TITLE_PATTERNS.get(ctx.theme) or TITLE_PATTERNS["quiz"]
    order = [(f"{ctx.theme}:{i}", p) for i, p in enumerate(patterns)]
    rng.shuffle(order)
    title = pattern_id = ""
    for pattern_id, pattern in order:
        if pattern_id in avoid_patterns:
            continue
        candidate = pattern.format(**vals)
        if rng.random() < 0.4:
            candidate = f"{candidate} {rng.choice(EMOJIS)}"
        candidate = _trim(candidate, 100)
        if candidate not in avoid_titles:
            title = candidate
            break
    if not title:
        raise ValueError("no unused title pattern for this context")
    learn = f"{rng.choice(LEARN_OPENERS)} {vals['words']}{rng.choice(LEARN_CLOSERS) or '.'}"
    lines = [learn, rng.choice(DESC_QUESTION).format(**vals)]
    if rng.random() < 0.65:
        lines.append(rng.choice(DESC_WORDS).format(**vals))
    if rng.random() < 0.7:
        lines.append(f"{rng.choice(TRY_STEMS)} {rng.choice(TRY_ACTIVITIES).format(**vals)}")
    if rng.random() < 0.3:
        lines.insert(rng.randint(1, len(lines)), rng.choice(EXTRA_LINES))
    hashtags = ["#Shorts"]
    if ctx.theme in THEME_HASHTAG and rng.random() < 0.7:
        hashtags.append(THEME_HASHTAG[ctx.theme])
    themed = set(THEME_HASHTAG.values())
    pool = [h for h in HASHTAGS if h not in hashtags and h not in themed]
    hashtags += rng.sample(pool, rng.randint(5, 8) - len(hashtags))
    description = "\n".join(lines) + "\n\n" + " ".join(hashtags)
    tags: list[str] = ["Shorts"]
    for word in ctx.words:
        tags += [word.lower(), f"{word.lower()} for kids"]
    for letter in ctx.letters[:3]:
        tags.append(f"letter {letter.lower()}")
    tags = list(dict.fromkeys(tags))
    extra = [t for t in TAG_POOL if t not in tags]
    tags += rng.sample(extra, max(0, 15 - len(tags)))
    while len(",".join(tags)) > 480:
        tags.pop()
    return Metadata(title, description, tags, pattern_id)
