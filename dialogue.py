"""What characters say about you: the player's build and fighting habits, the boss's built-in
lines (Gemini writes better ones when it can), and the merchants' chatter (always built in)."""

from collections import Counter

from data import BOSSES, COMPANIONS, ITEM_THEME, MERCHANTS, RACES
from settings import rng

# ---------- Reading the player ----------
HABITS = {  # key -> how it's described to Gemini
    "coward": "they run from fights",
    "talker": "they would rather talk or pay their way out of a fight than swing",
    "turtle": "they block constantly",
    "alchemist": "they lean heavily on potions and other items",
    "tactician": "they rely on focus and special moves",
    "brawler": "they just keep attacking",
    "steady": "they fight carefully, with no obvious habit",
}


def dominant_theme(player):
    """The theme most of the player's artifacts come from (the earliest found wins a tie), or None."""
    themes = Counter(ITEM_THEME[name] for name in player.artifacts)
    return themes.most_common(1)[0][0] if themes else None


def habit_key(player):
    """The player's most telling fighting habit, as a key of HABITS."""
    h = player.habits
    total = sum(h.values())
    if total < 5:
        return "steady"
    if h["flee"] >= 2:
        return "coward"
    share = {action: h[action] / total for action in ("talk", "bribe", "block", "use", "move", "focus", "attack")}
    if share["talk"] + share["bribe"] >= 0.15:
        return "talker"
    if share["block"] >= 0.3:
        return "turtle"
    if share["use"] >= 0.15:
        return "alchemist"
    if share["move"] + share["focus"] >= 0.25:
        return "tactician"
    if share["attack"] >= 0.6:
        return "brawler"
    return "steady"


def describe_build(player):
    """The player's equipment and powers, in a sentence or two for Gemini."""
    gear = ", ".join(f"{name} ({ITEM_THEME[name]})" for name in player.artifacts) or "no artifacts at all"
    parts = [f"Carrying {gear}."]
    if player.synergies:
        parts.append(f"Synergies: {', '.join(player.synergies)}.")
    parts.append(f"Special moves: {', '.join(player.moves()) or 'none'}.")
    theme = dominant_theme(player)
    if theme:
        parts.append(f"Their build leans on {theme}.")
    if player.speech >= 40:
        parts.append("They are unusually persuasive.")
    if player.companion:
        parts.append(f"They travel with {player.companion.name}, {COMPANIONS[player.companion.name]['title']} "
                     f"({player.companion.race}).")
    return " ".join(parts)


def describe_habits(player):
    """How the player has fought this run, in a sentence or two for Gemini."""
    h = player.habits
    total = sum(h.values())
    if not total:
        return "They have not fought anything yet."
    counts = ", ".join(f"{action} {count}" for action, count in h.most_common())
    return f"In {total} combat actions: {counts}. In short, {HABITS[habit_key(player)]}."


