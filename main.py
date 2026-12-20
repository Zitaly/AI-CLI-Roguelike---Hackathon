import argparse

from colors import blue, bold, cyan, dim, green, magenta, red, set_color, yellow
import progress
from combat import (
    Boss, Player, active, bribe_cost, fight_round, loot_enemy, pick_target, revival_messages, suggest_action,
    synergy_messages, talk_chance,
)
from data import (
    ATTUNEMENTS, BOSSES, COMPANIONS, CONSUMABLES, IDENTITIES, LEGENDARIES, MERCHANTS, MOVES, RACES, SYNERGIES,
    item_info,
)
from dialogue import boss_lines, describe_build, describe_habits, merchant_advice, merchant_greeting
from dungeon import STATIC_THEMES, Dungeon, format_stats, secret_unlocks
from gemini import collect_boss_lines, request_boss_lines
from settings import (
    AUTO_STOP_HEALTH, BOSS_LINES_WAIT, CODE_LENGTH, MIRROR_SHARDS, QUIET_SEARCHES, SECRET_THEMES, STELLAR, rng,
)

SECRET_DOORS = {  # how each secret floor's door appears before the last stairs
    "Hungering Deep": "Beside the stairs, a tunnel slopes down. It isn't carved. It's chewed.",
    "Mirror": "Your mirror shards hum together, and a doorway of glass shimmers into being.",
    "Chronos": "A door appears that you're sure wasn't there a moment ago. It was. It will be.",
    "Fae Court": "Music drifts from a gap in the wall that's just wide enough for one, if they're invited.",
    "Dungeon Heart": "The walls are beating. Behind them, very deep down, something has been waiting for you.",
}

DIRECTIONS = {"n": "north", "s": "south", "e": "east", "w": "west",
              "north": "north", "south": "south", "east": "east", "west": "west"}
# Shortcuts: what you type -> the command it stands for
EXPLORE_ALIASES = {"i": "inspect", "search": "inspect", "m": "map", "d": "descend", "p": "pray", "u": "use",
                   "c": "stats", "stat": "stats", "?": "help", "h": "help", "q": "quit", "move": "go", "walk": "go",
                   "upgrade": "temper", "talk": "chat", "l": "look"}
FIGHT_ALIASES = {"a": "attack", "b": "block", "f": "focus", "u": "use", "t": "talk", "r": "flee", "run": "flee",
                 "h": "hint", "c": "stats", "stat": "stats", "?": "help", "tg": "target"}

EXPLORE_HELP = """\
Exploring:
  inspect (i)        search the room (each search makes noise; too much draws monsters)
  go <dir> / n s e w move to another room
  map (m)            show the map with its key
  descend (d)        take the stairs, in the exit room
  pray (p)           rest at a shrine, once
  look (l)           deal with this room's event again (! on the map), if you walked away from it
  shop / buy <item>  trade with a merchant (consumables, upgrades, and an artifact)
  temper <artifact>  pay a merchant to upgrade an artifact (twice at most)
  chat               hear the next chapter of your companion's story (one per floor)
  use (u) <item>     use a consumable
  stats (c)          your stats, artifacts, moves, items and companion
  quit (q)           give up the run
Names can be shortened: 'use pot' drinks a Health Potion."""
FIGHT_HELP = """\
Fighting:
  attack (a)    hit your target
  block (b)     cut the next hit to a quarter; blocking a charge focuses you (a feint goes right past it)
  focus (f)     skip your attack to make the next one hit twice as hard
  <move name>   use a special move from your race or a synergy (see 'stats')
  use (u) <item> use a consumable
  talk (t)      talk a monster down with your speech (it may tell you a rumor about the final
                guardian), or draw out a boss's story. Once you know a boss's whole story,
                keep talking to persuade it to stand aside (3 successes, at any health),
                or beat it below 30% health and talk to spare it.
  bribe         pay a minor monster to leave
  target (tg) <n> pick which enemy to fight, when there are several
  flee (r)      run back the way you came (it gets one swing at you)
  hint (h)      ask the advisor what to do
  auto          let the advisor fight until it ends or you get hurt
  stats (c)     your stats, plus what the enemy has learned about you
Enemies plan ahead and learn your habits. A wind-up ("gathers its strength") is usually a
charged attack worth blocking, and blocking one sets up a focused counter... unless it's a
feint, which strikes past a block. Your companion fights on their own."""


