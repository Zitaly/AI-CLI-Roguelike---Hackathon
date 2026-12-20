"""The dungeon: rooms (with their events), floor maps (with the compass's pathfinding) and whole runs."""

from collections import deque

from settings import (
    ALTAR_COST, AMBUSH_CHANCE_PER_SEARCH, ARTIFACT_PRICE, ARTIFACT_UPGRADE_PRICE, BLIND_TURNS, CHEST_GOLD,
    CHEST_TRAP_DAMAGE, CODE_LENGTH, CODE_WORDS, COMPANION_GROWTH, COMPANION_PRICE, COMPANION_TALK_BASE,
    CONSUMABLE_CHANCE, DODGE_CAP, ELITE_CHANCE, ELITE_CHANCE_PER_FLOOR, ENEMY_CHANCE, ENEMY_SCALE_PER_FLOOR,
    ENEMY_SCALE_START, EVENT_CHANCE, EXTRA_DOOR_CHANCE, FOUNTAIN_COST, FRAGMENT_CHANCE, GOLD_CHANCE, GOLD_FIND,
    ITEM_CHANCE, ITEM_CHANCE_DROP, MAX_FLOORS, MAX_ROOMS, MERCHANT_CHANCE, MIMIC_CHANCE, MIN_FLOORS, MIN_ROOMS,
    NOISE_AFTER_AMBUSH, PACK_CHANCE, POISON_CAP, QUIET_SEARCHES, ROOM_TURNS, SHRINE_CHANCE, SHRINE_HEAL,
    SMASH_NOISE, STELLAR, STELLAR_BOSS_ROOM, STELLAR_CHANCE, STELLAR_LAYOUT, TALK_BASE, THEMES, TRAP_CHANCE,
    TRAP_DAMAGE, TRAVELER_GOLD, UPGRADE_MARKUP, rng,
    ALTARS_FOR_DEEP, CHRONOS, DUNGEON_HEART, FAE_COURT, HARD_ELITE_BONUS, HUNGERING_DEEP, KIN_DISCOUNT,
    LEGENDARY_CHANCE, MIRROR, MIRROR_SHARDS, PACIFIED_FOR_COURT, QUIET_FLOORS_FOR_CHRONOS, SECRET_THEMES,
    SPECIALTY_DISCOUNT,
)
from colors import blue, bold, cyan, dim, green, magenta, red, yellow
from data import (
    ALT_ENEMIES, BOSSES, COMMON_CONSUMABLES, COMPANIONS, CONSUMABLES, ELITE_AFFIXES, ENEMIES, EVENTS,
    FALLBACK_DESCRIPTIONS, HAZARDS, ITEM_THEME, ITEMS, LEGENDARIES, MERCHANTS, MIMIC, RIDDLES, THEME_BOSSES,
    TRAP_TEXT, UPGRADES, fallback_taunt, item_info,
)
from dialogue import companion_greeting, traveler_thanks
from gemini import describe_dungeon
from combat import Companion, apply_bleed, discounted, make_monster, roll, synergy_messages

STATIC_THEMES = [STELLAR] + SECRET_THEMES  # final floors with a fixed layout and no monsters

EVENT_KINDS = ["altar", "fountain", "traveler", "chest", "forge", "campfire", "campfire"]  # campfires twice as common


def format_stats(stats):
    return ", ".join(f"{k} {v:+}" for k, v in stats.items())


DIRECTIONS = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
OPPOSITE = {"north": "south", "south": "north", "east": "west", "west": "east"}