# ---------- Boss lines ----------
# Every event mixes a line for the player's race with one for their build, so each race and
# build combination hears something different.
RACE_JABS = {  # race -> [phase two, player low, boss low, talk fail]
    "Human": ["Humans. Always so sure you're the heroes.", "Soft skin, short life. Typical human.",
              "Beaten by a human? The shame of it.", "Humans talk and talk. It's all you're good for."],
    "Kobold (Western)": ["Put down the shiny things, little thief.", "Scales won't save you, kobold.",
                         "Robbed... by a kobold...", "I don't bargain with thieves."],
    "Kobold (Eastern)": ["Sit. Stay. Die.", "Whimpering already, furball?", "Bested by a pup...",
                         "Your yapping bores me."],
    "Orc": ["All muscle and no brains, orc.", "Big, slow, and bleeding. Orcs never learn.",
            "Felled by an orc's dumb strength...", "An orc, trying to use words? Adorable."],
    "Elf": ["Your grace won't save you here, elf.", "Elves break so beautifully.", "Undone... by an elf...",
            "Spare me the elvish poetry."],
    "Dwarf": ["Back to your mines, dwarf.", "Stubborn to the last, like every dwarf.", "Chiseled down by a dwarf...",
              "Dwarves don't talk. They grumble."],
    "Halfling": ["I almost didn't see you, halfling.", "Such a small thing to break.",
                 "Brought low by a halfling... a halfling!", "Go back to your pantry, little one."],
    "Half-Troll": ["You'll grow back, troll. I'll just have to be thorough.", "Even trolls run out of blood.",
                   "A troll's thick skull outlasted me...", "Grunting isn't talking, troll."],
    "Gnome": ["Tinker all you like, gnome.", "Your gadgets can't fix this, gnome.", "Outsmarted... by a gnome...",
              "Save your clever words, gnome."],
    "Fae": ["Your glamours don't fool me, fae.", "Fae wings tear so easily.", "Tricked... by the fae...",
            "I know better than to bargain with the fae."],
    "Catfolk": ["Here, kitty kitty.", "Let's see how many lives you have left, cat.",
                "Nine lives, and you didn't even need one...", "Purr all you like. I'm not charmed."],
    "Dogfolk": ["Bad dog. Very bad dog.", "Roll over, mutt. Play dead. Or just die.", "Brought down by a dog...",
                "Whining won't save you, hound."],
    "Lizardfolk": ["Cold blood runs slow, lizard.", "Shed your skin all you like. I'll take what's under it.",
                   "A cold-blooded thing... outlasted me...", "Hiss at me all you like."],
    "Merfolk": ["You're a long way from the sea, fish.", "Gasping already? Like a fish on the shore.",
                "Drowned... by a fish out of water...", "Sing to someone else, siren."],
    "Construct": ["I'll take you apart bolt by bolt.", "Your gears are grinding, machine.",
                  "Undone by a clockwork toy...", "Machines don't plead. Don't start now."],
    "Dragonborn": ["Smoke and scales and pride. Dragonborn.", "Your ancestors would weep, dragonborn.",
                   "Burned down by a half-dragon...", "A dragon's pride, and none of a dragon's wisdom."],
    "Revenant": ["Didn't you die already?", "Let's make it stick this time, corpse.",
                 "Killed... by something already dead...", "The dead should stay quiet."],
}
BUILD_JABS = {  # dominant theme -> [phase two, player defeated]
    "Fire": ["Your stolen embers burn you faster than they burn me.", "Your fire went out first."],
    "Water": ["All that healing water, and still you bleed.", "Washed away, like everything else."],
    "Ground": ["Hide behind your rocks. I have broken mountains.", "Your stone armor cracked like an eggshell."],
    "Nature": ["Your little garden of trinkets will wilt.", "Compost, at last."],
    "Poison": ["Venom? I was steeped in worse before you were born.", "Choke on your own poison."],
    "Tech": ["Clever gadgets. They will make fine scrap.", "Your machines can't save you now."],
    "Air": ["Dance all you like. The wind always dies down.", "The wind has stopped. So have you."],
    "Darkness": ["You hide in shadows you do not understand.", "Now the dark keeps you forever."],
    "Light": ["Your borrowed light cannot pierce everything.", "Your light goes out."],
    "Ice": ["Your frost will melt. Everything melts, eventually.", "Frozen at last. Fitting."],
    "Blood": ["You drink like a beast, and you will bleed like one.", "All that stolen blood, spilled."],
    "Arcane": ["Parlor tricks. I was casting spells before your bloodline began.", "Your spells fizzle. They always did."],
    "Storm": ["Your little sparks don't frighten me.", "The storm passes. So do you."],
    "Crystal": ["Pretty crystals. They shatter prettily too.", "Shattered, like your trinkets."],
    "Bone": ["Bones? I'll add yours to the pile.", "Another skeleton for the walls."],
    "Sand": ["Throw sand in my eyes all you like.", "Buried in the sand with all the others."],
    "Metal": ["Clanking about in borrowed iron.", "Your armor makes a fine coffin."],
    "Sound": ["All that noise, and nothing to say.", "Silence, at last."],
    "Stellar": ["You wear the sky like a stolen coat.", "The stars won't remember you."],
    "Hungering Deep": ["That hungry stone you carry is still starving.", "Swallowed whole."],
    "Mirror": ["Covered in mirrors. Look at yourself.", "Your reflection is all that's left."],
    "Chronos": ["Borrowed time runs out.", "Your time is up."],
    "Fae Court": ["Trinkets from a court that will forget you.", "The court will forget you by morning."],
    "Dungeon Heart": ["You carry pieces of the dungeon. It wants them back.", "The dungeon keeps you now."],
    None: ["You came all this way with empty hands.", "Empty hands, and now an empty life."],
}
HABIT_JABS = {
    "coward": "You ran from every fight that scared you. There is nowhere to run now.",
    "talker": "You talk far more than you fight.",
    "turtle": "You cower behind your guard every chance you get.",
    "alchemist": "How many potions does it take to make a hero?",
    "tactician": "All those clever tricks. I have seen them all.",
    "brawler": "You swing and swing and never think.",
    "steady": "Careful little steps. They will not save you.",
}
BOSS_TEMPLATES = {  # event -> lines to pick from
    "phase_two": ["{race_jab0} {build_jab0} Now see what I do when I stop holding back!",
                  "Enough games. {race_jab0} {build_jab0}"],
    "player_low": ["Look at you, {address}. {race_jab1}", "{race_jab1} Barely standing."],
    "boss_low": ["No... not to a {address}. {race_jab2}", "{race_jab2} How?"],
    "habit": ["{habit_jab} Typical {address}. Did you think I wouldn't notice?"],
    "talk_fail": ["{race_jab3} Save your breath for screaming.", "{race_jab3} I stopped listening long ago."],
    "boss_defeated": ["{last_words}"],
    "spared": ["A {address}... showing mercy? I never thought I would live to see it.",
               "You listened. In all these years, no one ever listened. Least of all a {address}."],
    "persuaded": ["Enough. You have said what no blade could. Go, {address}.",
                  "Words, from a {address}... and yet I find I have no answer. Pass."],
    "player_defeated": ["Another {address} for the dark. {build_jab1}", "{build_jab1} Rest now, {address}."],
}