def parse_args():
    parser = argparse.ArgumentParser(description="Mystery Dungeon: a CLI dungeon crawler.")
    parser.add_argument("--seed", type=int,
                        help="replay the same dungeon every time (for testing; add --offline for an exact replay)")
    parser.add_argument("--offline", action="store_true",
                        help="skip Gemini and use the built-in descriptions and lines")
    parser.add_argument("--no-color", action="store_true",
                        help="plain text output (setting the NO_COLOR environment variable does the same)")
    parser.add_argument("--difficulty", choices=["normal", "hard"],
                        help="hard: more elite monsters, and the final boss plans with Monte Carlo tree search "
                             "instead of expectimax (asked at the start if not given)")
    return parser.parse_args()


def match_name(words, names):
    """The name the typed words point to, ignoring case: an exact match, else the only name
    starting with them, else the only one containing them. None if nothing or several fit."""
    text = " ".join(words).lower()
    if not text:
        return None
    names = list(names)
    for fits in (lambda n: n.lower() == text, lambda n: n.lower().startswith(text), lambda n: text in n.lower()):
        found = [n for n in names if fits(n)]
        if found:
            return found[0] if len(found) == 1 else None
    return None


def read_command(prompt, aliases):
    """Ask for a command. Returns (command, the words after it), with shortcuts expanded."""
    words = input(prompt).strip().lower().split()
    if not words:
        return None, []
    return aliases.get(words[0], words[0]), words[1:]


def ask_choice(prompt, options):
    """Ask the player to pick one of `options` (for events). Enter means the last option."""
    print(yellow(prompt))
    while True:
        text = input(f"[{', '.join(options)}] > ").strip()
        if not text:
            return options[-1]
        choice = match_name(text.split(), options)
        if choice:
            return choice
        print("Pick one of the options.")


def pick_item(player, words):
    """The consumable the typed words name, or None (after explaining)."""
    name = match_name(words, player.consumables)
    if not name:
        print(f"Usage: use <item>. You have: {', '.join(player.consumables) or 'nothing'}.")
    return name


def show(msgs):
    for msg in msgs:
        print(msg)


def choose_race():
    names = list(RACES)
    print(bold("\nChoose your race:"))
    for i, name in enumerate(names, start=1):
        print(f"  {i}. {bold(name)} - {RACES[name]['description']}")
    while True:
        choice = input(f"[1-{len(names)} or a name, Enter for Human] > ").strip()
        if not choice:
            return "Human"
        if choice.isdigit() and 1 <= int(choice) <= len(names):
            return names[int(choice) - 1]
        race = match_name(choice.split(), names)
        if race:
            return race
        print("Pick a number or a name from the list (for kobolds, say 'western' or 'eastern').")


def choose_difficulty():
    print(bold("\nChoose your difficulty:"))
    print("  1. Normal - the boss plans ahead with expectimax search.")
    print("  2. Hard - more elite monsters, and the boss plans with Monte Carlo tree search: it simulates")
    print("     hundreds of futures with the real rules, and punishes predictable habits.")
    while True:
        choice = input("[1-2, Enter for Normal] > ").strip().lower()
        if choice in ("", "1", "n", "normal"):
            return "normal"
        if choice in ("2", "h", "hard"):
            return "hard"
        print("Pick 1 or 2.")


