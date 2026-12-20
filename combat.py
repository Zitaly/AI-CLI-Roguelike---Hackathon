"""Fighting: the combat rules, the player and their companion, the enemies with their planning AI,
and the advisor."""

import math
from collections import Counter

from settings import (
    AFFINITY_BONUS, ATTUNE_AT, BANE_PENALTY, BLEED_CAP, BLEED_TURNS, CHRONOS_DOUBLE_EVERY, COURT_RESIST, DEVOUR_EVERY,
    ELITE_LEGENDARY_CHANCE, FAVOR_TALK_BONUS, HEART_SHIFT_EVERY, REVIVE_HEALTH, SAP_CAP,
    BLIND_MISS_CHANCE, BLIND_TURNS, BLOCK_DIVISOR, BOSS_LOOKAHEAD, BOSS_MEMORY_CAP, BOSS_MEMORY_WEIGHT,
    BOSS_SELF_DAMAGE_WEIGHT, BOSS_TALK_BASE, BOSS_TALK_PENALTY, BRIBE_BASE, CHARGE_MULTIPLIER, COMPANION_BOND,
    COMPANION_COOLDOWN, COMPANION_GROWTH, COMPANION_TARGET_CHANCE, CRIT_MULTIPLIER, DODGE_CAP, ELITE_ARTIFACT_CHANCE,
    ELITE_HEALTH, ENEMY_DROP_CHANCE, ENEMY_GOLD, ENEMY_LOOKAHEAD, EXPOSED_DAMAGE, FEINT_MULTIPLIER, FIRE_BOMB_DAMAGE,
    FOCUS_MULTIPLIER, GRAVITY_TURNS, INSIGHT_MIN, KILL_BONUS, MAX_ARTIFACT_LEVEL, MAX_DISCOUNT, PERSUADE_ATTACK_DROP,
    PERSUADE_CHECKS, PERSUADE_PENALTY, PHASE_TWO_AT, PILFER_GOLD, PLAYER_ATTACK, PLAYER_BLOCK_IF_CHARGING,
    PLAYER_BLOCK_OTHERWISE, PLAYER_DEFENSE, PLAYER_HEALTH, PLAYER_SPEECH, POISON_CAP, POISON_DECAY, POTION_HEAL,
    PRIOR_WEIGHT, RUMOR_TALK_BONUS, SPARE_AT, STARFALL_DELAY, STORY_DEFENSE_DROP, SUPERNOVA_AT, TALK_BASE,
    TALK_PENALTY, THEMES, WARD, rng,
)
from colors import blue, bold, cyan, dim, green, magenta, red, yellow
from dialogue import talk_line
from data import (
    ATTUNEMENTS, BOSSES, COMMON_CONSUMABLES, COMPANIONS, CONSUMABLES, ELITE_AFFIXES, ITEM_THEME, ITEMS, LEGENDARIES,
    MOVES, PERSUASIONS, RACES, SYNERGIES, item_info,
)

BULWARK_REFLECT = 50  # percent of the incoming attack Bulwark throws back
BLOCKING_STANCES = ("block", "bulwark", "bash")


def roll(percent):
    """True with the given percent chance."""
    return rng.randint(1, 100) <= percent


def cap(name):
    return name[0].upper() + name[1:]


def subject(name, you_verb, it_verb):
    """'You drain' or 'The Imp drains', for a name that is "you" or a fighter's name."""
    return f"You {you_verb}" if name == "you" else f"{cap(name)} {it_verb}"


def active(fighter):
    """Still in the fight: alive, and hasn't been talked down or paid off."""
    return fighter.is_alive() and not getattr(fighter, "departed", None)


def stun(target, reason):
    """Make `target` lose its next turn. `reason` finishes "<name> ... and loses its turn"."""
    target.stunned = True
    target.stun_reason = reason


def power(player, amount):
    """A consumable's strength after the player's consumable_power."""
    return amount * (100 + player.consumable_power) // 100


def apply_bleed(target, amount):
    """Open (or deepen) a wound. Returns messages."""
    if target.mechanical or amount <= 0 or not target.is_alive():
        return []
    target.bleed = min(BLEED_CAP, target.bleed + amount)
    target.bleed_turns = BLEED_TURNS
    name = "You are" if isinstance(target, Player) else f"{target.title} is"
    return [red(f"{name} bleeding. ({target.bleed}/turn, and healing is halved)")]


def apply_sap(target, amount):
    """Sap some of the target's attack, up to SAP_CAP a fight. Returns how much was taken."""
    taken = max(0, min(amount, SAP_CAP - target.sapped, target.attack - 1))
    target.attack -= taken
    target.sapped += taken
    return taken


def hit_damage(attacker, defender, multiplier=1, blocking=False, ignore_defense=False):
    """Damage of one attack that lands."""
    attack = max(1, attacker.attack)
    if attacker.ironclad:  # armor that hits back as attack
        attack += max(0, attacker.defense) * attacker.ironclad // 100
    if attacker.berserk:  # stronger the more hurt it is
        attack += attack * attacker.berserk * (attacker.max_health - attacker.health) // (100 * attacker.max_health)
    atk = int(attack * multiplier)
    if blocking:
        atk //= BLOCK_DIVISOR
    defense = 0 if ignore_defense else max(0, defender.defense - attacker.enemy_defense_down)
    dealt = max(1, max(0, atk - defense) + attacker.pierce)  # pierce ignores defense
    if attacker.constellation:
        dealt = dealt * (100 + attacker.constellation * attacker.themes_carried) // 100
    if defender.exposed:
        dealt = dealt * EXPOSED_DAMAGE // 100
    if attacker.damage_bonus:  # the player's home or bane floor
        dealt = dealt * (100 + attacker.damage_bonus) // 100
    if defender.resist:
        dealt = dealt * (100 - defender.resist) // 100
    return max(1, dealt)


def hit_chance(attacker, defender):
    """Chance (0-1) that an attack lands, after dodge and blindness."""
    chance = 1 if defender.grounded else 1 - min(max(0, defender.dodge), DODGE_CAP) / 100
    if attacker.blinded:
        chance *= 1 - BLIND_MISS_CHANCE / 100
    return chance