def boss_lines(boss_key, player, generated=None):
    """The boss's lines for this fight: Gemini's where it wrote them, built-in ones otherwise."""
    race, build = RACE_JABS[player.race], BUILD_JABS.get(dominant_theme(player), BUILD_JABS[None])
    slots = {
        "address": RACES[player.race]["address"],
        "race_jab0": race[0], "race_jab1": race[1], "race_jab2": race[2], "race_jab3": race[3],
        "build_jab0": build[0], "build_jab1": build[1],
        "habit_jab": HABIT_JABS[habit_key(player)],
        "last_words": BOSSES[boss_key]["last_words"],
    }
    lines = {event: rng.choice(options).format(**slots) for event, options in BOSS_TEMPLATES.items()}
    lines.update(generated or {})
    return lines


# ---------- Talking monsters down, companions and travelers ----------
TALK_LINES = {  # how each race talks a monster down ({name} mid-sentence, {title} to start one)
    "Human": "You talk {name} down, one reasonable sentence at a time.",
    "Kobold (Western)": "You haggle {name} into leaving. It isn't sure what it got out of the deal.",
    "Kobold (Eastern)": "You whine and wag until {name} loses heart.",
    "Orc": "You growl and pound your chest until {name} backs off.",
    "Elf": "You speak to {name} in an old, soft tongue, and it lowers its guard.",
    "Dwarf": "You grumble a stern lecture until {name} wanders off, embarrassed.",
    "Halfling": "You offer {name} a snack and a kind word. It takes both and leaves.",
    "Half-Troll": "You roar, then smile. {title} decides it has somewhere else to be.",
    "Gnome": "You explain to {name}, at length and with diagrams, why fighting is inefficient. It leaves.",
    "Fae": "You whisper a promise to {name}. It leaves, and you'll keep the promise. Probably.",
    "Catfolk": "You stare {name} down without blinking until it slinks away.",
    "Dogfolk": "You tilt your head and whine, and {name} can't bring itself to hurt you.",
    "Lizardfolk": "You hiss low and slow, and {name} decides you're not worth it.",
    "Merfolk": "You hum a sea-song, and {name} forgets why it was angry.",
    "Construct": "STATING FACTS: YOU WILL LOSE. {title} considers the facts, and leaves.",
    "Dragonborn": "A puff of smoke and a level stare, and {name} reconsiders.",
    "Revenant": "You tell {name} what death is like. It leaves very quickly.",
}


def talk_line(player, enemy):
    """How the player's race talks `enemy` down."""
    return TALK_LINES[player.race].format(name=enemy.name, title=enemy.title)


def companion_greeting(companion_name, player):
    """What a companion says on meeting the player: kin are glad, everyone else sizes you up."""
    if COMPANIONS[companion_name]["race"] == player.race:
        return "\"One of my own people, down here! It's been a long time. Sit, sit.\""
    return f"\"A {player.race.lower()}, huh? I've traveled with stranger. Not many, but some.\""


def traveler_thanks(player):
    return f"\"I never thought I'd owe my life to a {player.race.lower()}. Thank you.\""