def show_stats(player):
    print(f"\n{bold(player.race)} | HP {player.health}/{player.max_health} | ATK {max(1, player.attack)} | "
          f"DEF {max(0, player.defense)} | Speech {player.speech} | Gold {player.gold}")
    extras = {
        "Ward": player.shield,
        "Heal/turn": player.heal_per_turn,
        "Burn/turn": max(0, player.self_damage_per_turn),
        "Armor break": player.enemy_defense_down,
        "Poison/hit": player.poison_per_hit,
        "Dodge %": player.dodge,
        "Blind %": player.blind_chance,
        "Bleed/hit": player.bleed_per_hit,
        "Sap/hit": player.sap,
        "Freeze %": player.freeze_chance,
        "Stun % (resonance)": player.resonance,
        "Chain %": player.chain,
        "Reflect %": player.reflect,
        "Ironclad %": player.ironclad,
        "Turret": player.turret,
        "Aegis": player.aegis,
        "Revives": player.revives,
        "Companion +%": player.companion_power,
        "Tempering -%": player.artisan,
        "Crit %": player.crit_chance,
        "Lifesteal %": player.lifesteal,
        "Thorns": player.thorns,
        "Riposte % of ATK": player.riposte,
        "Berserk %": player.berserk,
        "Pierce": player.pierce,
        "Haste": player.haste,
        "Focus x": f"{player.focus_amount():g}" if player.focus_power else 0,
        "Consumables +%": player.consumable_power,
        "Quiet": player.quiet,
        "Trap sense %": player.trap_sense,
        "Loot bonus %": player.loot_bonus,
        "Poison weakness %": player.poison_weakness,
        "Discount %": player.discount(),
        "Starfall % of ATK": player.starfall,
        "Supernova % of ATK": player.supernova,
        "Orbit reflect %": player.orbit,
        "Constellation %/theme": player.constellation,
        "Gravity": player.gravity,
    }
    line = " | ".join(f"{k} {v}" for k, v in extras.items() if v)
    if line:
        print(line)
    if player.rot:
        print(magenta("Rot: you heal half the poison on your enemies each turn."))
    if player.mechanical:
        print(magenta("Mechanical: immune to poison, bleeding and blindness; potions only half work."))
    if player.sandblind:
        print(magenta("Sandblind: your own sand blinds you for the first swing of every fight."))
    print(dim(f"Home floor: {player.affinity} (+hits, no hazards). Bane floor: {player.bane} (-hits, more hazards)."))
    if player.attuned:
        print(magenta("Attuned: " + ", ".join(f"{t} ({ATTUNEMENTS[t]['description']})" for t in player.attuned)))
    if player.wildcard:
        print(magenta("Wildcard: your Stellar artifacts stand in for one missing theme in each synergy."))
    if player.artifacts:
        print("Artifacts:")
        for name, item in player.artifacts.items():
            level = player.artifact_levels[name]
            label = magenta(bold(name)) if name in LEGENDARIES else cyan(name)
            print(f"  {label}{f' +{level}' if level else ''} - {item['description']} - {format_stats(item['stats'])}")
    else:
        print("Artifacts: none")
    for name in player.synergies:
        print(f"Synergy: {magenta(name)} - {SYNERGIES[name]['description']}")
    for name in player.moves():
        cooldown = max(1, MOVES[name]["cooldown"] - player.haste) if MOVES[name]["cooldown"] else 0
        timing = f"every {cooldown + 1} rounds" if cooldown else "once per fight"
        print(f"Move: {yellow(name)} ({timing}) - {MOVES[name]['description']}")
    if player.consumables:
        print("Items: " + ", ".join(f"{cyan(name)} x{count}" for name, count in player.consumables.items()))
    if player.upgrades:
        print("Upgrades: " + ", ".join(f"{name} x{count}" for name, count in player.upgrades.items()))
    comp = player.companion
    if comp:
        state = f"{comp.health}/{comp.max_health} HP" if comp.is_alive() else "knocked out"
        bond = "bonded" if comp.bonded else f"story {comp.chapter}/{len(comp.story)}"
        print(f"Companion: {cyan(comp.name)} ({comp.race}) - {state}, ATK {comp.attack}, {bond}. "
              f"{COMPANIONS[comp.name]['ability_text']}")
    if player.code_words:
        words = [player.code_words.get(i, "?????") for i in range(CODE_LENGTH)]
        print(blue("Star code: " + " ".join(words)))


