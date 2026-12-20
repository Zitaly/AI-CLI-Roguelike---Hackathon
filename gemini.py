"""Text from Gemini: floor descriptions, the boss's taunt, and the boss's lines during the fight.
Everything has built-in text as the fallback, so the game never depends on Gemini answering."""

import threading

from settings import GEMINI_TIMEOUT
from colors import dim
from data import FALLBACK_DESCRIPTIONS, RACES

MODEL = "gemini-3.1-flash-lite"
BOSS_EVENTS = {  # event -> when the boss says it, for the prompt
    "phase_two": "when it drops to half health and enters its furious second phase",
    "player_low": "when the adventurer is close to death",
    "boss_low": "when it is close to death itself",
    "habit": "when it notices the adventurer's fighting habit",
    "talk_fail": "when the adventurer tries to talk to it and it refuses to listen",
    "boss_defeated": "its last words as it dies",
    "spared": "when the adventurer, having heard its whole history, spares its life instead of killing it",
    "persuaded": "when the adventurer talks it out of fighting at all, while it is still strong, and it stands aside",
    "player_defeated": "as the adventurer falls, gloating",
}


class Request:
    """A Gemini call running in the background. Call result() to wait for it."""

    def __init__(self, fetch):
        self.value, self.error = None, None

        def run():
            try:
                self.value = fetch()
            except Exception as e:
                self.error = e

        # Daemon thread so a hung request can't stop the game from exiting
        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()

    def result(self, timeout):
        """The reply, or None (with a dim note) if it failed or took longer than `timeout` seconds."""
        self.thread.join(timeout)
        if self.thread.is_alive():
            print(dim(f"[Gemini took longer than {timeout}s]"))
        elif self.error:
            print(dim(f"[Gemini failed: {self.error}]"))
        else:
            return self.value
        return None


def ask_json(prompt, fields):
    """One Gemini request whose reply is a JSON object of `fields` (name -> type)."""
    import json

    from google import genai
    from google.genai import types
    from pydantic import create_model

    schema = create_model("Reply", **{name: (kind, ...) for name, kind in fields.items()})
    client = genai.Client()  # reads GEMINI_API_KEY from the environment
    response = client.models.generate_content(
        model=MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=schema,
            thinking_config=types.ThinkingConfig(thinking_level="low"),  # less thinking = faster reply
        ),
    )
    data = json.loads(response.text)
    return data if isinstance(data, dict) else {}


def clean(text):
    """A usable line of text, or None."""
    return text.strip() if isinstance(text, str) and text.strip() else None


def describe_dungeon(themes, boss_name, race):
    """Get a description for each floor and the boss's taunt. Anything Gemini doesn't cover
    (failure, timeout, or a short/garbled reply) comes back as None or gets the canned text."""
    floor_list = "\n".join(f"Floor {i}: {theme}" for i, theme in enumerate(themes, start=1))
    boss = boss_name or "the final boss"
    prompt = (
        "You are writing text for a fantasy mystery dungeon game. "
        f"The adventurer is {RACES[race]['prompt']}.\n"
        "For each floor below, write 2-3 vivid sentences describing its appearance, in second person, "
        "matching its theme. Where it fits naturally, reflect how the adventurer's race experiences it "
        f"(their size, senses or build). The last floor holds {boss}.\n"
        f"{floor_list}\n"
        f"Also write one short taunt (1-2 sentences) that {boss} says when the adventurer arrives, "
        "teasing them about their race.\n"
        "Return JSON with 'floors' (one description per floor, in the same order) and 'taunt'."
    )
    data = Request(lambda: ask_json(prompt, {"floors": list[str], "taunt": str})).result(GEMINI_TIMEOUT) or {}
    texts = data.get("floors") if isinstance(data.get("floors"), list) else []
    descriptions = [(clean(texts[i]) if i < len(texts) else None) or FALLBACK_DESCRIPTIONS[theme]
                    for i, theme in enumerate(themes)]
    return descriptions, clean(data.get("taunt"))


def request_boss_lines(boss, race, build, habits):
    """Start writing the boss's in-fight lines in the background. `boss` is its BOSSES entry;
    `build` and `habits` describe the adventurer. Returns a Request; pass it to collect_boss_lines()."""
    events = "\n".join(f"- {event}: {when}" for event, when in BOSS_EVENTS.items())
    story = " ".join(boss["story"])
    prompt = (
        f"You are writing dialogue for {boss['name']}, the final boss of a fantasy dungeon game.\n"
        f"Its appearance: {boss['intro']}\nIts secret history, in its own words: {story}\n"
        f"The adventurer fighting it is {RACES[race]['prompt']}.\n"
        f"Their equipment and powers: {build}\nHow they have fought so far: {habits}\n"
        "Write one line (1-2 short sentences, spoken by the boss, no quotation marks) for each moment below. "
        "Make each line specific: mock or remark on the adventurer's race, their equipment, or their "
        "fighting habits, and let the boss's history color its voice without retelling it.\n"
        f"{events}\nReturn JSON with one field per moment, named exactly as above."
    )
    return Request(lambda: ask_json(prompt, {event: str for event in BOSS_EVENTS}))


def collect_boss_lines(request, timeout):
    """The finished lines from request_boss_lines(): event -> line, leaving out anything unusable."""
    data = (request.result(timeout) if request else None) or {}
    return {event: clean(data.get(event)) for event in BOSS_EVENTS if clean(data.get(event))}