class Room:
    def __init__(self, pos, isexitroom=False, isbossroom=False):
        self.pos = pos  # (x, y) on the floor's grid; north is -y
        self.neighbors = {}  # direction -> Room
        self.visited = False
        self.turncount = 0 if isbossroom else ROOM_TURNS
        self.itemchance = ITEM_CHANCE
        self.isexitroom = isexitroom
        self.isbossroom = isbossroom
        self.kind = "normal"  # or "trap", "shrine", "merchant", "event"
        self.used = False  # a trap gone off, a shrine prayed at, a merchant already met, or an event resolved
        self.enemies = []  # monsters in the room, fought when you walk in
        self.fragment = None  # (position, word) if part of the star code is hidden here
        self.stock = None  # the artifact a merchant has for sale, until someone buys it
        self.event = None  # an EVENTS key, for an event room
        self.companion = None  # who sits at a campfire event
        self.jammed = False  # a chest whose lock you failed to pick
        self.merchant = None  # the merchant's race, for a merchant room
        self.riddle = None  # (riddle, options, answer), for a Fae Court riddle room
        self.shard = False  # a mirror shard is hidden here

    def inspect(self, theme, owned, loot_bonus=0):
        """Spend a turn searching. Returns a list of finds: ("artifact", name) (now and then the
        floor's legendary), ("consumable", name), ("gold", amount), ("fragment", (position, word))
        or ("shard", None)."""
        self.turncount -= 1
        finds = []
        choices = [name for name in ITEMS[theme] if name not in owned]
        legendary = next((n for n, info in LEGENDARIES.items() if info["theme"] == theme and n not in owned), None)
        if legendary and roll(LEGENDARY_CHANCE):
            finds.append(("artifact", legendary))
        elif choices and roll(self.itemchance + loot_bonus):
            self.itemchance = max(0, self.itemchance - ITEM_CHANCE_DROP)
            finds.append(("artifact", rng.choice(choices)))
        elif roll(CONSUMABLE_CHANCE):
            finds.append(("consumable", rng.choice(COMMON_CONSUMABLES)))
        elif roll(GOLD_CHANCE):
            finds.append(("gold", rng.randint(*GOLD_FIND)))
        if self.fragment and roll(FRAGMENT_CHANCE):
            finds.append(("fragment", self.fragment))
            self.fragment = None
        if self.shard and roll(FRAGMENT_CHANCE):
            finds.append(("shard", None))
            self.shard = False
        return finds

    def spring_trap(self, player, theme):
        """Set off this room's trap the first time someone walks in. Returns messages."""
        if self.kind != "trap" or self.used:
            return []
        self.used = True
        if player.trap_sense and roll(player.trap_sense):
            return [cyan("You spot a loose tile and a glint of wire, and step carefully around the trap.")]
        if roll(min(max(0, player.dodge), DODGE_CAP)):
            return [cyan(f"{TRAP_TEXT[theme]} You leap aside just in time!")]
        player.health = max(0, player.health - TRAP_DAMAGE)
        msgs = [red(f"{TRAP_TEXT[theme]} You take {TRAP_DAMAGE} damage.")]
        if theme == "Poison":
            player.poison = min(POISON_CAP, player.poison + 4)
            msgs.append(magenta(f"The needles were poisoned. Poison: {player.poison}/turn."))
        elif theme == "Darkness":
            player.blinded = BLIND_TURNS
            msgs.append(blue("A burst of shadow leaves you blinded!"))
        return msgs

    def pray(self, player):
        """Use this room's shrine. Returns (used, message)."""
        if self.kind != "shrine":
            return False, "There's no shrine here."
        if self.used:
            return False, "The shrine's light has gone out."
        self.used = True
        healed = player.heal(SHRINE_HEAL)
        player.poison = 0
        player.blinded = 0
        return True, green(f"Warm light washes over you. You recover {healed} HP, "
                           "and every poison and curse fades.")

    def catalog(self, player):
        """What this room's merchant sells, at the player's prices: name -> (kind, price, description).
        kind is "consumable", "upgrade" or "artifact"."""
        if self.kind != "merchant":
            return {}
        wares = {name: ("consumable", self.price(player, "consumable", CONSUMABLES[name]["price"]),
                        CONSUMABLES[name]["description"]) for name in COMMON_CONSUMABLES}
        for name, info in UPGRADES.items():
            price = info["price"] * (100 + UPGRADE_MARKUP * player.upgrades[name]) // 100
            wares[name] = ("upgrade", self.price(player, "upgrade", price), info["description"])
        if self.stock in player.artifacts:  # you found it yourself; the merchant digs out another
            theme_items = ITEMS[ITEM_THEME[self.stock]]
            self.stock = rng.choice([n for n in theme_items if n not in player.artifacts] or [None])
        if self.stock:
            wares[self.stock] = ("artifact", self.price(player, "artifact", ARTIFACT_PRICE),
                                 item_info(self.stock)["description"])
        return wares

    def price(self, player, kind, base):
        """A price at this merchant: the speech discount, then the merchant's specialty (if `kind`
        is what they specialize in) and a kin discount (if the player is of their race)."""
        price = discounted(player, base)
        if self.merchant and MERCHANTS[self.merchant]["specialty"] == kind:
            price = price * (100 - SPECIALTY_DISCOUNT) // 100
        if self.merchant and self.merchant == player.race:
            price = price * (100 - KIN_DISCOUNT) // 100
        return price

    def sell(self, player, name):
        """Sell `name` to the player. Returns (bought, message, unlocked synergies)."""
        wares = self.catalog(player)
        if name not in wares:
            return False, f"The merchant doesn't have a {name}.", []
        kind, price, _ = wares[name]
        if player.gold < price:
            return False, f"The {name} costs {price} gold. You only have {player.gold}.", []
        player.gold -= price
        unlocked = []
        if kind == "consumable":
            player.add_consumable(name)
        elif kind == "upgrade":
            player.apply_stats(UPGRADES[name]["stats"])
            player.upgrades[name] += 1
        else:
            unlocked = player.add_artifact(name, item_info(name))
            self.stock = None
        return True, f"You buy the {cyan(name)} for {price} gold. ({player.gold} gold left)", unlocked

    def temper_price(self, player, name):
        """What this room's merchant charges to upgrade one of your artifacts a level."""
        price = self.price(player, "tempering", ARTIFACT_UPGRADE_PRICE * (player.artifact_levels[name] + 1))
        return price * (100 - min(80, player.artisan)) // 100  # a craftsman's eye makes it cheaper

    def temper(self, player, name):
        """Pay the merchant to upgrade an artifact. Returns (upgraded, message)."""
        if not player.can_upgrade(name):
            return player.upgrade_artifact(name)  # explains why not
        price = self.temper_price(player, name)
        if player.gold < price:
            return False, f"Tempering the {name} costs {price} gold. You only have {player.gold}."
        player.gold -= price
        upgraded, message = player.upgrade_artifact(name)
        return upgraded, f"{message} ({price} gold, {player.gold} left)"

    # ---------- Events ----------
    # Each event handler takes (player, floor, choose), where choose(prompt, options) returns one
    # of the options, and returns (messages, enemy): an enemy only when the event turns into a
    # fight. An event is used up once it pays out; walking away leaves it for later.
    def resolve_event(self, player, floor, choose):
        return getattr(self, f"event_{self.event}")(player, floor, choose)

    def event_altar(self, player, floor, choose):
        if choose(f"{EVENTS['altar']} Offer {ALTAR_COST} max HP for an artifact?", ["offer", "leave"]) != "offer":
            return [dim("You leave the altar alone.")], None
        self.used = True
        player.altars += 1
        player.apply_stats({"max_health": -ALTAR_COST})
        pool = [(theme, name) for theme in THEMES for name in ITEMS[theme] if name not in player.artifacts]
        msgs = [red(f"You cut your palm over the stone. The altar drinks, and your max HP drops by {ALTAR_COST}.")]
        if pool:
            theme, name = rng.choice(pool)
            item = ITEMS[theme][name]
            msgs.append(f"Something rises from the blood: the {cyan(name)}! {item['description']} "
                        f"({format_stats(item['stats'])})")
            msgs += synergy_messages(player.add_artifact(name, item))
        return msgs, None

    def event_fountain(self, player, floor, choose):
        options = (["toss"] if player.gold >= FOUNTAIN_COST else []) + ["drink", "leave"]
        choice = choose(f"{EVENTS['fountain']} Toss in {FOUNTAIN_COST} gold for luck, or drink?", options)
        if choice == "leave":
            return [dim("You leave the fountain bubbling.")], None
        self.used = True
        if choice == "drink":
            msgs = [green(f"The water is cold and sweet. (+{player.heal(25)} HP)")]
            if roll(30):
                player.poison = min(POISON_CAP, player.poison + 4)
                msgs.append(magenta(f"...and something in it was not water. Poison: {player.poison}/turn."))
            return msgs, None
        player.gold -= FOUNTAIN_COST
        luck = rng.randint(1, 100)
        if luck <= 50:
            player.apply_stats({"max_health": 5})
            return [green(f"The coin flashes as it sinks. You feel blessed. (+5 max HP, +{player.heal(20)} HP)")], None
        if luck <= 80:
            name = rng.choice(COMMON_CONSUMABLES)
            player.add_consumable(name)
            return [cyan(f"The fountain burbles and spits out a {name}.")], None
        return [dim("The coin sinks. Nothing happens. Fountains are like that.")], None

    def event_traveler(self, player, floor, choose):
        payment = "a Health Potion" if player.consumables.get("Health Potion") else f"{TRAVELER_GOLD} gold"
        choice = choose(f"{EVENTS['traveler']} Help them (costs {payment}), or talk?", ["help", "talk", "leave"])
        if choice == "leave":
            return [dim("You leave the traveler to their luck.")], None
        if choice == "talk":
            self.used = True
            if roll(TALK_BASE + player.speech // 2):
                floor.exit_known = True
                player.gold += 15
                return [cyan("They sketch you a map of this floor and press 15 gold on you. (Exit marked E.)")], None
            return [dim("They eye you warily and say nothing more.")], None
        if player.consumables.get("Health Potion"):  # it goes to them, so no use() and no healing for you
            player.consumables["Health Potion"] -= 1
            if not player.consumables["Health Potion"]:
                del player.consumables["Health Potion"]
        elif player.gold >= TRAVELER_GOLD:
            player.gold -= TRAVELER_GOLD
        else:
            return [dim("You have nothing to help them with. Maybe later.")], None
        self.used = True
        gifts = [rng.choice(COMMON_CONSUMABLES) for _ in range(2)]
        for gift in gifts:
            player.add_consumable(gift)
        player.apply_stats({"speech": 3})
        player.heard_rumor = True
        return [cyan(traveler_thanks(player)), green(f"You patch them up. Grateful, they give you a {gifts[0]} and a {gifts[1]}, "
                      "and tell you what they saw at the bottom of the dungeon. (+3 speech; the final "
                      "guardian will be easier to talk to)")], None

    def event_chest(self, player, floor, choose):
        options = (["smash", "leave"] if self.jammed else ["pick", "smash", "leave"])
        choice = choose(EVENTS["chest"] + (" The lock is jammed now." if self.jammed else ""), options)
        if choice == "leave":
            return [dim("You leave the chest alone.")], None
        if roll(MIMIC_CHANCE):
            self.used = True
            scale = ENEMY_SCALE_START + ENEMY_SCALE_PER_FLOOR * floor.depth
            return [red("The chest lurches toward you!")], make_monster(MIMIC, scale, floor.theme)
        if choice == "pick":
            chance = 40 + player.trap_sense // 2 + max(0, player.dodge) // 2
            if not roll(chance):
                self.jammed = True
                player.health = max(1, player.health - CHEST_TRAP_DAMAGE)
                return [red(f"A needle springs from the lock. ({CHEST_TRAP_DAMAGE} damage) The lock jams.")], None
            share = 100
        else:
            floor.noise += SMASH_NOISE
            share = 50
        self.used = True
        gold = rng.randint(*CHEST_GOLD) * share // 100
        name = rng.choice(COMMON_CONSUMABLES)
        player.gold += gold
        player.add_consumable(name)
        how = "The lock clicks open." if share == 100 else "You smash it open, loudly, and some of it breaks."
        return [yellow(f"{how} Inside: {gold} gold and a {name}. ({player.gold} gold total)")], None

    def event_forge(self, player, floor, choose):
        options = [name for name in player.artifacts if player.can_upgrade(name)]
        if not options:
            return [dim(f"{EVENTS['forge']} You have nothing it could improve.")], None
        choice = choose(f"{EVENTS['forge']} Temper one artifact for free?", options + ["leave"])
        if choice == "leave":
            return [dim("You leave the anvil to cool.")], None
        self.used = True
        return [player.upgrade_artifact(choice)[1]], None

    def event_riddle(self, player, floor, choose):
        riddle, options, answer = self.riddle
        choice = choose(f"A fae courtier steps into your path and curtsies. \"Answer me this: {riddle}\"",
                        options + ["leave"])
        if choice == "leave":
            return [dim("The courtier pouts and waits for you to come back.")], None
        self.used = True
        if choice != answer:
            return [red(f"The courtier laughs. \"{answer[0].upper() + answer[1:]}, of course.\" "
                        "The court will remember that.")], None
        player.favors += 1
        return [magenta(f"The courtier claps. \"Clever! The Queen will hear of this.\" "
                        f"(Court favor {player.favors}: the Queen will be easier to talk to.)")], None

    def event_campfire(self, player, floor, choose):
        name = self.companion
        if player.companion and player.companion.name == name:
            self.used = True
            return [dim(f"{EVENTS['campfire']} It's empty. {name} has been traveling with you all along.")], None
        info = COMPANIONS[name]
        price = discounted(player, COMPANION_PRICE)
        swap = f" (They'd replace {player.companion.name}.)" if player.companion else ""
        prompt = (f"{EVENTS['campfire']} {name}, {info['title']} ({info['race']}), looks up. {info['intro']} "
                  f"{info['ability_text']} Ask them to join you, or hire them for {price} gold?{swap}")
        choice = choose(prompt, ["recruit", "hire", "leave"])
        if choice == "leave":
            return [dim(f"You nod to {name} and move on.")], None
        if choice == "recruit" and not roll(COMPANION_TALK_BASE + player.speech // 2):
            return [f"{name} isn't convinced. \"For {price} gold, maybe.\""], None
        if choice == "hire":
            if player.gold < price:
                return [f"{name} wants {price} gold. You have {player.gold}."], None
            player.gold -= price
        self.used = True
        msgs = []
        if player.companion:
            msgs.append(dim(f"{player.companion.name} wishes you luck and heads off alone."))
        companion = Companion(name)
        for _ in range(floor.depth):
            companion.apply_stats(COMPANION_GROWTH)
        player.companion = companion
        msgs.append(cyan(companion_greeting(name, player)))
        msgs.append(green(bold(f"{name} joins you!")) + f" {info['ability_text']}")
        msgs.append(dim("Use 'chat' each floor to hear their story."))
        return msgs, None


class Floor:
    def __init__(self, theme, description, depth=0, hard=False):
        """`depth` counts floors from the top, starting at 0; deeper floors have tougher enemies.
        `hard` (hard mode) brings more elites."""
        self.theme = theme
        self.description = description
        self.depth = depth
        self.hard = hard
        self.exit_known = False  # set by a compass, so the map shows the exit before you reach it
        self.noise = 0  # searches made on this floor; too many draw monsters
        self.grid = {}  # (x, y) -> Room
        if theme in STATIC_THEMES:
            self.build_stellar()
        else:
            self.build_random(rng.randint(MIN_ROOMS, MAX_ROOMS))
            self.fill_rooms()
        self.roomlist = list(self.grid.values())
        self.rooms = len(self.roomlist)
        self.start = self.grid[(0, 0)]
        self.start.visited = True

    def connect(self, room, direction, other):
        room.neighbors[direction] = other
        other.neighbors[OPPOSITE[direction]] = room

    def build_random(self, count):
        """Grow a connected map: each new room is attached to a random existing one.
        Then add a few extra doors between neighboring rooms so there are loops."""
        self.grid[(0, 0)] = Room((0, 0))
        while len(self.grid) < count:
            room = rng.choice(list(self.grid.values()))
            direction = rng.choice(list(DIRECTIONS))
            dx, dy = DIRECTIONS[direction]
            pos = (room.pos[0] + dx, room.pos[1] + dy)
            if pos not in self.grid:
                self.grid[pos] = Room(pos)
                self.connect(room, direction, self.grid[pos])
        for (x, y), room in self.grid.items():
            for direction in ("east", "south"):
                dx, dy = DIRECTIONS[direction]
                other = self.grid.get((x + dx, y + dy))
                if other and direction not in room.neighbors and roll(EXTRA_DOOR_CHANCE):
                    self.connect(room, direction, other)
        rng.choice([r for pos, r in self.grid.items() if pos != (0, 0)]).isexitroom = True

    def fill_rooms(self):
        """Give rooms other than the start a chance at a trap, shrine, merchant or event, and at
        monsters (two of them, from the second floor down, sometimes). The exit room only ever
        gets monsters; shrines, merchants and events are safe."""
        for pos, room in self.grid.items():
            if pos == (0, 0):
                continue
            if not room.isexitroom:
                pick = rng.randint(1, 100)
                if pick <= TRAP_CHANCE:
                    room.kind = "trap"
                elif pick <= TRAP_CHANCE + SHRINE_CHANCE:
                    room.kind = "shrine"
                elif pick <= TRAP_CHANCE + SHRINE_CHANCE + MERCHANT_CHANCE:
                    room.kind = "merchant"
                    room.stock = rng.choice(list(ITEMS[self.theme]))
                    room.merchant = rng.choice(list(MERCHANTS))
                elif pick <= TRAP_CHANCE + SHRINE_CHANCE + MERCHANT_CHANCE + EVENT_CHANCE:
                    room.kind = "event"
                    room.event = rng.choice(EVENT_KINDS)
                    room.companion = rng.choice(list(COMPANIONS))
            if room.kind in ("normal", "trap") and roll(ENEMY_CHANCE):
                room.enemies = [self.spawn_enemy()]
                if self.depth >= 1 and roll(PACK_CHANCE):
                    second = self.spawn_enemy()
                    second.rename(f"the second {second.name.removeprefix('the ')}")
                    room.enemies.append(second)

    def spawn_enemy(self):
        """One of this floor's two kinds of monster, sometimes an elite (more often in hard mode)."""
        elite = roll(ELITE_CHANCE + ELITE_CHANCE_PER_FLOOR * self.depth + HARD_ELITE_BONUS * self.hard)
        affix = rng.choice(list(ELITE_AFFIXES)) if elite else None
        kind = rng.choice([ENEMIES[self.theme], ALT_ENEMIES[self.theme]])
        return make_monster(kind, ENEMY_SCALE_START + ENEMY_SCALE_PER_FLOOR * self.depth, self.theme, affix)

    def hazard(self, player, trigger):
        """The floor's hazard, on "search" or "enter" (a new room). It never touches a race at home
        here, and strikes twice as often on its bane. Returns messages."""
        info = HAZARDS.get(self.theme)
        if not info or info["trigger"] != trigger or self.theme == player.affinity:
            return []
        if not roll(info["chance"] * (2 if self.theme == player.bane else 1)):
            return []
        effect = info["effect"]
        if "random" in effect:  # wild magic
            effect = rng.choice([{"heal": 10}, {"damage": 6}, {"consumable": 1}])
        msgs = [info["text"]]
        if "damage" in effect:
            player.health = max(0, player.health - effect["damage"])
            msgs.append(red(f"({effect['damage']} damage)"))
        if "heal" in effect:
            msgs.append(green(f"(+{player.heal(effect['heal'])} HP)"))
        if "poison" in effect and not player.mechanical:
            player.poison = min(POISON_CAP, player.poison + effect["poison"])
            msgs.append(magenta(f"(poison {player.poison}/turn)"))
        if "blind" in effect and not player.mechanical:
            player.blinded = max(player.blinded, effect["blind"])
            msgs.append(blue("(you're blinded for your next swing)"))
        if "noise" in effect:
            self.noise += effect["noise"]
            msgs.append(red("(noise +1)"))
        if "gold" in effect and player.gold:
            lost = min(player.gold, effect["gold"])
            player.gold -= lost
            msgs.append(yellow(f"(-{lost} gold)"))
        if "consumable" in effect:
            name = rng.choice(COMMON_CONSUMABLES)
            player.add_consumable(name)
            msgs.append(cyan(f"(a {name} pops into existence)"))
        return [" ".join(msgs)] + (apply_bleed(player, effect["bleed"]) if "bleed" in effect else [])

    def make_noise(self, quiet=0):
        """Count a search. Past the quiet ones (plus `quiet`, the player's stat), each search may
        draw a monster. Returns (message or None, ambushing Enemy or None)."""
        self.noise += 1
        loud = self.noise - QUIET_SEARCHES - quiet
        if loud <= 0 or self.theme in STATIC_THEMES:
            return None, None
        if roll(loud * AMBUSH_CHANCE_PER_SEARCH):
            self.noise -= NOISE_AFTER_AMBUSH
            return red("Something heard all that searching. It's coming for you!"), self.spawn_enemy()
        if loud == 1:
            return red("Your searching echoes through the halls. Something may be listening..."), None
        return None, None

    def noise_meter(self, quiet=0):
        """Noise as a little bar that fills up until the floor gets loud."""
        allowed = QUIET_SEARCHES + quiet
        filled = min(self.noise, allowed)
        bar = "#" * filled + "." * (allowed - filled)
        loud = self.noise - allowed
        return f"Noise [{bar}]" + (red(f" +{loud} ambush {loud * AMBUSH_CHANCE_PER_SEARCH}%") if loud > 0 else "")

    def build_stellar(self):
        """Static layout for Stellar and the secret floors: a center room with four arms, and the
        boss room beyond the north arm."""
        for pos in STELLAR_LAYOUT:
            self.grid[pos] = Room(pos)
        center = self.grid[(0, 0)]
        for direction, (dx, dy) in DIRECTIONS.items():
            self.connect(center, direction, self.grid[(dx, dy)])
        self.grid[STELLAR_BOSS_ROOM] = Room(STELLAR_BOSS_ROOM, isexitroom=True, isbossroom=True)
        self.connect(self.grid[(0, -1)], "north", self.grid[STELLAR_BOSS_ROOM])
        if self.theme == FAE_COURT:  # each arm holds a courtier's riddle
            arms = [self.grid[pos] for pos in STELLAR_LAYOUT if pos != (0, 0)]
            for room, riddle in zip(arms, rng.sample(RIDDLES, len(arms))):
                room.kind, room.event, room.riddle = "event", "riddle", riddle

    def path_to_exit(self, start):
        """Breadth-first search from `start`. Returns the directions of the shortest route to the exit."""
        came_from = {start: None}
        frontier = deque([start])
        while frontier:
            room = frontier.popleft()
            if room.isexitroom:
                path = []
                while came_from[room]:
                    room, direction = came_from[room]
                    path.append(direction)
                return path[::-1]
            for direction, other in room.neighbors.items():
                if other not in came_from:
                    came_from[other] = (room, direction)
                    frontier.append(other)
        return []

    def render_map(self, current, legend=False):
        """ASCII map of what the player has seen: visited rooms, the doors out of them,
        and the rooms those doors lead to. `legend` adds a key to the symbols."""
        visited = [r for r in self.roomlist if r.visited]
        seen = set(visited)
        if self.theme != "Darkness":  # in the dark you only know the rooms you've stood in
            seen |= {other for r in visited for other in r.neighbors.values()}
        if self.exit_known:
            seen |= {r for r in self.roomlist if r.isexitroom}
        xs = [r.pos[0] for r in seen]
        ys = [r.pos[1] for r in seen]

        def symbol(room):
            if room is current:
                return "@"
            if room.isbossroom:
                return "B"
            if not room.visited:
                return "E" if room.isexitroom and self.exit_known else "?"
            if room.enemies:  # you fled, so they're still there
                return "X"
            if room.isexitroom:
                return "E"
            if room.kind == "shrine" and not room.used:
                return "+"
            if room.kind == "merchant":
                return "$"
            if room.kind == "event" and not room.used:
                return "!"
            return str(room.turncount)

        def door(room, direction):
            other = room.neighbors.get(direction)
            return other in seen and (room.visited or other.visited)

        lines = []
        for y in range(min(ys), max(ys) + 1):
            row, below = "", ""
            for x in range(min(xs), max(xs) + 1):
                room = self.grid.get((x, y))
                if room in seen:
                    row += f"[{symbol(room)}]" + ("---" if door(room, "east") else "   ")
                    below += (" | " if door(room, "south") else "   ") + "   "
                else:
                    row += "      "
                    below += "      "
            lines.append("  " + row.rstrip())
            if below.strip():
                lines.append("  " + below.rstrip())
        if legend:
            lines.append("  @ you  E exit  B boss  X enemy  + shrine  $ merchant  ! event  ? unexplored  "
                         "0-3 searches left")
        return "\n".join(lines)


def secret_unlocks(player, endings_seen=()):
    """The secret endgame floors the player has earned, in the order they're offered.
    `endings_seen` is every boss ending reached on any run (see progress.py)."""
    companion = player.companion

    def bonded(name):
        return companion is not None and companion.name == name and companion.bonded
    earned = {
        HUNGERING_DEEP: bonded("Brannoc") or player.altars >= ALTARS_FOR_DEEP,
        MIRROR: player.shards >= MIRROR_SHARDS,
        CHRONOS: player.quiet_floors >= QUIET_FLOORS_FOR_CHRONOS,
        FAE_COURT: (bonded("Briar") or player.race == "Fae") and player.pacified >= PACIFIED_FOR_COURT,
        DUNGEON_HEART: {"won", "spared", "persuaded"} <= set(endings_seen),
    }
    return [theme for theme in SECRET_THEMES if earned[theme]]


class Dungeon:
    def __init__(self, race="Human", offline=False, hard=False):
        """Build a run. `offline` skips Gemini and uses the built-in text, so a seeded run replays
        exactly. `hard` is hard mode (more elites; main.py also gives the boss MCTS)."""
        self.race = race
        self.hard = hard
        count = rng.randint(MIN_FLOORS, MAX_FLOORS)
        themes = rng.sample(THEMES, count + 1)  # the last theme is the final boss floor
        if roll(STELLAR_CHANCE):
            themes[-1] = STELLAR
        self.boss_theme = themes[-1]
        self.boss_key = rng.choice(THEME_BOSSES[self.boss_theme])  # most themes have two bosses
        self.tags = {i + 1: theme for i, theme in enumerate(themes)}

        # The Stellar floor is static, so Gemini only describes the others
        stellar = self.boss_theme == STELLAR
        generated = themes[:-1] if stellar else themes
        if offline:
            descriptions, taunt = [FALLBACK_DESCRIPTIONS[theme] for theme in generated], None
        else:
            descriptions, taunt = describe_dungeon(generated, None if stellar else BOSSES[self.boss_key]["name"], race)
        self.floors = [Floor(theme, desc, depth, hard)
                       for depth, (theme, desc) in enumerate(zip(generated, descriptions))]
        if stellar:
            self.floors.append(Floor(STELLAR, FALLBACK_DESCRIPTIONS[STELLAR], len(self.floors)))
        self.taunt = taunt if taunt and not stellar else fallback_taunt(self.boss_key, race)

        # Hide each word of the star code, and each mirror shard, in a random room on a different floor
        self.code = rng.sample(CODE_WORDS, CODE_LENGTH)
        for position, floor in enumerate(rng.sample(self.floors[:-1], CODE_LENGTH)):
            rng.choice(floor.roomlist).fragment = (position, self.code[position])
        for floor in rng.sample(self.floors[:-1], min(MIRROR_SHARDS, len(self.floors) - 1)):
            rng.choice(floor.roomlist).shard = True

    def enter_final(self, theme):
        """Swap the final floor for a static one (Stellar or a secret floor) and its boss."""
        depth = len(self.floors) - 1
        self.floors[-1] = Floor(theme, FALLBACK_DESCRIPTIONS[theme], depth)
        self.boss_theme, self.boss_key = theme, THEME_BOSSES[theme][0]
        self.tags[len(self.floors)] = theme
        self.taunt = fallback_taunt(self.boss_key, self.race)

    def unlock_stellar(self, guess):
        """Swap the final floor for the Stellar floor if the guess matches the star code."""
        if guess.upper().split() != self.code:
            return False
        self.enter_final(STELLAR)
        return True