# ---------- Merchants ----------
def show_shop(player, room):
    wares = room.catalog(player)
    discount = f" Your silver tongue gets you {player.discount()}% off." if player.discount() else ""
    info = MERCHANTS[room.merchant] if room.merchant else None
    who = f"{info['name']} the {room.merchant.lower()}" if info else "The merchant"
    print(yellow(f"\n{who} spreads out their wares. You have {player.gold} gold.{discount}"))
    if info:
        kin = " Kin pays 10% less on top." if room.merchant == player.race else ""
        print(dim(f"{info['pitch']} (20% off){kin}"))
    for kind, title in (("consumable", "Supplies"), ("upgrade", "Upgrades (permanent)"), ("artifact", "Rare find")):
        rows = [(name, price, desc) for name, (k, price, desc) in wares.items() if k == kind]
        if rows:
            print(bold(f" {title}:"))
            for name, price, desc in rows:
                print(f"  {cyan(name)} - {price} gold - {desc}")
    temperable = [name for name in player.artifacts if player.can_upgrade(name)]
    if temperable:
        print(bold(" Tempering (upgrade an artifact):"))
        for name in temperable:
            print(f"  {cyan(name)} +{player.artifact_levels[name] + 1} - {room.temper_price(player, name)} gold")
    advice = merchant_advice(player, wares)
    if advice:
        print(yellow(advice))
    print("Type 'buy <item>' or 'temper <artifact>'.")


def buy(player, room, words):
    name = match_name(words, room.catalog(player))
    if not name:
        print("Usage: buy <item>. Type 'shop' to see what's for sale.")
        return
    _, message, unlocked = room.sell(player, name)
    print(message)
    show(synergy_messages(unlocked))


def temper(player, room, words):
    name = match_name(words, player.artifacts)
    if not name:
        print(f"Usage: temper <artifact>. You carry: {', '.join(player.artifacts) or 'nothing'}.")
        return
    print(room.temper(player, name)[1])


# ---------- Fights ----------
def status_tags(fighter):
    tags = []
    if fighter.poison:
        tags.append(magenta(f"poisoned {fighter.poison}/turn"))
    if fighter.bleed:
        tags.append(red(f"bleeding {fighter.bleed}/turn"))
    if fighter.blinded:
        tags.append(blue("blinded"))
    if fighter.stunned:
        tags.append(blue("frozen" if "frozen" in fighter.stun_reason or not fighter.stun_reason else "stunned"))
    if fighter.grounded:
        tags.append(blue("pinned"))
    if fighter.shield:
        tags.append(cyan(f"ward {fighter.shield}"))
    if fighter.starfall_timer:
        tags.append(yellow(f"star falls in {fighter.starfall_timer}"))
    if getattr(fighter, "focus", 1) > 1:
        tags.append(cyan("focused"))
    if fighter.guarding:
        tags.append(cyan("guarding"))
    if fighter.charging:
        tags.append(yellow("winding up"))
    if getattr(fighter, "is_elite", False):
        tags.append(red("elite"))
    return f" [{', '.join(tags)}]" if tags else ""


def fight_options(player, enemy, foes, can_flee):
    options = ["attack", "block", "focus"]
    for move in player.moves():
        wait = player.cooldowns.get(move, 0)
        options.append(yellow(move) if player.move_ready(move) else dim(f"{move} ({wait or 'used'})"))
    if player.consumables:
        options.append("use <item>")
    if enemy.is_boss and enemy.can_be_spared():
        options.append(green("talk (spare it)"))
    elif enemy.is_boss and enemy.chapter >= len(enemy.story):
        options.append(f"talk {talk_chance(player, enemy)}% (persuade, {enemy.resolve} to go)")
    else:
        options.append(f"talk {talk_chance(player, enemy)}%")
    if not enemy.is_boss:
        options.append(f"bribe {bribe_cost(player, enemy)}g")
    if sum(active(f) for f in foes) > 1:
        options.append("target <n>")
    if can_flee:
        options.append("flee")
    return options + ["hint", "auto", "?"]


def action_label(action, arg):
    return {"move": arg, "use": f"use {arg}"}.get(action, action)


def to_action(player, command, words):
    """Turn a typed fight command into (action, arg), or None (after explaining)."""
    if command in ("attack", "block", "focus", "talk", "bribe", "flee"):
        return command, None
    if command == "use":
        item = pick_item(player, words)
        return ("use", item) if item else None
    move = match_name([command] + words, player.moves())
    if move:
        return "move", move
    print("Unknown command. Type ? for help.")
    return None