# ---------- Merchants ----------
MERCHANT_GREETINGS = {  # a remark about the customer's race
    "Human": "A human! Finally, someone who pays in coin instead of teeth.",
    "Kobold (Western)": "A western kobold. I'll be counting my stock after you leave, scaly friend.",
    "Kobold (Eastern)": "Well, aren't you a fluffy little thing. Mind the shelves, they wobble.",
    "Orc": "Easy, big one! Everything here is for sale, including the things you might break.",
    "Elf": "An elf, down here? You'll want to hear about my antidotes, believe me.",
    "Dwarf": "A dwarf! You'll be wanting to check my prices against your ledger. Go on, I'm honest.",
    "Halfling": "Gah! Didn't hear you come in. You lot walk like cats.",
    "Half-Troll": "Mind the ceiling, friend. And the shelves. And the door, on the way out.",
    "Gnome": "A gnome! Don't you dare reverse-engineer my potions.",
    "Fae": "A fae. Before you ask: no, I won't trade for my name, my voice, or my firstborn. Coin only.",
    "Catfolk": "A catfolk. Please don't knock anything off my counter.",
    "Dogfolk": "A dogfolk! Wipe your paws, would you? Good. Good customer.",
    "Lizardfolk": "Lizardfolk. Warm yourself by the lantern if you like. I won't tell.",
    "Merfolk": "Merfolk, on legs! You'll want something for the dry air.",
    "Construct": "A construct. Do you even need potions? Never mind, buy them anyway.",
    "Dragonborn": "A dragonborn. No fire near the scrolls, please.",
    "Revenant": "A revenant. Your coin's still good, even if you're not quite... with us.",
}
MERCHANT_BUILD = {  # a remark about the customer's gear
    "Fire": "You're smoking a bit. Literally. I'd keep a potion handy.",
    "Water": "All that water gear... you drip on my rug, you buy something.",
    "Ground": "Heavy armor! A whetstone would put some bite behind all that bulk.",
    "Nature": "Leaves in your hair and holes in your armor. A patch or two wouldn't hurt.",
    "Poison": "Careful where you put those vials. I sell antidotes, but not to myself.",
    "Tech": "Fancy machinery. Shame about your armor. I've got patches.",
    "Air": "Light on your feet. Heavy in the purse, I hope?",
    "Darkness": "You carry the dark with you. Bad for my eyes, good for business.",
    "Light": "Put that glow away, you'll scare the other customers. Ha! There are no other customers.",
    "Stellar": "Is that... starlight? Whatever you want, friend. Name your price. Well, I'll name it.",
    "Ice": "You're frosting my counter. Buy something warm, will you?",
    "Blood": "I'll take coin, not blood, thank you. Keep your hands where I can see them.",
    "Arcane": "Runes on everything. Don't enchant my scales, they're accurate as they are.",
    "Storm": "You're crackling. Don't touch the metal shelves.",
    "Crystal": "Lovely crystals. I'd buy them off you, but you'd want too much.",
    "Bone": "Is that a skull on your belt? Fine. No judgment.",
    "Sand": "You're shedding sand everywhere. Buy something to make up for it.",
    "Metal": "All that iron. You must clank all night.",
    "Sound": "Could you hum a little quieter? Thank you.",
    None: "Empty-handed? Then you'll need everything I've got.",
}


def merchant_greeting(player, merchant_race=None):
    """What a merchant says when you walk in: who they are, a word about your race (or a kin
    welcome if you share theirs), and one about your gear."""
    info = MERCHANTS.get(merchant_race)
    remark = "One of my own! Kin always pays less here." if merchant_race == player.race \
        else MERCHANT_GREETINGS[player.race]
    gear = MERCHANT_BUILD.get(dominant_theme(player), MERCHANT_BUILD[None])
    return (f"{info['opener']} " if info else "") + f'"{remark} {gear}"'


def merchant_advice(player, wares):
    """The merchant's pitch for what you need most, from `wares` (a Room.catalog()), or None."""
    def pitch(name, reason):
        return f'"{reason} The {name}, {wares[name][1]} gold."' if name in wares else None

    if player.poison_weakness > 0 and "Antidote" not in player.consumables:
        return pitch("Antidote", "With blood like yours, never go anywhere without one of these.")
    if player.bleed and "Bandage" not in player.consumables:
        return pitch("Bandage", "You're bleeding on my floor.")
    if player.health < player.max_health * 0.5 or player.self_damage_per_turn > 0:
        return pitch("Health Potion", "You look half dead, if you don't mind my saying.")
    artifact = next((name for name, (kind, _, _) in wares.items() if kind == "artifact"), None)
    if artifact and player.gold >= wares[artifact][1]:
        return pitch(artifact, "For a customer of your means, something special.")
    if player.speech < 20:
        return pitch("Phrasebook", "You'd haggle better if you could string a sentence together.")
    if player.defense < 5:
        return pitch("Armor Patch", "I can see daylight through your armor.")
    return pitch("Whetstone", "A sharper edge never hurt anyone. Well. Anyone you liked.")