def strike(attacker, defender, multiplier=1, blocking=False, sure_hit=False, ignore_defense=False):
    """One attack, with every status effect applied. `sure_hit` ignores blindness and dodge.
    Returns what happened as a dict: miss ("blind", "dodge" or None), dealt, crit, absorbed (by a
    ward), poison (defender's poison afterward), blinded, frozen, drained (lifesteal), thorns,
    riposte, and the Stellar effects: reflected, marked, grounded, supernova."""
    result = {"miss": None, "dealt": 0, "crit": False, "absorbed": 0, "poison": 0, "blinded": False,
              "frozen": False, "drained": 0, "thorns": 0, "riposte": 0, "bleed": 0, "sapped": 0, "dazed": False,
              "mirrored": 0, "reflected": 0, "marked": False, "grounded": False, "supernova": 0}

    blind = attacker.blinded > 0
    if blind:
        attacker.blinded -= 1
    if not sure_hit:
        if blind and roll(BLIND_MISS_CHANCE):
            result["miss"] = "blind"
            return result
        if not defender.grounded and roll(min(defender.dodge, DODGE_CAP)):
            result["miss"] = "dodge"
            if defender.riposte and defender.is_alive():
                result["riposte"] = hit_damage(defender, attacker, defender.riposte / 100)
                attacker.health = max(0, attacker.health - result["riposte"])
            return result

    if attacker.crit_chance and roll(attacker.crit_chance):
        result["crit"] = True
        multiplier *= CRIT_MULTIPLIER
    dealt = hit_damage(attacker, defender, multiplier, blocking, ignore_defense)
    result["dealt"] = dealt
    result["absorbed"] = min(defender.shield, dealt)
    defender.shield -= result["absorbed"]
    defender.health = max(0, defender.health - (dealt - result["absorbed"]))

    if attacker.lifesteal:
        result["drained"] = attacker.heal(dealt * attacker.lifesteal // 100)
    if defender.thorns:
        result["thorns"] = defender.thorns
        attacker.health = max(0, attacker.health - defender.thorns)
    if defender.reflect:
        result["mirrored"] = max(1, dealt * defender.reflect // 100)
        attacker.health = max(0, attacker.health - result["mirrored"])
    if defender.orbit and (blocking or defender.charging):
        result["reflected"] = dealt * defender.orbit // 100
        attacker.health = max(0, attacker.health - result["reflected"])
    if attacker.starfall and not defender.starfall_timer:
        defender.starfall_timer = STARFALL_DELAY
        defender.starfall_damage = max(1, attacker.attack) * attacker.starfall // 100
        result["marked"] = True
    if attacker.gravity:
        result["grounded"] = not defender.grounded  # only announce a fresh pin
        defender.grounded = GRAVITY_TURNS
    if (defender.supernova and not defender.supernova_used and defender.is_alive()
            and defender.health <= defender.max_health * SUPERNOVA_AT / 100):
        defender.supernova_used = True
        result["supernova"] = max(1, defender.attack) * defender.supernova // 100
        attacker.health = max(0, attacker.health - result["supernova"])

    if attacker.poison_per_hit and not defender.mechanical:
        stacks = attacker.poison_per_hit
        if attacker.nightshade and defender.blinded:
            stacks *= 2
        defender.poison = min(POISON_CAP, defender.poison + stacks)
        result["poison"] = defender.poison
    if attacker.bleed_per_hit and not defender.mechanical and defender.is_alive():
        defender.bleed = min(BLEED_CAP, defender.bleed + attacker.bleed_per_hit)
        defender.bleed_turns = BLEED_TURNS
        result["bleed"] = defender.bleed
    if attacker.sap:
        result["sapped"] = apply_sap(defender, attacker.sap)
    if attacker.blind_chance and not defender.mechanical and roll(attacker.blind_chance):
        defender.blinded = BLIND_TURNS
        result["blinded"] = True
    if attacker.freeze_chance and defender.is_alive() and roll(attacker.freeze_chance):
        stun(defender, "is frozen solid")
        result["frozen"] = True
    elif attacker.resonance and defender.is_alive() and roll(attacker.resonance):
        stun(defender, "is dazed by the ringing")
        result["dazed"] = True
    return result


def extra_messages(result, attacker, defender):
    """Messages for everything in a strike result beyond the hit itself. `attacker` and `defender`
    are how to name each side mid-sentence: "you" or a fighter's name."""
    msgs = []
    if result["crit"]:
        msgs.append(yellow(bold("A critical hit!")))
    if result["absorbed"]:
        owner = "Your" if defender == "you" else f"{cap(defender)}'s"
        msgs.append(cyan(f"{owner} ward absorbs {result['absorbed']} of it."))
    if result["drained"]:
        msgs.append(green(f"{subject(attacker, 'drain', 'drains')} {result['drained']} HP from the wound."))
    if result["thorns"]:
        msgs.append(red(f"Spikes bite {attacker} for {result['thorns']}."))
    if result["riposte"]:
        msgs.append(yellow(f"{subject(defender, 'counter', 'counters')} for {result['riposte']}!"))
    if result["frozen"]:
        msgs.append(blue(f"{subject(defender, 'are', 'is')} frozen solid and will lose a turn!"))
    if result["dazed"]:
        msgs.append(blue(f"The blow rings like a bell. {subject(defender, 'are', 'is')} dazed and will lose a turn!"))
    if result["bleed"]:
        msgs.append(red(f"{subject(defender, 'are', 'is')} bleeding. ({result['bleed']}/turn)"))
    if result["sapped"]:
        msgs.append(magenta(f"{subject(defender, 'feel', 'feels')} weaker. (attack -{result['sapped']})"))
    if result["mirrored"]:
        msgs.append(cyan(f"The blow glances off and {result['mirrored']} of it bounces back at {attacker}."))
    if result["reflected"]:
        msgs.append(cyan(f"Orbiting stardust hurls {result['reflected']} damage back at {attacker}."))
    if result["marked"]:
        msgs.append(yellow(f"A star begins to fall toward {defender}..."))
    if result["grounded"]:
        msgs.append(blue(f"Gravity pins {defender} down. No dodging for a while."))
    if result["supernova"]:
        msgs.append(red(bold(f"{subject(defender, 'erupt', 'erupts')} in a supernova, "
                             f"blasting {attacker} for {result['supernova']} damage!")))
    return msgs


def player_strike(player, enemy, multiplier=1, verb="You strike", **options):
    """Any attack of the player's: spends focus and is weakened by the enemy's guard.
    `options` go on to strike(). Returns (strike result, messages)."""
    focused = player.focus > 1
    result = strike(player, enemy, multiplier * player.focus, blocking=enemy.guarding, **options)
    player.focus = 1
    if result["miss"] == "blind":
        return result, [blue("You swing blindly and miss.")]
    if result["miss"] == "dodge":
        return result, [cyan(f"{enemy.title} dodges your attack!")] + extra_messages(result, "you", enemy.name)
    notes = [note for note, on in (("focused", focused), ("into its guard", enemy.guarding)) if on]
    msgs = [yellow(f"{verb} {enemy.name} for {result['dealt']} damage"
                   f"{' (' + ', '.join(notes) + ')' if notes else ''}.")]
    if result["poison"]:
        msgs.append(magenta(f"Your venom spreads. Poison: {result['poison']}/turn."))
    if result["blinded"]:
        msgs.append(blue(f"Darkness clouds the eyes of {enemy.name}. It is blinded!"))
    msgs += extra_messages(result, "you", enemy.name)
    if player.chain and result["dealt"]:  # the hit arcs to everyone else in the fight
        for other in [f for f in player.foes if f is not enemy and active(f)]:
            arc = max(1, result["dealt"] * player.chain // 100)
            other.health = max(0, other.health - arc)
            msgs.append(yellow(f"Lightning arcs to {other.name} for {arc}."))
    return result, msgs


def strike_all(player, foes, multiplier, verb, **options):
    """Hit every enemy still in the fight. Focus boosts every hit, then is spent. Returns (results, messages)."""
    focus, results, msgs = player.focus, [], []
    for foe in [f for f in foes if active(f)]:
        player.focus = focus
        result, hit_msgs = player_strike(player, foe, multiplier, verb, **options)
        results.append((foe, result))
        msgs += hit_msgs
    player.focus = 1
    return results, msgs


def fight_outcome(player, foes):
    """"lost", "won" (everyone gone and at least one killed), "pacified"/"bribed" (everyone
    gone without a kill), or None while anyone is still fighting."""
    if not player.is_alive():
        return "lost"
    if any(active(f) for f in foes):
        return None
    if any(not f.is_alive() for f in foes):
        return "won"
    return "pacified" if any(f.departed == "pacified" for f in foes) else "bribed"


def pick_target(foes):
    """The advisor's target: the enemy closest to death."""
    return min((f for f in foes if active(f)), key=lambda f: f.health, default=None)


def synergy_messages(names):
    """Announcements for newly unlocked synergies (and the moves they grant) and attunements."""
    msgs = []
    for syn in names:
        if syn.endswith(" Attunement"):
            theme = syn.removesuffix(" Attunement")
            info = ATTUNEMENTS[theme]
            msgs.append(magenta(bold(f"You are attuned to {theme}! {info['description']} "
                                     f"({', '.join(f'{k} {v:+}' for k, v in info['stats'].items())})")))
            continue
        msgs.append(magenta(f"Synergy unlocked: {syn}! {SYNERGIES[syn]['description']}"))
        msgs += [yellow(f"New move: {move} - {info['description']}")
                 for move, info in MOVES.items() if info["source"] == syn]
    return msgs


# ---------- Talking and gold ----------
def discounted(player, price):
    """A price after the player's speech discount."""
    return price * (100 - player.discount()) // 100


def bribe_cost(player, enemy):
    return discounted(player, BRIBE_BASE + enemy.max_health // 3)


def talk_chance(player, enemy):
    """Percent chance that talking works: calming a minor enemy, drawing out a boss's next chapter,
    or (once its story is told) persuading the boss to stand aside."""
    if enemy.is_boss:
        if enemy.chapter < len(enemy.story):
            chance = BOSS_TALK_BASE + player.speech // 2 - BOSS_TALK_PENALTY * enemy.chapter
        else:
            chance = BOSS_TALK_BASE + player.speech // 2 - PERSUADE_PENALTY
        chance += RUMOR_TALK_BONUS if player.heard_rumor else 0
        chance += FAVOR_TALK_BONUS * player.favors if enemy.special == "court" else 0
    else:
        chance = TALK_BASE + player.speech // 2 - TALK_PENALTY * enemy.talks
    return max(0, min(95, chance))


def talk(player, enemy):
    """Try to talk. Returns (acted, messages, outcome)."""
    if enemy.is_boss:
        return enemy.listen(player)
    chance = talk_chance(player, enemy)
    enemy.talks += 1
    if roll(chance):
        return True, [green(talk_line(player, enemy))], "pacified"
    return True, [f"{enemy.title} isn't listening. ({chance}% chance)"], None


def bribe(player, enemy):
    """Pay a minor enemy to leave. Returns (acted, messages, outcome)."""
    if enemy.is_boss:
        return False, [f"{enemy.title} can't be bought."], None
    cost = bribe_cost(player, enemy)
    if player.gold < cost:
        return False, [f"{enemy.title} wants {cost} gold. You have {player.gold}."], None
    player.gold -= cost
    return True, [yellow(f"You toss {enemy.name} {cost} gold. It grabs the coins and scurries off. "
                         f"({player.gold} gold left)")], "bribed"


def beguile_chance(player, enemy):
    chance = min(90, 40 + player.speech // 2)
    return chance // 2 if enemy.is_boss else chance


# ---------- Special moves ----------
# Each takes (player, enemy, foes) and returns (used, messages). Nothing is spent if used is False.
# A move that ends the fight by escaping sets player.escaping.
def heal_by(percent, verb):
    def effect(player, enemy, foes):
        if player.health >= player.max_health:
            return False, ["You're already at full health."]
        return True, [green(f"{verb} You recover {player.heal(player.max_health * percent // 100)} HP.")]
    return effect


def rally(player, enemy, foes):
    if player.health >= player.max_health and not player.poison and not player.blinded and not player.bleed:
        return False, ["You're in no need of rallying."]
    player.poison = player.blinded = player.bleed = 0
    healed = player.heal(player.max_health * 25 // 100)
    return True, [green(f"You rally! You recover {healed} HP and shake off poison, bleeding and blindness.")]


def pilfer(player, enemy, foes):
    result, msgs = player_strike(player, enemy, 0.75, "You jab")
    if not result["miss"]:
        gold = rng.randint(*PILFER_GOLD)
        player.gold += gold
        msgs.append(yellow(f"Your other hand lifts {gold} gold off {enemy.name}. ({player.gold} total)"))
    return True, msgs


def evade(message, focus=False, blind=False):
    def effect(player, enemy, foes):
        player.stance = "evade"
        if focus:
            player.focus = player.focus_amount()
        if blind:
            enemy.blinded = BLIND_TURNS
        return True, [cyan(message.format(name=enemy.name))]
    return effect


def rampage(player, enemy, foes):
    player.exposed = True
    _, msgs = player_strike(player, enemy, 2, "You rampage into")
    return True, msgs + [dim("You're wide open for the rest of the round.")]


def aimed_shot(player, enemy, foes):
    return True, player_strike(player, enemy, 1, "Your aimed shot strikes", sure_hit=True, ignore_defense=True)[1]


def firestorm(player, enemy, foes):
    result, msgs = player_strike(player, enemy, 1.5, "Your firestorm sears")
    if not result["miss"]:
        enemy.poison = min(POISON_CAP, enemy.poison + 5)
        msgs.append(magenta(f"{enemy.title} is burning. Poison: {enemy.poison}/turn."))
    return True, msgs


def toxic_eclipse(player, enemy, foes):
    enemy.blinded = BLIND_TURNS
    enemy.poison = min(POISON_CAP, enemy.poison + 6)
    return True, [magenta(f"Darkness and venom swallow {enemy.name}. It is blinded, and poisoned for {enemy.poison}/turn.")]


def scald(player, enemy, foes):
    result, msgs = player_strike(player, enemy, 1, "Scalding steam hits")
    if not result["miss"] and not result["blinded"]:
        enemy.blinded = BLIND_TURNS
        msgs.append(blue(f"The steam blinds {enemy.name}!"))
    return True, msgs


def stance(name, message, buff=None):
    def effect(player, enemy, foes):
        player.stance = name
        if buff:
            player.buff_for_fight(buff)
        return True, [message]
    return effect


def lance(player, enemy, foes):
    return True, player_strike(player, enemy, 1.5, "Your lance of light burns through", ignore_defense=True)[1]


def slip_away(player, enemy, foes):
    if enemy.is_boss:
        return False, ["There's no slipping away from this one."]
    player.escaping = True
    return True, [cyan("You melt into the shadows. By the time anything looks for you, you're gone.")]


def frenzy(player, enemy, foes):
    result, msgs = player_strike(player, enemy, 1.25, "You frenzy into")
    healed = player.heal(result["dealt"] // 3)
    if healed:
        msgs.append(green(f"Your wounds knit as you fight. (+{healed} HP)"))
    return True, msgs


def brew(player, enemy, foes):
    name = rng.choice([c for c in COMMON_CONSUMABLES if c != "Compass"])
    player.add_consumable(name)
    return True, [cyan(f"You mix something up from the bottom of your pockets: a {name}!")]


def beguile(player, enemy, foes):
    chance = beguile_chance(player, enemy)
    if roll(chance):
        stun(enemy, "is lost in a daydream")
        return True, [magenta(f"You catch {enemy.name}'s eye and smile. It forgets what it was doing.")]
    return True, [f"{enemy.title} shakes off your charm. ({chance}% chance)"]


def whiteout(player, enemy, foes):
    results, msgs = strike_all(player, foes, 0.8, "Your whiteout lashes")
    for foe, result in results:
        if not result["miss"] and foe.is_alive() and not foe.stunned and roll(50):
            stun(foe, "is frozen solid")
            msgs.append(blue(f"{foe.title} is frozen solid!"))
    return True, msgs


def frost_step(player, enemy, foes):
    result, msgs = player_strike(player, enemy, 1, "Your frost step cuts")
    if not result["miss"] and enemy.is_alive():
        stun(enemy, "is frozen solid")
        msgs.append(blue(f"{enemy.title} is frozen solid!"))
    return True, msgs


def drain(player, enemy, foes):
    result, msgs = player_strike(player, enemy, 1, "You drain")
    healed = player.heal(result["dealt"])
    if healed:
        msgs.append(green(f"Its life flows into you. (+{healed} HP)"))
    return True, msgs


def hemotoxin(player, enemy, foes):
    enemy.poison = min(POISON_CAP, enemy.poison + 8)
    healed = player.heal(8)
    return True, [magenta(f"Your poisoned blood splashes {enemy.name}. Poison: {enemy.poison}/turn. (+{healed} HP)")]


def prism_burst(player, enemy, foes):
    return True, strike_all(player, foes, 1, "Your prism burst scorches", ignore_defense=True)[1]


def overload(player, enemy, foes):
    _, msgs = player_strike(player, enemy, 2.5, "Your overload blasts")
    player.health = max(1, player.health - 10)
    return True, msgs + [red("The surge burns you for 10.")]


def blight(player, enemy, foes):
    enemy.poison = min(POISON_CAP, max(enemy.poison * 2, enemy.poison + 4))
    return True, [magenta(f"The poison in {enemy.name} blooms. Poison: {enemy.poison}/turn.")]


def dive_bomb(player, enemy, foes):
    _, msgs = player_strike(player, enemy, 1.5, "You dive-bomb", sure_hit=True)
    player.stance = "evade"
    return True, msgs + [cyan("You're back in the air before it can answer.")]


def afflict(target, blind=False, stun_chance=0, bleed=0, sap=0):
    """Lay effects on an enemy a move has hit (or targeted). Returns messages."""
    msgs = []
    if blind and not target.mechanical:
        target.blinded = BLIND_TURNS
        msgs.append(blue(f"{target.title} is blinded!"))
    if stun_chance and not target.stunned and (stun_chance >= 100 or roll(stun_chance)):
        stun(target, "is stopped in its tracks")
        msgs.append(blue(f"{target.title} will lose its next turn!"))
    elif stun_chance and stun_chance < 100 and not target.stunned:
        msgs.append(dim(f"{target.title} shakes it off. ({stun_chance}% chance)"))
    msgs += apply_bleed(target, bleed)
    taken = apply_sap(target, sap) if sap else 0
    if taken:
        msgs.append(magenta(f"{target.title} falters. (attack -{taken})"))
    return msgs


def technique(verb=None, multiplier=1, area=False, sure_hit=False, ignore_defense=False, guard_break=False,
              blind=False, stun_chance=0, bleed=0, sap=0, stance=None, focus=False, ward=0, heal=0, drain=0,
              cleanse=False, buff=None, gold=0, exposed=False, companion=None, note=None):
    """Build a move from parts. `verb` hits (every enemy, if `area`) for `multiplier` damage; blind,
    stun_chance, bleed and sap afflict whoever it hits (or targets, with no verb); the rest are for
    the player: a stance, focus, a ward, healing (heal is percent of max HP, drain percent of the
    damage dealt), cleansing ailments, a buff for the fight, a gold cost, being exposed, and
    `companion` "ready" (its ability is ready now) or "strike" (it attacks again now)."""
    def effect(player, enemy, foes):
        healing_only = heal and not (verb or cleanse or ward or stance or bleed or stun_chance)
        if healing_only and player.health >= player.max_health:
            return False, ["You're already at full health."]
        if gold and player.gold < gold:
            return False, [f"You need {gold} gold for that. You have {player.gold}."]
        player.gold -= gold
        msgs = [cyan(note)] if note else []
        if exposed:
            player.exposed = True
        focus_now, dealt = player.focus, 0
        for target in [f for f in foes if active(f)] if area else [enemy]:
            if guard_break:
                target.guarding = False
            landed = True
            if verb:
                player.focus = focus_now
                result, hit_msgs = player_strike(player, target, multiplier, verb,
                                                 sure_hit=sure_hit, ignore_defense=ignore_defense)
                msgs += hit_msgs
                dealt += result["dealt"]
                landed = not result["miss"]
            if landed and target.is_alive():
                msgs += afflict(target, blind, stun_chance, bleed, sap)
        if verb:
            player.focus = 1
        if stance:
            player.stance = stance
        if focus:
            player.focus = player.focus_amount()
        if buff:
            player.buff_for_fight(buff)
        if cleanse:
            player.poison = player.blinded = player.bleed = 0
        healed = player.heal(player.max_health * heal // 100 + dealt * drain // 100)
        if healed:
            msgs.append(green(f"You recover {healed} HP."))
        if ward:
            player.shield += ward
            msgs.append(cyan(f"A ward rises around you. (ward {player.shield})"))
        comp = player.companion
        if companion and comp and comp.is_alive():
            if companion == "ready":
                comp.wait = 0
                msgs.append(cyan(f"{comp.name} answers your call, ready to act."))
            elif active(enemy):
                msgs += companion_hit(comp, enemy)[1]
        return True, msgs
    return effect


MOVE_EFFECTS = {
    "Rally": rally,
    "Pilfer": pilfer,
    "Scamper": evade("You drop low, ready to dart out of the way."),
    "Rampage": rampage,
    "Aimed Shot": aimed_shot,
    "Shield Bash": stance("bash", "You set your shield and your feet."),
    "Slip Away": slip_away,
    "Frenzy": frenzy,
    "Brew": brew,
    "Beguile": beguile,
    "Firestorm": firestorm,
    "Toxic Eclipse": toxic_eclipse,
    "Scald": scald,
    "Regrowth": heal_by(35, "Roots knit your wounds closed."),
    "Bulwark": stance("bulwark", "You lock your shield into place, ready to throw the blow back."),
    "Lance": lance,
    "Dusk Step": evade("You fade into the half-light, and line up your next blow.", focus=True),
    "Entrench": stance("block", "You dig your heels in like roots. (+4 defense for this fight)", {"defense": 4}),
    "Whiteout": whiteout,
    "Frost Step": frost_step,
    "Drain": drain,
    "Hemotoxin": hemotoxin,
    "Prism Burst": prism_burst,
    "Overload": overload,
    "Blight": blight,
    "Dive Bomb": dive_bomb,
    "Mirror Image": evade("Three of you shimmer into being, and {name} can't tell which is real.", blind=True),
    # The newer races' first moves
    "Pounce": technique("You pounce on", 1.5, sure_hit=True),
    "Howl": technique(focus=True, companion="ready", note="You throw back your head and howl."),
    "Shed Skin": technique(heal=15, cleanse=True, note="You shed your skin, and everything clinging to it."),
    "Tidal Surge": technique("Your wave crashes into", 0.8, area=True, cleanse=True),
    "Self-Repair": technique(heal=30, note="Your gears whir as you patch yourself up."),
    "Dragon Breath": technique("Your fire breath scorches", 0.9, area=True, bleed=3),
    "Soul Rend": technique("You rend the soul of", 1, ignore_defense=True, drain=25),
    # Second race moves
    "Steady Aim": technique(focus=True, ward=10, note="You take a slow, steady breath."),
    "Coin Shower": technique(stun_chance=100, gold=15, note="You fling 15 gold into the air. It glitters irresistibly."),
    "Nip": technique("You nip", 0.6, bleed=4),
    "War Cry": technique(area=True, sap=2, focus=True, note="You let out a war cry that shakes the walls!"),
    "Volley": technique("Your arrows rain down on", 0.7, area=True),
    "Stoneskin": technique(buff={"defense": 4}, note="Your skin hardens like granite. (+4 defense for this fight)"),
    "Lucky Break": technique(cleanse=True, ward=15, note="Luck is on your side."),
    "Regenerate": technique(heal=25, note="Your flesh knits itself back together."),
    "Gadget": technique("Your gadget explodes over", 0.8, area=True, ignore_defense=True),
    "Glamour Veil": technique(stance="evade", blind=True, note="You vanish in a shimmer of glamour."),
    "Land on Your Feet": technique(stance="evade", heal=20, note="You twist through the air and land on your feet."),
    "Pack Tactics": technique("You lunge at", 1, companion="strike"),
    "Tail Whip": technique("Your tail smashes", 1, guard_break=True, bleed=4),
    "Siren Song": technique(stun_chance=60, note="You sing a song from the deep sea."),
    "Overcharge": technique("Your overcharged fist slams", 2, exposed=True),
    "Scale Ward": technique(ward=25, note="Your scales flare and harden."),
    "Grave Chill": technique(stun_chance=100, note="The cold of the grave seeps out of you."),
    # The newer synergies
    "Lightning Rod": technique("Lightning strikes", 1, area=True, stun_chance=30),
    "Gale Strike": technique("You ride the wind into", 1.4, sure_hit=True, stance="evade"),
    "Refraction": technique(ward=20, blind=True, note="Light bends around you."),
    "Shatterpoint": technique("You strike the shatterpoint of", 1.2, ignore_defense=True, stun_chance=50),
    "Bone Spear": technique("Your bone spear pierces", 1.5, bleed=5),
    "Marrow Feast": technique(heal=20, bleed=4, note="You draw strength from the marrow."),
    "Glassblast": technique("Molten glass sprays", 0.8, area=True, blind=True),
    "Dust Devil": technique(area=True, blind=True, stance="evade", note="You vanish into a whirl of sand."),
    "Piston Punch": technique("Your piston punch slams", 2),
    "Anvil Stance": technique(stance="bulwark", ward=10, note="You plant your feet like an anvil."),
    "Word of Power": technique(stun_chance=100, note="You speak a Word, and the room goes silent."),
    "Lullaby": technique(area=True, stun_chance=40, note="You hum a lullaby."),
}


def use_move(player, enemy, name, foes=None):
    """Use a special move. Returns (used, messages)."""
    if name not in player.moves():
        return False, [f"You don't know {name}."]
    if name in player.spent:
        return False, [f"You've already used {name} this fight."]
    wait = player.cooldowns.get(name, 0)
    if wait:
        return False, [f"{name} is ready in {wait} round{'s' if wait != 1 else ''}."]
    used, msgs = MOVE_EFFECTS[name](player, enemy, foes or [enemy])
    if used:
        cooldown = MOVES[name]["cooldown"]
        if not cooldown:
            player.spent.add(name)
        else:  # haste shortens the wait, but never below a round, so nothing can be chained forever
            player.cooldowns[name] = max(1, cooldown - player.haste) + 1  # ticks down once at the end of this round
    return used, msgs


# ---------- Consumables ----------
# Each takes (player, enemy, floor, room, foes) and returns (used, message).
def drink_potion(player, enemy, floor, room, foes):
    if player.health >= player.max_health:
        return False, "You're already at full health."
    amount = power(player, POTION_HEAL) // (2 if player.mechanical else 1)  # potions only half work on constructs
    return True, green(f"You drink the potion and recover {player.heal(amount)} HP.")


def apply_bandage(player, enemy, floor, room, foes):
    if not player.bleed:
        return False, "You aren't bleeding."
    player.bleed = player.bleed_turns = 0
    return True, green("You bind the wound tight. The bleeding stops.")


def turn_hourglass(player, enemy, floor, room, foes):
    if enemy is None:
        return False, "Time only bends like that in a fight."
    then = player.health_history[-2] if len(player.health_history) >= 2 else None
    if then is None or then <= player.health:
        return False, "You were no better off two rounds ago. Save it."
    player.health = min(player.max_health, then)
    return True, magenta(f"Sand runs upward. Your wounds unhappen. (back to {player.health} HP)")


def drink_antidote(player, enemy, floor, room, foes):
    if not player.poison:
        return False, "You aren't poisoned."
    player.poison = 0
    return True, green("The antidote burns going down. The poison is gone.")


def use_eye_drops(player, enemy, floor, room, foes):
    if not player.blinded:
        return False, "You can see just fine."
    player.blinded = 0
    return True, green("You blink the darkness away. You can see again.")


def throw_flash_bomb(player, enemy, floor, room, foes):
    if enemy is None:
        return False, "Save it for a fight."
    enemy.blinded = BLIND_TURNS
    return True, blue(f"The flash bomb bursts in a blinding white light. {enemy.title} is blinded!")


def read_compass(player, enemy, floor, room, foes):
    if floor is None:
        return False, "The needle spins uselessly. There's no way out of this fight."
    path = floor.path_to_exit(room)
    if not path:
        return False, "You're already standing at the exit."
    floor.exit_known = True
    rooms = f"{len(path)} room{'s' if len(path) != 1 else ''}"
    return True, cyan(f"The needle swings {path[0]}. The exit is {rooms} away. (Marked E on your map.)")


def throw_fire_bomb(player, enemy, floor, room, foes):
    if enemy is None:
        return False, "Save it for a fight."
    damage = power(player, FIRE_BOMB_DAMAGE)
    hit = [f for f in (foes or [enemy]) if active(f)]
    for foe in hit:
        foe.health = max(0, foe.health - damage)
    return True, red(f"The fire bomb bursts, burning {', '.join(f.name for f in hit)} for {damage}.")


def light_smoke_bomb(player, enemy, floor, room, foes):
    if enemy is None:
        return False, "Save it for a fight you want to leave."
    if enemy.is_boss:
        return False, "The smoke clears too fast. There's no escaping this fight."
    player.escaping = True
    return True, cyan("Thick smoke fills the room. You're gone before it clears.")


def read_ward(player, enemy, floor, room, foes):
    ward = power(player, WARD)
    player.shield += ward
    return True, cyan(f"A shimmering ward settles over you. (absorbs the next {player.shield} damage)")


def drink_focus_tonic(player, enemy, floor, room, foes):
    if enemy is None:
        return False, "Save it for a fight."
    player.focus, player.blinded = player.focus_amount(), 0
    return True, cyan("The tonic snaps the world into sharp focus.")


CONSUMABLE_EFFECTS = {
    "Health Potion": drink_potion,
    "Antidote": drink_antidote,
    "Eye Drops": use_eye_drops,
    "Flash Bomb": throw_flash_bomb,
    "Compass": read_compass,
    "Fire Bomb": throw_fire_bomb,
    "Smoke Bomb": light_smoke_bomb,
    "Ward Scroll": read_ward,
    "Focus Tonic": drink_focus_tonic,
    "Bandage": apply_bandage,
    "Hourglass": turn_hourglass,
}


# ---------- Companion abilities ----------
# Each takes (companion, player, target, foes) and returns messages, or [] when it wouldn't help now.
def companion_hit(comp, target, multiplier=1, **options):
    """A companion's attack. Returns (strike result, messages)."""
    multiplier *= (100 + comp.boost) / 100  # a Dogfolk's companion fights harder
    result = strike(comp, target, multiplier, blocking=target.guarding, **options)
    if result["miss"]:
        return result, [dim(f"{comp.name} swings at {target.name} and misses.")]
    return result, [cyan(f"{comp.name} hits {target.name} for {result['dealt']}.")] + extra_messages(result, comp.name, target.name)


def ability_guard(comp, player, target, foes):
    if player.shield >= 15:
        return []
    player.shield += 15 + 5 * comp.bonded
    return [cyan(f"{comp.name} raises a shield over you. (ward {player.shield})")]


def ability_snatch(comp, player, target, foes):
    result, msgs = companion_hit(comp, target, 0.75)
    if not result["miss"]:
        gold = rng.randint(*PILFER_GOLD)
        player.gold += gold
        msgs.append(yellow(f"{comp.name} comes away with {gold} gold. ({player.gold} total)"))
    return msgs


def ability_distract(comp, player, target, foes):
    if target.blinded:
        return []
    target.blinded = BLIND_TURNS
    return [blue(f"{comp.name} darts in and throws grit in {target.name}'s eyes. It is blinded!")]


def ability_cleave(comp, player, target, foes):
    msgs = [cyan(f"{comp.name} swings in a wide arc!")]
    for foe in [f for f in foes if active(f)]:
        msgs += companion_hit(comp, foe, 0.75)[1]
    return msgs


def ability_volley(comp, player, target, foes):
    return companion_hit(comp, target, 1.2, sure_hit=True, ignore_defense=True)[1]


def ability_hammerfall(comp, player, target, foes):
    result, msgs = companion_hit(comp, target)
    if not result["miss"] and target.is_alive() and roll(50):
        stun(target, "is still seeing stars")
        msgs.append(blue(f"{target.title} is stunned!"))
    return msgs


def ability_snack(comp, player, target, foes):
    if player.health > player.max_health * 0.7:
        return []
    healed = player.heal(15 + 5 * comp.bonded)
    return [green(f"{comp.name} presses something warm into your hands. (+{healed} HP)")]


def ability_roar(comp, player, target, foes):
    cowed = [f for f in foes if active(f) and f.cowed < 2]
    if not cowed:
        return []
    for foe in cowed:
        foe.cowed += 1
        foe.attack = max(1, foe.attack - 2)
    return [cyan(f"{comp.name} roars. {', '.join(cap(f.name) for f in cowed)} flinch. (attack -2)")]


def ability_tincture(comp, player, target, foes):
    if not (player.poison or player.blinded or player.health < player.max_health * 0.6):
        return []
    player.poison = player.blinded = 0
    healed = player.heal(8 + 4 * comp.bonded)
    return [green(f"{comp.name} splashes you with a fizzing tincture. Poison and blindness gone. (+{healed} HP)")]


def ability_glamour(comp, player, target, foes):
    if target.stunned:
        return []
    if roll(35 if target.is_boss else 70):
        stun(target, "is lost in a glamour")
        return [magenta(f"{comp.name} hums, and {target.name} forgets what it was doing.")]
    return [dim(f"{target.title} shrugs off {comp.name}'s glamour.")]


def ability_ambush(comp, player, target, foes):
    return [cyan(f"{comp.name} strikes from the shadows!")] + companion_hit(comp, target, CRIT_MULTIPLIER, sure_hit=True)[1]


def ability_bite(comp, player, target, foes):
    result, msgs = companion_hit(comp, target)
    return msgs + (apply_bleed(target, 4) if not result["miss"] else [])


def ability_spit(comp, player, target, foes):
    if target.blinded or target.mechanical:
        return []
    target.blinded = BLIND_TURNS
    target.poison = min(POISON_CAP, target.poison + 4)
    return [magenta(f"{comp.name} spits venom in {target.name}'s eyes. Blinded, and poisoned for {target.poison}/turn.")]


def ability_song(comp, player, target, foes):
    if player.health > player.max_health * 0.8:
        return []
    healed = player.heal(12 + 4 * comp.bonded)
    return [green(f"{comp.name} sings, and your wounds ease. (+{healed} HP)")]


def ability_brace(comp, player, target, foes):
    if player.health > player.max_health * 0.6 or player.shield >= 20:
        return []
    player.shield += 20 + 5 * comp.bonded
    return [cyan(f"{comp.name} steps in front of you, plating locked. (ward {player.shield})")]


def ability_breath(comp, player, target, foes):
    msgs = [cyan(f"{comp.name} breathes a gout of fire!")]
    for foe in [f for f in foes if active(f)]:
        result, hit = companion_hit(comp, foe, 0.6)
        msgs += hit + (apply_bleed(foe, 2) if not result["miss"] else [])
    return msgs


def ability_chill(comp, player, target, foes):
    if target.stunned:
        return []
    if roll(25 if target.is_boss else 50):
        stun(target, "is frozen by a grave chill")
        return [blue(f"{comp.name} touches {target.name}, and it freezes in place.")]
    return [dim(f"{target.title} shrugs off {comp.name}'s chill.")]


COMPANION_ABILITIES = {
    "guard": ability_guard, "snatch": ability_snatch, "distract": ability_distract, "cleave": ability_cleave,
    "volley": ability_volley, "hammerfall": ability_hammerfall, "snack": ability_snack, "roar": ability_roar,
    "tincture": ability_tincture, "glamour": ability_glamour, "ambush": ability_ambush, "bite": ability_bite,
    "spit": ability_spit, "song": ability_song, "bulwark": ability_brace, "breath": ability_breath,
    "chill": ability_chill,
}


# ---------- A round of combat ----------
def player_action(player, enemy, action, arg, foes):
    """The player's half of a round, against `enemy` (their target). Returns (acted, messages, outcome)."""
    if action == "attack":
        return True, player_strike(player, enemy)[1], None
    if action == "block":
        player.stance = "block"
        return True, ["You brace yourself."], None
    if action == "focus":
        if player.focus > 1:
            return False, ["You're already focused. Attack to use it."], None
        player.focus = player.focus_amount()
        return True, [cyan("You steady your breathing and line up your next blow.")], None
    if action in ("use", "move"):
        if action == "use":
            used, message = player.use(arg, enemy=enemy, foes=foes)
            used, msgs = used, [message]
        else:
            used, msgs = use_move(player, enemy, arg, foes)
        return used, msgs, "fled" if used and player.escaping else None
    if action == "talk":
        return talk(player, enemy)
    if action == "bribe":
        return bribe(player, enemy)
    if action == "flee":
        if enemy.is_boss:
            return False, ["There's no running from this fight."], None
        chaser = next(f for f in foes if active(f))
        msgs = ["You turn and run. It gets one more swing at you on the way out."]
        msgs += chaser.hit(player, 1, "swings")
        return True, msgs, "lost" if not player.is_alive() else "fled"
    return False, [f"Unknown action: {action}."], None


def revival_messages(player):
    """The announcement when a player cheats death, once."""
    if not player.revived:
        return []
    player.revived = False
    return [magenta(bold("You die... and get back up. Death doesn't take you this time."))]


def fight_round(player, enemy, action, arg=None, foes=None):
    """Play one round of a fight: the player's action against `enemy` (their target), the
    companion's, each enemy's turn (bosses with special rules act on them first), then per-turn
    effects. `foes` is everyone the player is fighting (just `enemy` if not given).
    `action` is "attack", "block", "focus", "use" (`arg` is the consumable), "move" (`arg` is
    the special move), "talk", "bribe" or "flee".
    Returns (messages, outcome): outcome is "won", "lost", "fled", "pacified", "bribed", "spared"
    or "persuaded" (a boss, through talk), None if the fight goes on, or "invalid" if the action
    couldn't be taken (and the round didn't happen). Talking down or paying off one enemy of
    several only takes it out of the fight."""
    foes = foes or [enemy]
    player.foes = foes
    player.stance, player.exposed, player.escaping = None, False, False
    if player.stunned:
        player.stunned = False
        msgs, outcome = [blue("You're frozen in place and can't act!")], None
    else:
        acted, msgs, outcome = player_action(player, enemy, action, arg, foes)
        if not acted:
            return msgs, "invalid"
        player.habits[action] += 1
    if outcome in ("pacified", "bribed"):
        enemy.departed, outcome = outcome, None
        player.pacified += enemy.departed == "pacified"
    if outcome:
        return msgs + revival_messages(player) + finish_fight(player, foes, enemy, outcome), outcome

    outcome = fight_outcome(player, foes)  # orbit, thorns or a supernova can hit back on your own turn
    companion = player.companion
    if not outcome and companion and companion.is_alive():
        target = enemy if active(enemy) else pick_target(foes)
        msgs.extend(companion.act(player, target, foes))
        outcome = fight_outcome(player, foes)
    if not outcome:
        for foe in [f for f in foes if active(f)]:
            msgs.extend(foe.round_start(player))
            msgs.extend(foe.phase_messages())
            for _ in range(foe.turns()):
                if active(foe) and player.is_alive():
                    msgs.extend(foe.take_turn(player))
            if not player.is_alive():
                break
        outcome = fight_outcome(player, foes)
    if not outcome:
        fighters = [(player, "You")]
        if companion and companion.is_alive():
            fighters.append((companion, companion.name))
        for fighter, name in fighters + [(f, f.title) for f in foes if active(f)]:
            effects = fighter.end_of_turn()
            if effects:
                msgs.append(f"{name} {effects}.")
        if player.rot:
            healed = player.heal(sum(f.poison for f in foes if active(f)) // 2)
            if healed:
                msgs.append(green(f"The rot feeds you. (+{healed} HP)"))
        turret_target = enemy if active(enemy) else pick_target(foes)
        if player.turret and turret_target:
            turret_target.health = max(0, turret_target.health - player.turret)
            msgs.append(yellow(f"Your turret fires at {turret_target.name} for {player.turret}."))
        outcome = fight_outcome(player, foes)
    player.exposed = False
    player.tick_cooldowns()
    player.health_history.append(player.health)
    msgs += revival_messages(player)
    for foe in foes:
        if not foe.is_alive() and not foe.announced and not foe.is_boss:
            foe.announced = True
            msgs.append(green(bold(f"{foe.title} is defeated!")))
    if outcome:
        return msgs + finish_fight(player, foes, enemy, outcome), outcome
    for foe in [f for f in foes if active(f)]:
        msgs.extend(foe.phase_messages())
        msgs.extend(foe.react(player))
    return msgs, None


def finish_fight(player, foes, enemy, outcome):
    """Last words, and anything a boss gives back when the fight ends. Returns messages."""
    msgs = enemy.final_words(outcome)
    for foe in foes:
        msgs += foe.release(player)
    return msgs


def loot_enemy(player, enemy=None, share=100):
    """Rewards for beating a minor enemy (`share` percent of the gold). Elites pay double, always
    drop a consumable, and may drop an artifact (now and then a legendary). Returns messages."""
    elite = enemy is not None and enemy.is_elite
    gold = rng.randint(*ENEMY_GOLD) * (2 if elite else 1) * share // 100
    player.gold += gold
    msgs = [yellow(f"You collect {gold} gold.")]
    if share == 100 and (elite or roll(ENEMY_DROP_CHANCE)):
        name = rng.choice(COMMON_CONSUMABLES)
        player.add_consumable(name)
        msgs.append(f"It dropped a {cyan(name)}. {CONSUMABLES[name]['description']}")
    if elite:
        theme = enemy.theme if enemy.theme in THEMES else rng.choice(THEMES)
        legendary = next((n for n, info in LEGENDARIES.items() if info["theme"] == theme), None)
        choices = [n for n in ITEMS[theme] if n not in player.artifacts]
        name = None
        if legendary and legendary not in player.artifacts and roll(ELITE_LEGENDARY_CHANCE):
            name = legendary
        elif choices and roll(ELITE_ARTIFACT_CHANCE):
            name = rng.choice(choices)
        if name:
            item = item_info(name)
            label = magenta(bold(f"the legendary {name}")) if name in LEGENDARIES else cyan(f"the {name}")
            msgs.append(f"It was carrying {label}! {item['description']}")
            msgs += synergy_messages(player.add_artifact(name, item))
    return msgs


# ---------- The advisor ----------
# It reads each move's "roles" (data.MOVE_ROLES and the move tables), so new moves need no code here.
def moves_with(player, role, ready):
    return [m for m in ready if role in MOVES[m].get("roles", ())]


def risky_now(player, move):
    roles = MOVES[move].get("roles", ())
    if "risky" in roles and player.health < player.max_health * 0.5:
        return True
    return player.blinded and "attack" in roles and "sure" not in roles  # half your swings will miss


def suggest_action(player, enemy, foes=None):
    """What the built-in advisor would do this round against `enemy`, and why.
    Returns (action, arg, reason). The hint and auto commands use it, and so does the balance simulator."""
    foes = foes or [enemy]
    crowd = sum(active(f) for f in foes)
    items = player.consumables
    ready = [m for m in player.moves() if player.move_ready(m)]
    low = player.health < player.max_health * 0.35

    if low:
        for heal in moves_with(player, "heal", ready):
            return "move", heal, f"You're low on health, and {heal} heals you without spending an item."
        if "Health Potion" in items:
            return "use", "Health Potion", "You're below a third of your health. Drink before the next hit."
        if "Hourglass" in items and len(player.health_history) >= 2 and player.health_history[-2] > player.health:
            return "use", "Hourglass", "Turn back the clock on your wounds."
        if "Brew" in ready:
            return "move", "Brew", "You're low and out of potions. Brew might make one."
        if not enemy.is_boss and player.health < player.max_health * 0.2:
            for escape in moves_with(player, "escape", ready):
                return "move", escape, "You're about to die. Get out."
            if "Smoke Bomb" in items:
                return "use", "Smoke Bomb", "You're about to die. Get out."
    if player.poison >= 8 or player.bleed >= 6:
        for cleanse in moves_with(player, "cleanse", ready):
            return "move", cleanse, f"{cleanse} clears your poison and bleeding."
        if player.poison >= 8 and "Antidote" in items:
            return "use", "Antidote", f"Poison is eating {player.poison} HP a turn. Cure it now."
        if player.bleed >= 6 and "Bandage" in items:
            return "use", "Bandage", f"You're bleeding {player.bleed} a turn, and it halves your healing. Bind it."
    if enemy.is_boss and enemy.can_be_spared():
        return "talk", None, "You know its whole story, and it's beaten. You can end this without a killing blow."
    if enemy.charging:
        if enemy.read and enemy.feinting:
            return "attack", None, "You can read it: that wind-up is a feint. Hit it while it's open."
        if "Flash Bomb" in items and not enemy.blinded:
            return "use", "Flash Bomb", "It's winding up a big attack. Blind it so it may miss."
        for answer in moves_with(player, "windup", ready):
            return "move", answer, f"It's winding up. {answer} is the best answer you have ready."
        if "Beguile" in ready and beguile_chance(player, enemy) >= 75:
            return "move", "Beguile", "It's winding up, and your charm will almost surely stop it."
        if "Ward Scroll" in items and not player.shield:
            return "use", "Ward Scroll", "It's winding up. A ward soaks up the hit."
        if enemy.is_boss and enemy.block_chance(True) >= 0.75 and "feint" in enemy.moves:
            return ("attack", None, f"{enemy.title} expects you to block, which is when it likes to feint. "
                                    "Gamble on hitting it instead.")
        return "block", None, "It's winding up a charged attack. Blocking cuts it to a quarter and sets up a counter."
    for opener in moves_with(player, "opener", ready):
        if not MOVES[opener]["cooldown"]:  # only once-a-fight buffs; a repeatable one would just waste turns
            return "move", opener, f"{opener} pays off over the whole fight. Use it early."
    if crowd >= 2:
        for move in moves_with(player, "area", ready):
            return "move", move, f"{crowd} enemies. {move} hits them all."
        if "Fire Bomb" in items:
            return "use", "Fire Bomb", f"{crowd} enemies. A fire bomb burns them all."
    if enemy.guarding:
        if player.focus == 1:
            return "focus", None, "It's guarding, so an attack would barely land. Focus now and hit twice as hard next turn."
        return "block", None, "It's guarding. Hold your focused blow: it can't guard two turns running."
    # Best sustained damage: a focused hit every other round
    if not enemy.is_boss and hit_damage(player, enemy, player.focus_amount()) * hit_chance(player, enemy) / 2 <= enemy.heal_per_turn:
        why = "It heals faster than you can hurt it."
        if talk_chance(player, enemy) >= 15:
            return "talk", None, f"{why} Try talking it down ({talk_chance(player, enemy)}%)."
        if player.gold >= bribe_cost(player, enemy):
            return "bribe", None, f"{why} Pay it {bribe_cost(player, enemy)} gold to leave."
        return "flee", None, f"{why} Run, and come back stronger or go around it."
    if enemy.is_boss and talk_chance(player, enemy) >= 35:
        if enemy.chapter < len(enemy.story):
            return ("talk", None, f"A {talk_chance(player, enemy)}% chance to draw out its story. "
                                  "If it works, it loses its next turn.")
        return ("talk", None, f"A {talk_chance(player, enemy)}% chance to persuade it. Each success weakens it, "
                              f"and {enemy.resolve} more will talk it down.")
    if not enemy.is_boss and player.health < player.max_health * 0.5:
        if talk_chance(player, enemy) >= 50:
            return "talk", None, f"You're hurt, and a {talk_chance(player, enemy)}% chance to talk it down beats bleeding."
        if player.gold >= bribe_cost(player, enemy) * 2:
            return "bribe", None, f"You're hurt and rich. {bribe_cost(player, enemy)} gold makes this fight go away."
    if player.blinded and "Eye Drops" in items:
        return "use", "Eye Drops", "You're blinded and half your swings will miss."
    for move in moves_with(player, "poison", ready):
        if enemy.poison >= 4:
            return "move", move, f"It's carrying {enemy.poison} poison. {move} doubles it."
    worth_stopping = enemy.is_boss or enemy.is_elite  # don't spend turns charming a minor monster
    for move in moves_with(player, "attack", ready) + moves_with(player, "control", ready) * worth_stopping:
        if not risky_now(player, move) and not ("control" in MOVES[move]["roles"] and enemy.stunned):
            return "move", move, f"{move} is ready, and it does more than a plain attack."
    plain = hit_damage(player, enemy)
    if player.focus == 1 and hit_damage(player, enemy, player.focus_amount()) >= 3 * plain:
        return "focus", None, f"Its armor soaks up most of a normal hit ({plain} damage). A focused blow gets through."
    return "attack", None, "Nothing special to answer. Keep up the pressure."


# ---------- Classes ----------
class Fighter:
    """Shared stats and status effects for everyone in a fight."""

    is_boss = False

    def __init__(self, health, attack, defense):
        self.max_health = health
        self.health = health
        self.attack = attack
        self.defense = defense
        self.speech = 0
        self.heal_per_turn = 0
        self.self_damage_per_turn = 0
        self.enemy_defense_down = 0
        self.poison_per_hit = 0
        self.dodge = 0
        self.blind_chance = 0
        self.pierce = 0
        self.loot_bonus = 0
        self.poison_weakness = 0
        self.nightshade = 0
        self.freeze_chance = 0
        self.lifesteal = 0
        self.crit_chance = 0
        self.thorns = 0
        self.riposte = 0
        self.berserk = 0
        self.haste = 0
        self.focus_power = 0
        self.consumable_power = 0
        self.quiet = 0
        self.trap_sense = 0
        self.rot = 0
        self.bleed_per_hit = 0
        self.sap = 0
        self.turret = 0
        self.aegis = 0
        self.chain = 0
        self.reflect = 0
        self.artisan = 0
        self.revives = 0
        self.ironclad = 0
        self.resonance = 0
        self.mechanical = 0
        self.companion_power = 0
        self.sandblind = 0
        self.constellation = 0
        self.starfall = 0
        self.gravity = 0
        self.supernova = 0
        self.orbit = 0
        self.wildcard = 0
        self.themes_carried = 0  # for constellation
        self.charging = False  # winding up a charge (or a feint); only enemies do, but orbit checks it on anyone
        self.supernova_used = False
        self.stats = set(vars(self)) - {"health", "_health", "revived", "themes_carried", "charging", "supernova_used"}
        self.damage_bonus = 0  # percent, from the player's home or bane floor
        self.resist = 0  # percent less damage taken (the Queen of Thorns, against weapons)
        self.special = None  # a boss's special rule
        # Status effects currently on this fighter
        self.poison = 0  # damage taken each turn
        self.bleed = 0  # damage taken each turn until the wound closes; halves healing
        self.bleed_turns = 0
        self.sapped = 0  # attack lost to sapping this fight
        self.blinded = 0  # attacks left that might miss
        self.grounded = 0  # turns left unable to dodge
        self.starfall_timer = 0  # turns until a starfall mark explodes
        self.starfall_damage = 0
        self.shield = 0  # a ward that absorbs damage
        self.stunned = False  # loses its next turn (frozen, charmed, staggered, or lost in memory)
        self.stun_reason = ""
        self.exposed = False  # takes extra damage this round (an Orc's rampage)
        self.guarding = False  # an enemy's guard, which weakens the player's next attack like a block

    def apply_stats(self, stats):
        for stat, amount in stats.items():
            if stat not in self.stats:
                raise ValueError(f"Unknown stat {stat!r}")
            setattr(self, stat, getattr(self, stat) + amount)
            if stat == "max_health":
                self.max_health = max(1, self.max_health)
                if amount > 0:
                    self.health += amount
                self.health = max(1, min(self.health, self.max_health))

    def heal(self, amount):
        """Heal up to max health (half as much while bleeding). Returns how much was healed."""
        amount = max(0, amount) // (2 if self.bleed else 1)
        before = self.health
        self.health = min(self.max_health, self.health + amount)
        return self.health - before

    def round_start(self, player):
        """A boss's special rule, before its turn. Returns messages."""
        return []

    def turns(self):
        """How many turns it takes this round."""
        return 1

    def release(self, player):
        """Anything it gives back when the fight ends. Returns messages."""
        return []

    def end_of_turn(self):
        """Apply per-turn effects. Returns a message describing what happened, or ''."""
        msgs = []
        healed = self.heal(self.heal_per_turn)  # ground items reduce healing but never turn it into damage
        if healed:
            msgs.append(green(f"healed {healed}"))
        if self.self_damage_per_turn > 0:
            self.health = max(0, self.health - self.self_damage_per_turn)
            msgs.append(red(f"burned for {self.self_damage_per_turn}"))
        if self.poison:
            poison = self.poison * (100 + self.poison_weakness) // 100
            self.health = max(0, self.health - poison)
            if poison:
                msgs.append(magenta(f"took {poison} poison damage"))
            self.poison = max(0, self.poison - POISON_DECAY)
        if self.bleed:  # unlike poison, it doesn't fade: it stops all at once when the wound closes
            self.health = max(0, self.health - self.bleed)
            msgs.append(red(f"bled for {self.bleed}"))
            self.bleed_turns -= 1
            if self.bleed_turns <= 0:
                self.bleed = 0
        if self.starfall_timer:
            self.starfall_timer -= 1
            if not self.starfall_timer:
                self.health = max(0, self.health - self.starfall_damage)
                msgs.append(yellow(f"was struck by a falling star for {self.starfall_damage}"))
        if self.grounded:
            self.grounded -= 1
        return ", ".join(msgs)

    def is_alive(self):
        return self.health > 0


# Stats an artifact upgrade never grows: switches rather than amounts, and extra lives.
UPGRADE_SKIP = {"wildcard", "nightshade", "rot", "gravity", "revives", "mechanical", "sandblind"}
DRAWBACKS = {"self_damage_per_turn", "poison_weakness"}  # bigger is worse


def upgrade_bonus(stats):
    """What one upgrade level adds to an artifact: half of each benefit (rounded up), none of the drawbacks."""
    return {stat: math.ceil(abs(amount) / 2) * (1 if amount > 0 else -1) for stat, amount in stats.items()
            if stat not in UPGRADE_SKIP and (amount > 0) != (stat in DRAWBACKS)}


class Player(Fighter):
    @property
    def health(self):
        return self._health

    @health.setter
    def health(self, value):
        """Dropping to 0 spends a revive (a Revenant, or a cheat-death artifact) if there's one left."""
        if value <= 0 < getattr(self, "_health", 1) and self.revives > 0:
            self.revives -= 1
            self.revived = True
            value = max(1, self.max_health * REVIVE_HEALTH // 100)
        self._health = value

    def __init__(self, race="Human"):
        self.revives, self.revived = 0, False  # read by the health setter before Fighter sets up stats
        super().__init__(PLAYER_HEALTH, PLAYER_ATTACK, PLAYER_DEFENSE)
        self.speech = PLAYER_SPEECH
        self.race = race
        self.affinity, self.bane = RACES[race].get("affinity"), RACES[race].get("bane")
        self.depth = 0  # the floor you're on, from 0; second race moves unlock deeper down
        self.floor_theme = None
        self.attuned = []  # themes you're attuned to
        self.foes = []  # everyone in the current fight
        self.health_history = []  # your health at the end of each round, for the Hourglass
        # What you've done this run, for the secret floors
        self.altars = self.shards = self.quiet_floors = self.pacified = self.favors = 0
        self.artifacts = {}
        self.artifact_levels = Counter()  # artifact -> times upgraded
        self.consumables = {}  # name -> count
        self.gold = 0
        self.synergies = []
        self.code_words = {}  # position in the star code -> word
        self.habits = Counter()  # every fight action you've taken this run, for the bosses to comment on
        self.tells = {True: [0, 0], False: [0, 0]}  # [turns, blocks] every monster saw, split by its wind-up
        self.upgrades = Counter()  # merchant upgrades bought, which makes the next one pricier
        self.heard_rumor = False  # a monster you talked down told you about the final guardian
        self.companion = None
        # Fight-only state, reset by start_fight()
        self.focus = 1  # multiplier on your next attack
        self.stance = None  # this round: "block", "bulwark", "bash" or "evade"
        self.escaping = False  # this round's action gets you out of the fight
        self.cooldowns = {}  # move -> rounds until it's ready
        self.spent = set()  # once-per-fight moves already used
        self.fight_buffs = Counter()  # stats gained for this fight only
        self.apply_stats(RACES[race]["stats"])
        for item in RACES[race].get("start_items", []):
            self.add_consumable(item)

    def start_fight(self):
        self.focus, self.stance, self.exposed, self.escaping = 1, None, False, False
        self.cooldowns, self.spent = {}, set()
        self.supernova_used = False  # once per fight
        self.health_history = [self.health]
        self.shield = max(self.shield, self.aegis)  # wards that rise at the start of every fight
        if self.sandblind and not self.mechanical:  # your own sand gets in your eyes
            self.blinded = max(self.blinded, 1)
        if self.companion:
            self.companion.wait = 0

    def end_fight(self):
        self.apply_stats({stat: -amount for stat, amount in self.fight_buffs.items()})
        self.fight_buffs.clear()
        self.attack += self.sapped  # sapped strength comes back after the fight
        self.sapped = 0
        self.focus, self.stance, self.exposed, self.escaping = 1, None, False, False
        self.cooldowns, self.spent = {}, set()
        self.starfall_timer = self.grounded = 0
        self.stunned = False
        self.foes = []

    def enter_floor(self, theme, depth):
        """Arrive on a floor: your race fights better on its home theme and worse on its bane.
        Returns the special moves this floor unlocked."""
        before = set(self.moves())
        self.floor_theme, self.depth = theme, depth
        self.damage_bonus = AFFINITY_BONUS if theme == self.affinity else -BANE_PENALTY if theme == self.bane else 0
        return [m for m in self.moves() if m not in before]

    def buff_for_fight(self, stats):
        self.apply_stats(stats)
        self.fight_buffs.update(stats)

    def focus_amount(self):
        return FOCUS_MULTIPLIER + self.focus_power / 100

    def moves(self):
        """Your special moves: your race's (the second from the third floor on), plus one for each synergy."""
        return [name for name, move in MOVES.items()
                if move["source"] in (self.race, *self.synergies) and move.get("depth", 0) <= self.depth]

    def move_ready(self, name):
        return name not in self.spent and not self.cooldowns.get(name)

    def tick_cooldowns(self):
        self.cooldowns = {name: wait - 1 for name, wait in self.cooldowns.items() if wait > 1}

    def discount(self):
        """Percent off merchant prices and bribes, from speech."""
        return min(MAX_DISCOUNT, max(0, self.speech) // 3)

    def add_artifact(self, name, item):
        """Add an artifact. Returns the names of any synergies it unlocked."""
        self.artifacts[name] = item
        self.apply_stats(item["stats"])
        owned = {ITEM_THEME[n] for n in self.artifacts}
        self.themes_carried = len(owned)
        unlocked = []
        for syn_name, syn in SYNERGIES.items():
            missing = set(syn["themes"]) - owned
            if syn_name not in self.synergies and (not missing or (self.wildcard and len(missing) == 1)):
                self.synergies.append(syn_name)
                self.apply_stats(syn["stats"])
                unlocked.append(syn_name)
        theme = ITEM_THEME[name]
        if theme in ATTUNEMENTS and theme not in self.attuned and \
                sum(ITEM_THEME[n] == theme for n in self.artifacts) >= ATTUNE_AT:
            self.attuned.append(theme)
            self.apply_stats(ATTUNEMENTS[theme]["stats"])
            unlocked.append(f"{theme} Attunement")
        return unlocked

    def can_upgrade(self, name):
        return name in self.artifacts and self.artifact_levels[name] < MAX_ARTIFACT_LEVEL and \
            bool(upgrade_bonus(self.artifacts[name]["stats"]))

    def upgrade_artifact(self, name):
        """Temper an artifact one level. Returns (upgraded, message)."""
        if name not in self.artifacts:
            return False, f"You don't have the {name}."
        if not self.can_upgrade(name):
            return False, f"The {name} can't be improved any further."
        bonus = upgrade_bonus(item_info(name)["stats"])
        self.apply_stats(bonus)
        self.artifact_levels[name] += 1
        return True, (f"The {cyan(name)} glows hotter. (+{self.artifact_levels[name]}: "
                      + ", ".join(f"{k} {v:+}" for k, v in bonus.items()) + ")")

    def add_consumable(self, name):
        self.consumables[name] = self.consumables.get(name, 0) + 1

    def use(self, name, enemy=None, floor=None, room=None, foes=None):
        """Use a consumable. Returns (used, message); nothing is spent if used is False.
        Pass `enemy` (and `foes`) during a fight, or `floor` and `room` while exploring."""
        if not self.consumables.get(name):
            return False, f"You don't have a {name}."
        used, message = CONSUMABLE_EFFECTS[name](self, enemy, floor, room, foes)
        if used:
            self.consumables[name] -= 1
            if not self.consumables[name]:
                del self.consumables[name]
        return used, message


class Companion(Fighter):
    """A wanderer who fights beside you, uses an ability when it helps, and tells you their story."""

    def __init__(self, name):
        info = COMPANIONS[name]
        super().__init__(info["health"], info["attack"], info["defense"])
        self.name = self.title = name
        self.race = info["race"]
        self.ability = info["ability"]
        self.story = info["story"]
        self.chapter = 0  # chapters told so far
        self.chapter_ready = False  # a new chapter waits for the next quiet moment (one per floor)
        self.bonded = False
        self.wait = 0  # rounds until the ability is ready
        self.boost = 0  # percent more damage, from a Dogfolk's companion_power

    def act(self, player, target, foes):
        """The companion's turn: its ability if it's ready and useful, otherwise an attack. Returns messages."""
        self.boost = player.companion_power
        if self.wait:
            self.wait -= 1
        else:
            msgs = COMPANION_ABILITIES[self.ability](self, player, target, foes)
            if msgs:
                self.wait = COMPANION_COOLDOWN - self.bonded
                return msgs
        return companion_hit(self, target)[1]

    def new_floor(self):
        """Travel one floor further together: grow stronger, get back up, and have a chapter to tell."""
        msgs = []
        self.apply_stats(COMPANION_GROWTH)
        if not self.is_alive():
            self.health = self.max_health // 2
            msgs.append(cyan(f"{self.name} is back on their feet."))
        self.poison = self.blinded = 0
        self.chapter_ready = self.chapter < len(self.story)
        return msgs

    def tell(self):
        """The next chapter of their story, if one is ready. Returns messages."""
        if not self.chapter_ready:
            return [dim(f"{self.name} has nothing more to say right now. Maybe on the next floor.")
                    if self.chapter < len(self.story) else dim(f"{self.name} smiles. You know each other well by now.")]
        self.chapter_ready = False
        msgs = [blue(f'{self.name}: "{self.story[self.chapter]}"')]
        self.chapter += 1
        if self.chapter == len(self.story):
            self.bonded = True
            self.apply_stats(COMPANION_BOND)
            msgs += [magenta(COMPANIONS[self.name]["bond"]),
                     magenta(bold(f"You and {self.name} are bonded. ({self.name} grows stronger, "
                                  "and their ability comes back sooner.)"))]
        else:
            msgs.append(dim(f"(Story {self.chapter}/{len(self.story)})"))
        return msgs


ENEMY_MOVES = ("attack", "charge", "guard")
BOSS_MOVES = ENEMY_MOVES + ("feint",)
STRIKES = {"attack": 1, "release": CHARGE_MULTIPLIER, "feint_strike": FEINT_MULTIPLIER}
WINDUPS = {"charge": "release", "feint": "feint_strike"}  # a wind-up's only follow-up


class Enemy(Fighter):
    """A monster that plans its moves and learns the player's habits. Bosses build on this."""

    def __init__(self, data, scale=1.0, moves=ENEMY_MOVES, lookahead=ENEMY_LOOKAHEAD):
        """`scale` multiplies health, attack and healing, so enemies grow tougher on deeper floors.
        (Healing scales too: at full strength, a healer can out-heal a fresh adventurer forever.)"""
        super().__init__(round(data["health"] * scale), round(data["attack"] * scale), data["defense"])
        self.rename(data["name"])
        self.intro = data["intro"]
        self.apply_stats(data["stats"])
        self.heal_per_turn = round(self.heal_per_turn * scale)
        self.themes_carried = len(THEMES)  # enemies draw on every theme, for constellation
        self.theme = None  # the floor it came from, for elite loot
        self.is_elite = False
        self.moves = moves
        self.lookahead = lookahead
        self.policy = None  # another planner to use instead of expectimax: policy(enemy, player, stance) -> move
        self.feinting = False  # the current wind-up is a feint (the player can't tell unless it's been read)
        self.read = False  # the player understands it well enough to tell feints from charges
        self.last_move = None
        self.talks = 0  # times the player has tried to talk it down
        self.departed = None  # "pacified" or "bribed" once it has left the fight
        self.announced = False  # its defeat has been announced
        self.cowed = 0  # times a companion's roar has weakened it
        self.lines = {}  # event -> what it says (bosses only)
        self.said = set()
        # Opponent model: how often the player has blocked, split by whether this enemy was winding up
        self.turns_seen = {True: 0, False: 0}
        self.blocks_seen = {True: 0, False: 0}
        self.remarks_made = set()

    def rename(self, name):
        self.name = name
        self.title = cap(name)  # for the start of a sentence

    def make_elite(self, affix):
        """Turn this monster into an elite with the given ELITE_AFFIXES trait."""
        self.is_elite = True
        self.rename(f"the {affix} {self.name.removeprefix('the ')}")
        self.max_health = self.health = round(self.max_health * ELITE_HEALTH)
        self.apply_stats(ELITE_AFFIXES[affix])
        self.intro += f" It is bigger than the others, and {affix.lower()}."

    # --- Talking ---
    def say(self, event):
        """A line for `event`, the first time it happens. Returns a list of 0 or 1 messages."""
        line = self.lines.get(event)
        if not line or event in self.said:
            return []
        self.said.add(event)
        return [red(f'{self.title}: "{line}"')]

    def react(self, player):
        """Lines for the state of the fight, said once each."""
        msgs = []
        if player.health <= player.max_health * 30 // 100:
            msgs += self.say("player_low")
        if self.health <= self.max_health * 20 // 100:
            msgs += self.say("boss_low")
        return msgs

    def final_words(self, outcome):
        events = {"won": "boss_defeated", "lost": "player_defeated", "spared": "spared", "persuaded": "persuaded"}
        return self.say(events[outcome]) if outcome in events else []

    def check_phase_two(self):
        """Minor enemies have only one phase. Bosses override this."""
        return None

    def phase_messages(self):
        text = self.check_phase_two()
        return [red(bold(f"\n{text}"))] + self.say("phase_two") if text else []

    # --- Learning ---
    def block_chance(self, charging):
        """The enemy's current estimate of how likely you are to block. It starts at the fixed
        guess, worth PRIOR_WEIGHT turns, and moves toward what it has actually seen you do."""
        prior = PLAYER_BLOCK_IF_CHARGING if charging else PLAYER_BLOCK_OTHERWISE
        return (self.blocks_seen[charging] + prior * PRIOR_WEIGHT) / (self.turns_seen[charging] + PRIOR_WEIGHT)

    def observe(self, player_blocked):
        """Learn from the player's choice this round. Returns a remark the first time a habit becomes clear."""
        charging = self.charging
        self.turns_seen[charging] += 1
        self.blocks_seen[charging] += player_blocked
        if self.turns_seen[charging] < INSIGHT_MIN:
            return None
        chance = self.block_chance(charging)
        if charging and chance >= 0.75:
            remark = ("guard", f"{self.title} has noticed you always brace for its charged attacks.")
        elif charging and chance <= 0.3:
            remark = ("reckless", f"{self.title} has noticed you never brace for its charged attacks.")
        elif not charging and chance >= 0.5:
            remark = ("turtle", f"{self.title} has noticed how often you hide behind your guard.")
        else:
            return None
        if remark[0] in self.remarks_made:
            return None
        self.remarks_made.add(remark[0])
        return remark[1]

    # --- Planning ---
    def legal_moves(self, pending=None):
        """Moves it may make now (or after `pending`, a move carried over from the turn before)."""
        last = pending if pending is not None else self.last_move
        return [m for m in self.moves if not (m == "guard" and last == "guard")]

    def plan(self, player, stance):
        """Choose this turn's move. `stance` is what the player did this round: "block", "evade" or None."""
        if self.policy:
            return self.policy(self, player, stance)
        return self.expectimax(player, stance)

    # --- Expectimax ---
    # The enemy alternates between choosing its best move (a max node) and the player's
    # response, which it can't control (a chance node). It predicts the player's blocks with
    # block_chance(), which learns from the fight, and uses expected values instead of rolling dice.
    # Its moves: attack; charge (wind up, then hit for triple); feint (looks exactly like a charge,
    # then strikes past a block); guard (weakens the player's next attack, never twice in a row).
    # Besides raw damage it accounts for poison (its own stacks and their decay), your ward, your
    # focus, crits, thorns and riposte, its own lifesteal and freezing, your supernova, your orbit,
    # its gravity, and your starfall marks. (Each of these had to be written in by hand: the Monte
    # Carlo planner in mcts.py gets them all for free by simulating the real rules.)
    def expectimax(self, player, stance):
        stance = "block" if stance in BLOCKING_STANCES else stance or None
        state = (player.health + player.shield, self.blinded, player.grounded > 0, player.poison,
                 bool(player.supernova) and not player.supernova_used, player.focus)
        scores = {move: self.move_value(player, state, move, stance, self.lookahead) for move in self.legal_moves()}
        return max(scores, key=scores.get)  # ties go to the earliest move, "attack"

    def move_value(self, player, state, move, stance, depth):
        """Value to the enemy of making `move` now, plus the best it can expect afterward.
        `state` is what it tracks about the future: (your HP, its own blind turns, whether you're
        pinned by gravity, your poison, whether your supernova is still unused, your focus)."""
        hp, blinded, grounded, poison, nova, focus = state
        value = 0
        if move in STRIKES:
            blocked = stance == "block" and move != "feint_strike"
            dodge = 0 if grounded else min(max(0, player.dodge), DODGE_CAP) / 100
            chance = 0 if stance == "evade" else 1 - dodge
            if blinded:
                chance *= 1 - BLIND_MISS_CHANCE / 100
                blinded -= 1
            dmg = hit_damage(self, player, STRIKES[move], blocked)
            value = chance * dmg
            if dmg >= hp:
                value += chance * KILL_BONUS
            elif nova and hp - dmg <= player.max_health * SUPERNOVA_AT / 100:
                # This hit would set off your supernova, which blasts the attacker
                value -= chance * BOSS_SELF_DAMAGE_WEIGHT * max(1, player.attack) * player.supernova / 100
                nova = False
            if blocked and player.orbit:  # your orbit reflects part of a blocked hit
                value -= chance * BOSS_SELF_DAMAGE_WEIGHT * dmg * player.orbit / 100
            # Its lifesteal heals it, your thorns hurt it, a dodge invites your riposte, and a freeze buys a free round
            value += chance * BOSS_SELF_DAMAGE_WEIGHT * dmg * self.lifesteal / 100
            value -= chance * BOSS_SELF_DAMAGE_WEIGHT * player.thorns
            if player.riposte and stance != "evade":
                value -= dodge * BOSS_SELF_DAMAGE_WEIGHT * hit_damage(player, self, player.riposte / 100)
            value += chance * self.freeze_chance / 100 * hit_damage(self, player) / 2
            poison = min(POISON_CAP, poison + chance * self.poison_per_hit)
            grounded = grounded or bool(self.gravity)
            hp -= chance * dmg
        # End of the round: your poison ticks, then wears off a little
        tick = poison * (100 + player.poison_weakness) / 100
        value += tick
        if 0 < hp <= tick:
            value += KILL_BONUS
        hp = max(1, hp - tick)
        poison = max(0, poison - POISON_DECAY)
        pending = move if move in ("charge", "feint", "guard") else None
        return value + self.round_value(player, (hp, blinded, grounded, poison, nova, focus), pending, depth - 1)

    def round_value(self, player, state, pending, depth):
        """Expected value of the next round: the player blocks or attacks (chance), then the enemy
        moves (max). `pending` is the enemy's move from last turn if it carries over: a wind-up
        ("charge" or "feint", which look the same to you) or "guard"."""
        if depth <= 0:
            return 0
        focus = state[-1]
        p_block = self.block_chance(pending in WINDUPS)
        loss = hit_chance(player, self) * hit_damage(player, self, focus, blocking=pending == "guard")
        loss *= 1 + player.crit_chance * (CRIT_MULTIPLIER - 1) / 100
        if player.starfall and not self.starfall_timer:
            # A starfall mark explodes later; spread its damage over the rounds it takes
            loss += hit_chance(player, self) * max(1, player.attack) * player.starfall / 100 / (STARFALL_DELAY + 1)
        moves = [WINDUPS[pending]] if pending in WINDUPS else self.legal_moves(pending or "")
        total = 0
        # Blocking keeps your focus for later (and blocking a real charge focuses you); attacking spends it
        block_focus = player.focus_amount() if pending == "charge" else focus
        for stance, p, next_focus in (("block", p_block, block_focus), (None, 1 - p_block, 1)):
            next_state = state[:-1] + (next_focus,)
            best = max(self.move_value(player, next_state, move, stance, depth) for move in moves)
            if stance is None:
                best -= BOSS_SELF_DAMAGE_WEIGHT * loss
            total += p * best
        return total

    # --- Acting ---
    def hit(self, player, multiplier, label, ignore_block=False):
        """Attack the player. Returns messages."""
        if player.stance == "evade":
            return [cyan(f"{self.title} {label}, but you're already out of the way!")]
        blocking = player.stance in BLOCKING_STANCES and not ignore_block
        result = strike(self, player, multiplier, blocking)
        if result["miss"] == "blind":
            return [blue(f"{self.title} {label}, but blinded, it misses you completely.")]
        if result["miss"] == "dodge":
            return [cyan(f"{self.title} {label}, but you dodge out of the way!")] + extra_messages(result, self.name, "you")
        msgs = [red(f"{self.title} {label} for {result['dealt']} damage{' (blocked)' if blocking else ''}.")]
        if player.stance == "bulwark" and blocking:
            back = max(1, int(max(1, self.attack) * multiplier)) * BULWARK_REFLECT // 100
            self.health = max(0, self.health - back)
            msgs.append(cyan(f"Your bulwark throws {back} damage back at {self.name}."))
        if result["poison"]:
            msgs.append(magenta(f"Venom seeps into you. Poison: {result['poison']}/turn."))
        if result["blinded"]:
            msgs.append(blue("Darkness floods your eyes. You are blinded!"))
        return msgs + extra_messages(result, self.name, "you")

    def hit_companion(self, companion):
        result = strike(self, companion)
        if result["miss"]:
            return [dim(f"{self.title} swings at {companion.name} and misses.")]
        msgs = [red(f"{self.title} attacks {companion.name} for {result['dealt']}.")]
        msgs += extra_messages(result, self.name, companion.name)
        if not companion.is_alive():
            msgs.append(red(bold(f"{companion.name} is knocked out until the next floor!")))
        return msgs

    def take_turn(self, player):
        """The enemy acts, after seeing what the player did this round. Returns messages."""
        msgs = []
        charging, defending = self.charging, player.stance is not None
        remark = self.observe(defending)
        player.tells[charging][0] += 1
        player.tells[charging][1] += defending
        if remark:
            msgs += [dim(remark)] + self.say("habit")
        self.guarding = False
        if self.stunned:
            wasted = " Its wind-up is wasted." if self.charging else ""
            self.stunned = self.charging = self.feinting = False
            self.last_move = None
            return msgs + [blue(f"{self.title} {self.stun_reason or 'is stunned'} and loses its turn.{wasted}")]

        if self.charging:
            feint, self.charging, self.feinting = self.feinting, False, False
            self.last_move = None
            if feint:
                label = ("was only feinting, and strikes right past your guard"
                         if player.stance in BLOCKING_STANCES else "turns its feint into a quick strike")
                return msgs + self.hit(player, FEINT_MULTIPLIER, label, ignore_block=True)
            msgs += self.hit(player, CHARGE_MULTIPLIER, "unleashes its charged attack")
            if player.stance in BLOCKING_STANCES and player.is_alive():
                player.focus = player.focus_amount()  # a well-read block sets up the counter
                msgs.append(cyan("You turn the blow aside and line up a counter. (focused)"))
                if player.stance == "bash" and self.is_alive():
                    stun(self, "is still reeling from your shield bash")
                    msgs.append(blue(f"Your shield bash staggers {self.name}! It will lose its next turn."))
            return msgs

        move = self.last_move = self.plan(player, player.stance)
        if move in WINDUPS:
            self.charging, self.feinting = True, move == "feint"
            msg = yellow(f"{self.title} gathers its strength for a devastating attack...")
            if self.read:
                msg += dim(" (You can read it: it's a feint.)" if self.feinting else " (You can read it: it's real.)")
            return msgs + [msg]
        if move == "guard":
            self.guarding = True
            why = " It saw you lining up a big hit." if player.focus > 1 else ""
            return msgs + [cyan(f"{self.title} raises its guard.{why}")]
        companion = player.companion
        if companion and companion.is_alive() and roll(COMPANION_TARGET_CHANCE):
            return msgs + self.hit_companion(companion)
        return msgs + self.hit(player, 1, "attacks")


def make_monster(data, scale, theme=None, affix=None):
    """A minor enemy from `data` (an ENEMIES entry), made elite if `affix` is given."""
    monster = Enemy(data, scale)
    monster.theme = theme
    if affix:
        monster.make_elite(affix)
    return monster


class Boss(Enemy):
    """A final guardian. `key` is a BOSSES key: a theme for its first boss, "<theme>:alt" for its
    second, or a secret floor. Secret bosses have a special rule:
      devour   (Hungering Deep) swallows one of your artifacts every few rounds, until the fight ends
      mirror   (Mirror)         copies your build, and knows your habits as well as you do
      chronos  (Chronos)        acts twice every few rounds, and once turns back its own wounds
      court    (Fae Court)      shrugs off half of any weapon; answered riddles make it easier to talk to
      heart    (Dungeon Heart)  becomes a different theme's boss every few rounds"""
    is_boss = True

    def __init__(self, key, lines=None, player=None):
        data = BOSSES[key]
        super().__init__(data, moves=BOSS_MOVES, lookahead=BOSS_LOOKAHEAD)
        self.key = key
        self.theme = data["theme"]
        self.special = data.get("special")
        self.phase_data = data["phase_two"]
        self.in_phase_two = False
        self.story = data["story"]
        self.chapter = 0  # chapters of its story told so far
        self.resolve = PERSUADE_CHECKS  # persuasions left before it stands aside
        self.lines = lines or {}
        self.rounds = 0
        self.devoured = []  # artifacts it has swallowed
        self.history = []  # its health each round (for the Timekeeper's rewind)
        self.rewound = False
        self.shift = {}  # the theme stats the Dungeon Heart is wearing
        if self.special == "mirror" and player:
            self.reflect_player(player)
        if self.special == "court":
            self.resist = COURT_RESIST
            # the Queen is hard to persuade: two more successes than other bosses, one fewer per riddle answered
            self.resolve = max(1, PERSUADE_CHECKS + 2 - (player.favors if player else 0))

    def reflect_player(self, player):
        """Become the player: every stat they have, and a little more health."""
        for stat in self.stats:
            setattr(self, stat, getattr(player, stat))
        self.revives = 0
        self.max_health = self.health = round(player.max_health * 1.1)
        self.attack = max(self.attack, 10)
        self.damage_bonus = 0

    def round_start(self, player):
        """Its special rule, before its turn each round. Returns messages."""
        self.rounds += 1
        msgs = []
        if self.special == "devour" and self.rounds % DEVOUR_EVERY == 0:
            edible = [name for name in player.artifacts if name not in self.devoured]
            if edible:
                name = rng.choice(edible)
                player.apply_stats({k: -v for k, v in item_info(name)["stats"].items()})
                self.devoured.append(name)
                self.attack += 3
                msgs.append(red(bold(f"{self.title} swallows your {name}! Its power is gone, and the Hunger grows. "
                                     "(until the fight ends)")))
        elif self.special == "heart" and self.rounds % HEART_SHIFT_EVERY == 1:
            self.apply_stats({k: -v for k, v in self.shift.items()})
            theme = rng.choice(THEMES)
            self.shift = dict(BOSSES[theme]["stats"])
            self.apply_stats(self.shift)
            msgs.append(magenta(bold(f"The Heart beats, and the chamber becomes {theme}! It fights like "
                                     f"{BOSSES[theme]['name']} now.")))
        elif self.special == "chronos":
            self.history.append(self.health)
            if not self.rewound and len(self.history) >= 4 and self.health < self.max_health * 0.4:
                self.rewound = True
                self.health = self.history[-4]
                msgs.append(magenta(bold(f"{self.title} turns its own hands back. Its wounds unhappen! "
                                         f"({self.health} HP)")))
        return msgs

    def turns(self):
        return 2 if self.special == "chronos" and self.rounds % CHRONOS_DOUBLE_EVERY == 0 else 1

    def release(self, player):
        if not self.devoured:
            return []
        for name in self.devoured:
            player.apply_stats(item_info(name)["stats"])
        names, self.devoured = ", ".join(self.devoured), []
        return [cyan(f"The Hunger's grip loosens, and everything it swallowed comes back to you: {names}.")]

    def learn_from(self, player):
        """Start the fight knowing what its servants saw of the player's blocking, discounted so
        the fight itself still counts for more (your Reflection trusts it completely).
        Returns a message saying so, or None."""
        if not any(turns for turns, _ in player.tells.values()):
            return None
        weight = 1 if self.special == "mirror" else BOSS_MEMORY_WEIGHT
        for charging, (turns, blocks) in player.tells.items():
            if turns:
                scale = weight * min(1, BOSS_MEMORY_CAP / turns)
                self.turns_seen[charging] = turns * scale
                self.blocks_seen[charging] = blocks * scale
        return (f"{self.title} has been watching you through its servants. It expects you to block "
                f"{self.block_chance(True):.0%} of its wind-ups and {self.block_chance(False):.0%} of other turns.")

    def check_phase_two(self):
        """Enter the second phase once health drops low enough. Returns its message the first time, else None."""
        if self.in_phase_two or not self.is_alive() or self.health > self.max_health * PHASE_TWO_AT / 100:
            return None
        self.in_phase_two = True
        self.apply_stats(self.phase_data["stats"])
        return self.phase_data["text"]

    def can_be_spared(self):
        return self.chapter >= len(self.story) and self.health <= self.max_health * SPARE_AT / 100

    def listen(self, player):
        """The player talks to the boss. Speech can draw out the next chapter of its story, which
        costs it its next turn; the last chapter lowers its defense and gives away its feints.
        Once you know the whole story, talking to it when it's beaten down spares it (mercy), and
        at any other health, each successful talk weakens it until it stands aside (talked down).
        Returns (acted, messages, outcome)."""
        if self.can_be_spared():
            return True, [green(f"You lower your weapon and speak to {self.name} one last time, "
                                "about everything it has told you.")], "spared"
        if self.chapter >= len(self.story):
            return self.persuade(player)
        chance = talk_chance(player, self)
        if not roll(chance):
            return True, [f"You try to reach {self.name}, but it won't hear it. ({chance}% chance)"] + self.say("talk_fail"), None
        text = self.story[self.chapter]
        self.chapter += 1
        stun(self, "stares into the distance, lost in memory,")
        msgs = [blue(f'{self.title} hesitates. "{text}"'),
                dim(f"Lost in memory, it will lose its next turn. (Story {self.chapter}/{len(self.story)})")]
        if self.chapter == len(self.story):
            self.read = True
            drop = self.defense * STORY_DEFENSE_DROP // 100
            self.defense -= drop
            msgs.append(magenta(bold(f"You understand {self.name} now. Its defense drops by {drop}, "
                                     "and you can tell its feints from its real charges.")))
            msgs.append(dim(f"Keep talking to persuade it to stand aside ({PERSUADE_CHECKS} times), "
                            f"or beat it below {SPARE_AT}% health and talk to spare it."))
        return True, msgs, None

    def persuade(self, player):
        """Argue the boss out of fighting. Returns (acted, messages, outcome)."""
        chance = talk_chance(player, self)
        if not roll(chance):
            return True, [f"{self.title} hears you out, then shakes its head. ({chance}% chance)"], None
        self.resolve -= 1
        if not self.resolve:
            return True, [green(f"You make your case one last time, and {self.name} has no answer left.")], "persuaded"
        done = PERSUADE_CHECKS - self.resolve
        drop = self.attack * PERSUADE_ATTACK_DROP // 100
        self.attack -= drop
        argument = PERSUASIONS[(done - 1) % len(PERSUASIONS)].format(name=self.name)
        return True, [blue(argument),
                      dim(f"Its heart isn't in the fight: attack -{drop}. "
                          f"({done}/{PERSUADE_CHECKS} to talk it down)")], None