def choose_target(foes, words):
    """The enemy the player names by number or name, or None (after explaining)."""
    standing = [f for f in foes if active(f)]
    text = " ".join(words)
    if text.isdigit() and 1 <= int(text) <= len(foes) and active(foes[int(text) - 1]):
        return foes[int(text) - 1]
    target = match_name(words, [f.name for f in standing])
    if target:
        return next(f for f in standing if f.name == target)
    print("Usage: target <number or name>.")
    return None


def play_round(player, enemy, action, arg, foes):
    msgs, outcome = fight_round(player, enemy, action, arg, foes)
    show(msgs)
    return outcome


def auto_fight(player, foes):
    """Let the advisor fight until the fight ends or you get hurt (or 60 rounds pass).
    Returns the outcome, or None."""
    for _ in range(60):
        if player.health < player.max_health * AUTO_STOP_HEALTH / 100:
            print(dim("[auto] You're badly hurt. Handing control back to you."))
            return None
        target = pick_target(foes)
        action, arg, _ = suggest_action(player, target, foes)
        print(dim(f"\n[auto] {action_label(action, arg)}" + (f" -> {target.name}" if len(foes) > 1 else "")))
        outcome = play_round(player, target, action, arg, foes)
        if outcome not in (None, "invalid"):
            return outcome
    print(dim("[auto] This is taking a while. Handing control back to you."))
    return None


def print_status(player, foes, target):
    comp = player.companion
    ally = ""
    if comp:
        ally = f" | {comp.name}: {comp.health}/{comp.max_health}{status_tags(comp)}" if comp.is_alive() \
            else f" | {comp.name}: knocked out"
    print(f"\nYou: {player.health}/{player.max_health} HP{status_tags(player)}{ally}")
    for i, foe in enumerate(foes, start=1):
        if active(foe):
            marker = ">" if foe is target and len(foes) > 1 else " "
            number = f"{i}. " if len(foes) > 1 else ""
            print(f" {marker}{number}{foe.title}: {foe.health}/{foe.max_health} HP{status_tags(foe)}")


def run_fight(player, foes, can_flee):
    target = foes[0]
    while True:
        if not active(target):
            target = next(f for f in foes if active(f))
        print_status(player, foes, target)
        command, words = read_command(f"[{', '.join(fight_options(player, target, foes, can_flee))}] > ",
                                      FIGHT_ALIASES)
        if not command:
            continue
        if command == "help":
            print(FIGHT_HELP)
        elif command == "stats":
            show_stats(player)
            print(dim(f"{target.title} expects you to block {target.block_chance(True):.0%} of its wind-ups "
                      f"and {target.block_chance(False):.0%} of other turns."))
        elif command == "target":
            target = choose_target(foes, words) or target
        elif command == "hint":
            action, arg, reason = suggest_action(player, target, foes)
            print(cyan(f"Advisor: {bold(action_label(action, arg))}. {reason}"))
        elif command == "auto":
            outcome = auto_fight(player, foes)
            if outcome:
                return outcome
        elif command == "flee" and not can_flee:
            print("There's no running from this fight.")
        else:
            chosen = to_action(player, command, words)
            if chosen:
                outcome = play_round(player, target, *chosen, foes)
                if outcome not in (None, "invalid"):
                    return outcome


def fight(player, foes, header, taunt=None, can_flee=False):
    """Run a fight against `foes` until it ends.
    Returns "won", "lost", "fled", "pacified", "bribed", "spared" or "persuaded"."""
    print(bold(f"\n=== {header} ==="))
    for intro in dict.fromkeys(f.intro for f in foes):
        print(intro)
    if taunt:
        print(red(f'{foes[0].title}: "{taunt}"'))
    player.start_fight()
    try:
        return run_fight(player, foes, can_flee)
    finally:
        player.end_fight()


def fight_header(foes):
    return " and ".join(f.title if i == 0 else f.name for i, f in enumerate(foes)) + \
        (" attack!" if len(foes) > 1 else " attacks!")


def finish_minor_fight(player, dungeon, floor, foes):
    """The aftermath of a fight with minor enemies that the player survived: loot from the dead,
    and a rumor (or directions) from any that were talked down."""
    for foe in foes:
        if not foe.is_alive():
            show(loot_enemy(player, foe))
        elif foe.departed == "pacified" and not player.heard_rumor:
            player.heard_rumor = True
            print(cyan(f'Before it goes, it leans in close. "{BOSSES[dungeon.boss_key]["rumor"]}"'))
            print(dim("Knowing this, you'll find the final guardian easier to talk to."))
        elif foe.departed == "pacified":
            floor.exit_known = True
            print(cyan("On its way out, it mutters where the stairs are. (Marked E on your map.)"))


def fight_through(player, dungeon, floor, foes, header, can_flee):
    """Fight minor enemies and deal with the aftermath. Returns the outcome."""
    outcome = fight(player, foes, header, can_flee=can_flee)
    if outcome != "lost":
        finish_minor_fight(player, dungeon, floor, foes)
    return outcome


# ---------- Exploring ----------
def run_event(player, dungeon, floor, room):
    """Play out an event room. Returns False if the player dies."""
    msgs, enemy = room.resolve_event(player, floor, ask_choice)
    show(msgs)
    if enemy:
        return fight_through(player, dungeon, floor, [enemy], f"{enemy.title} attacks!", can_flee=False) != "lost"
    return player.is_alive()


def enter_room(player, dungeon, floor, room):
    """Everything that happens on walking into a room. Returns "ok", "fled" or "dead"."""
    if not room.visited:
        show(floor.hazard(player, "enter"))
    room.visited = True
    show(room.spring_trap(player, floor.theme))
    show(revival_messages(player))
    if not player.is_alive():
        return "dead"
    if room.enemies:
        outcome = fight_through(player, dungeon, floor, room.enemies, fight_header(room.enemies), can_flee=True)
        if outcome == "lost":
            return "dead"
        room.enemies = [f for f in room.enemies if active(f)]
        if outcome == "fled":
            return "fled"
        room.enemies = []
    if room.kind == "shrine" and not room.used:
        print(green("A small shrine glows softly in the corner. Type 'pray' to rest here (once)."))
    elif room.kind == "merchant":
        if room.used:
            print(yellow("The merchant looks up. \"Back again? Have a look.\" Type 'shop' to see their wares."))
        else:
            room.used = True
            print(yellow(merchant_greeting(player, room.merchant)))
            print(yellow("Type 'shop' to see their wares."))
    elif room.kind == "event" and not room.used and not run_event(player, dungeon, floor, room):
        return "dead"
    return "ok"


def handle_finds(player, floor, finds):
    if not finds:
        print("You find nothing of use.")
    for kind, found in finds:
        if kind == "artifact":
            item = item_info(found)
            label = magenta(bold(f"the legendary {found}")) if found in LEGENDARIES else f"the {cyan(found)}"
            print(f"You found {label}! {item['description']} ({format_stats(item['stats'])})")
            show(synergy_messages(player.add_artifact(found, item)))
        elif kind == "consumable":
            player.add_consumable(found)
            print(f"You picked up: {cyan(found)}. {CONSUMABLES[found]['description']}")
        elif kind == "gold":
            player.gold += found
            print(yellow(f"You find {found} gold. ({player.gold} total)"))
        elif kind == "shard":
            player.shards += 1
            print(blue(f"Something glints in the dust: a shard of mirror that shows a room you aren't in. "
                       f"({player.shards}/{MIRROR_SHARDS} mirror shards)"))
        else:
            position, word = found
            player.code_words[position] = word
            print(blue(f"A constellation is scratched into the wall, one star circled. Beneath it: "
                       f"word {position + 1} of {CODE_LENGTH}: {bold(word)}"))


def search(player, dungeon, floor, room):
    """The inspect command. Returns False if the player dies."""
    if room.turncount <= 0:
        print("There's nothing to search here." if room.isbossroom
              else "You've searched this room thoroughly. Try another room.")
        return True
    handle_finds(player, floor, room.inspect(floor.theme, player.artifacts, player.loot_bonus))
    show(floor.hazard(player, "search"))
    effects = player.end_of_turn()
    if effects:
        print(f"You {effects}.")
    show(revival_messages(player))
    if not player.is_alive():
        print(red("You collapse from your wounds."))
        return False
    warning, ambusher = floor.make_noise(player.quiet)
    if warning:
        print(warning)
    if ambusher:
        if fight_through(player, dungeon, floor, [ambusher], f"{ambusher.title} ambushes you!", can_flee=False) == "lost":
            return False
    return True


def explore_floor(player, dungeon, number):
    """Explore floor `number` (counting from 1) until the player descends.
    Returns False if the player dies or quits."""
    floor, total = dungeon.floors[number - 1], len(dungeon.floors)
    header = f"\n=== Floor {number}/{total}: {floor.theme} ==="
    print(magenta(bold(header)) if floor.theme in STATIC_THEMES else bold(header))
    print(floor.description)
    if floor.theme in IDENTITIES:
        first, second = IDENTITIES[floor.theme]
        print(dim(f"{floor.theme} artifacts are built around {first}, or {second}."))
    if floor.theme == player.affinity:
        print(green("This feels like home. You hit harder here, and the floor's dangers don't touch you."))
    elif floor.theme == player.bane:
        print(red("Everything about this place sets your teeth on edge. You hit softer, and its dangers find you."))
    for move in player.enter_floor(floor.theme, number - 1):
        if MOVES[move]["source"] == player.race:
            print(yellow(f"Down here you've learned something new. New move: {move} - {MOVES[move]['description']}"))
    if player.companion and number > 1:
        show(player.companion.new_floor())
        if player.companion.chapter_ready:
            print(dim(f"{player.companion.name} looks like they have something to say. (chat)"))
    room = floor.start
    print(floor.render_map(room, legend=True))

    while True:
        label = "Boss room" if room.isbossroom else f"Searches left: {room.turncount}"
        print(f"\n{label} | Exits: {', '.join(room.neighbors)} | HP {player.health}/{player.max_health} | "
              f"Gold {player.gold} | {floor.noise_meter(player.quiet)}")
        if room.isbossroom:
            door = "pure starlight" if floor.theme == STELLAR else "something older than the dungeon"
            print(magenta(f"A door of {door} stands before you. Something vast waits beyond it."))
        elif room.isexitroom:
            print("The guardian's chamber lies below." if number == total else "A stairway leads down from here.")
        options = ["inspect", "go <dir>", "map", "use <item>", "stats", "?"]
        if room.isexitroom:
            options.insert(2, "descend")
        if room.kind == "shrine" and not room.used:
            options.insert(2, "pray")
        if room.kind == "merchant":
            options[2:2] = ["shop", "buy <item>", "temper <artifact>"]
        if room.kind == "event" and not room.used:
            options.insert(2, "look")
        if player.companion and player.companion.chapter_ready:
            options.insert(-2, "chat")
        command, words = read_command(f"[{', '.join(options)}] > ", EXPLORE_ALIASES)
        if not command:
            continue
        if command in DIRECTIONS or command == "go":
            word = words[0] if command == "go" and words else command
            direction = DIRECTIONS.get(word)
            if direction not in room.neighbors:
                print(f"You can't go that way. Exits: {', '.join(room.neighbors)}.")
                continue
            result = enter_room(player, dungeon, floor, room.neighbors[direction])
            if result == "dead":
                return False
            if result == "ok":
                room = room.neighbors[direction]
            else:
                print("You scramble back the way you came.")
            print(floor.render_map(room))
        elif command == "inspect":
            if not search(player, dungeon, floor, room):
                return False
        elif command == "map":
            print(floor.render_map(room, legend=True))
        elif command == "descend" and room.isexitroom:
            if floor.noise <= QUIET_SEARCHES + player.quiet and floor.theme not in STATIC_THEMES:
                player.quiet_floors += 1  # never got loud here: Chronos notices
            return True
        elif command == "pray" and room.kind == "shrine":
            print(room.pray(player)[1])
        elif command == "look" and room.kind == "event" and not room.used:
            if not run_event(player, dungeon, floor, room):
                return False
        elif command == "shop" and room.kind == "merchant":
            show_shop(player, room)
        elif command == "buy" and room.kind == "merchant":
            buy(player, room, words)
        elif command == "temper" and room.kind == "merchant":
            temper(player, room, words)
        elif command == "chat" and player.companion:
            show(player.companion.tell())
        elif command == "use":
            item = pick_item(player, words)
            if item:
                print(player.use(item, floor=floor, room=room)[1])
        elif command == "stats":
            show_stats(player)
        elif command == "help":
            print(EXPLORE_HELP)
        elif command == "quit":
            if input("Really give up this run? (y/n) > ").strip().lower().startswith("y"):
                return False
        else:
            print("You can't do that here. Type ? for help.")


def star_lock(dungeon):
    """Before the final floor, a player who found any of the star code can try to open the Stellar door."""
    print(blue("\nBeside the stairs, a second stairway glitters, sealed by a door with a star-shaped lock."))
    while True:
        guess = input("Speak the star code, or press Enter to take the normal stairs > ").strip()
        if not guess:
            return
        if dungeon.unlock_stellar(guess):
            print(magenta(bold("The lock blazes with starlight, and the door swings open onto the night sky...")))
            return
        print("The lock stays dark.")


def secret_door(player, dungeon):
    """Before the final floor, offer any secret floors the player has earned."""
    unlocked = secret_unlocks(player, progress.endings_seen())
    if not unlocked or dungeon.boss_theme in STATIC_THEMES:
        return
    for theme in unlocked:
        print(magenta(SECRET_DOORS[theme]))
    choice = ask_choice("Where will you go?", unlocked + ["the stairs"])
    if choice in SECRET_THEMES:
        dungeon.enter_final(choice)
        print(magenta(bold(f"You step through. The stairs behind you vanish. ({choice})")))


def boss_fight(player, dungeon, lines_request, hard):
    """The final fight. Returns its outcome."""
    generated = collect_boss_lines(lines_request, BOSS_LINES_WAIT) if lines_request else {}
    boss = Boss(dungeon.boss_key, boss_lines(dungeon.boss_key, player, generated), player=player)
    if hard:
        from mcts import MCTSPlanner  # only needed in hard mode
        boss.policy = MCTSPlanner()
    memory = boss.learn_from(player)
    if memory:
        print(dim(memory))
    return fight(player, [boss], f"The final guardian: {boss.name}!", taunt=dungeon.taunt)


def main():
    args = parse_args()
    if args.no_color:
        set_color(False)
    if args.seed is not None:
        rng.seed(args.seed)  # seed the shared generator in place; never replace it

    print(bold("Welcome to the Mystery Dungeon. Find artifacts, reach the bottom, and defeat its guardian."))
    print(dim("Type ? at any prompt for help. Most commands have one-letter shortcuts."))
    race = choose_race()
    hard = (args.difficulty or choose_difficulty()) == "hard"
    player = Player(race)
    print(f"You are {RACES[race]['prompt']}.")
    print(dim("The dungeon is shifting into a new shape..."))
    dungeon = Dungeon(race, offline=args.offline, hard=hard)
    total = len(dungeon.floors)
    lines_request = None
    for i in range(total):
        if i == total - 1:
            if player.code_words and dungeon.boss_theme != STELLAR:
                star_lock(dungeon)
            secret_door(player, dungeon)
            if not args.offline:  # the boss's lines are written while you explore the last floor
                lines_request = request_boss_lines(BOSSES[dungeon.boss_key], race,
                                                   describe_build(player), describe_habits(player))
        if not explore_floor(player, dungeon, i + 1):
            print(red("\nGame over."))
            return

    outcome = boss_fight(player, dungeon, lines_request, hard)
    boss = BOSSES[dungeon.boss_key]
    boss_name = boss["name"]
    if outcome == "persuaded":
        print(green(f"\n{boss['accord']}"))
        print(green(bold("You've conquered the dungeon with nothing but words.")))
    elif outcome == "spared":
        print(green(f"\n{boss['epilogue']}"))
        print(green(bold("You've conquered the dungeon without a killing blow.")))
    elif outcome == "won":
        print(green(bold(f"\n{boss_name[0].upper() + boss_name[1:]} falls. You've conquered the dungeon!")))
    else:
        print(red(f"\nYou fall before {boss_name}. Game over."))
    if progress.record_ending(outcome):
        print(dim("A new ending. The dungeon remembers it."))
        if {"won", "spared", "persuaded"} <= progress.endings_seen():
            print(magenta(bold("Somewhere far below, something has started to beat. (The Dungeon Heart awaits.)")))


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):  # Ctrl+C, or Ctrl+D / Ctrl+Z at a prompt
        print("\nYou flee the dungeon. Goodbye!")
