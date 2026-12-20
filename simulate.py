"""A simulated player for balance testing. It plays whole runs with the in-game advisor's
strategy (combat.suggest_action) using the real game rules, with no input and no printing.

Run it for a balance report:  python simulate.py [runs per row] [seed]
The tests in tests/ use it too, and so does the Monte Carlo boss comparison in mcts.py."""
import sys

import combat
import data
import dungeon
import settings

SEARCH_UNTIL = settings.QUIET_SEARCHES + 2  # keeps searching a little past the quiet ones, then moves on


def fight(player, foes, max_rounds=300, give_up=100):
    """Fight to the end against one enemy or a list of them. Returns the outcome: "won", "lost",
    "fled", "pacified", "bribed", "spared" or "persuaded". A minor fight that drags past
    `give_up` rounds is a stalemate, so the player runs."""
    foes = foes if isinstance(foes, list) else [foes]
    player.start_fight()
    try:
        for rounds in range(max_rounds):
            target = combat.pick_target(foes)
            action, arg, _ = combat.suggest_action(player, target, foes)
            if rounds >= give_up and not target.is_boss:
                action, arg = "flee", None
            _, outcome = combat.fight_round(player, target, action, arg, foes)
            if outcome == "invalid":  # shouldn't happen; fall back to a plain attack
                _, outcome = combat.fight_round(player, target, "attack", None, foes)
            if outcome not in (None, "invalid"):
                return outcome
        return "lost"
    finally:
        player.end_fight()


def survive(player, foes):
    """Fight minor enemies and collect the rewards. Returns False if the player dies."""
    outcome = fight(player, foes)
    for foe in foes:
        if not foe.is_alive():
            combat.loot_enemy(player, foe)
        elif foe.departed == "pacified":
            player.heard_rumor = True
    return outcome != "lost"


def shop(player, room):
    """Buy the artifact if affordable, keep two potions, then the cheapest fighting upgrade the
    gold covers, then temper an artifact with what's left."""
    wares = room.catalog(player)
    for name, (kind, price, _) in wares.items():
        if kind == "artifact" and player.gold >= price:
            room.sell(player, name)
    while player.consumables.get("Health Potion", 0) < 2 and room.sell(player, "Health Potion")[0]:
        pass
    upgrades = sorted((price, name) for name, (kind, price, _) in room.catalog(player).items()
                      if kind == "upgrade" and name != "Phrasebook")
    for price, name in upgrades:
        if player.gold >= price:
            room.sell(player, name)
            break
    for name in player.artifacts:
        if player.can_upgrade(name) and player.gold >= room.temper_price(player, name):
            room.temper(player, name)
            break


def event_choice(player, prefer_hire=False):
    """How the simulated player answers an event: take the first offer, except it guards its max
    HP at the altar and keeps the companion it has."""
    def choose(prompt, options):
        if "offer" in options and player.max_health <= 90:
            return "leave"
        if "recruit" in options:
            return "leave" if player.companion else "hire" if prefer_hire else "recruit"
        return options[0]
    return choose


def handle_event(player, floor, room):
    """Resolve an event room. Returns False if the player dies."""
    _, enemy = room.resolve_event(player, floor, event_choice(player))
    if not room.used and room.event == "campfire" and not player.companion:
        _, enemy = room.resolve_event(player, floor, event_choice(player, prefer_hire=True))
    return not enemy or survive(player, [enemy])


def explore(player, floor):
    """Walk into every room (the simulated player knows the layout), deal with whatever is there,
    and search it while the floor is quiet enough. Returns False if the player dies."""
    player.enter_floor(floor.theme, floor.depth)
    for room in floor.roomlist:
        if room.isbossroom:
            continue
        if not room.visited:
            floor.hazard(player, "enter")
        room.visited = True
        room.spring_trap(player, floor.theme)
        if not player.is_alive():
            return False
        if room.enemies:
            if not survive(player, room.enemies):
                return False
            room.enemies = []
        if room.kind == "merchant":
            shop(player, room)
        elif room.kind == "event" and not handle_event(player, floor, room):
            return False
        while room.turncount > 0 and floor.noise < SEARCH_UNTIL + player.quiet:
            for kind, found in room.inspect(floor.theme, player.artifacts, player.loot_bonus):
                if kind == "artifact":
                    player.add_artifact(found, data.item_info(found))
                elif kind == "shard":
                    player.shards += 1
                elif kind == "consumable":
                    player.add_consumable(found)
                elif kind == "gold":
                    player.gold += found
            floor.hazard(player, "search")
            player.end_of_turn()
            if not player.is_alive():
                return False
            _, ambusher = floor.make_noise(player.quiet)
            if ambusher and not survive(player, [ambusher]):
                return False
    for room in floor.roomlist:  # rest at a shrine on the way out if it's worth it
        if room.kind == "shrine" and player.health < player.max_health * 0.7:
            room.pray(player)
    if floor.noise <= settings.QUIET_SEARCHES + player.quiet:
        player.quiet_floors += 1
    return True


NORMAL_BOSSES = [key for key, boss in data.BOSSES.items() if boss["theme"] in settings.THEMES]
SPECIAL_BOSSES = [key for key, boss in data.BOSSES.items() if boss["theme"] not in settings.THEMES]  # Stellar, secrets


def reach_boss(boss_key, race="Human"):
    """Play the floors of a run that ends at the boss `boss_key`. Returns the player standing at
    the boss door, or None if they died on the way. Secret and Stellar bosses get their static floor."""
    theme = data.BOSSES[boss_key]["theme"]
    others = [t for t in settings.THEMES if t != theme]
    count = settings.rng.randint(settings.MIN_FLOORS, settings.MAX_FLOORS)
    themes = settings.rng.sample(others, count) + [theme]
    player = combat.Player(race)
    for depth, floor_theme in enumerate(themes):
        if player.companion and depth:
            player.companion.new_floor()
            player.companion.tell()
        if not explore(player, dungeon.Floor(floor_theme, "", depth)):
            return None
    return player


def play_run(boss_key, race="Human"):
    """One full run that ends at the boss `boss_key`. Returns True if the player wins."""
    player = reach_boss(boss_key, race)
    if not player:
        return False
    boss = combat.Boss(boss_key, player=player)
    boss.learn_from(player)
    return fight(player, boss) in ("won", "spared", "persuaded")


def win_rate(boss_key, race="Human", runs=500):
    return sum(play_run(boss_key, race) for _ in range(runs)) / runs


def report(runs=500, seed=0):
    settings.rng.seed(seed)
    print(f"Win rates over {runs} runs each (seed {seed}):")
    print("By boss (Human):")
    for key in NORMAL_BOSSES + SPECIAL_BOSSES:
        print(f"  {key:15} {data.BOSSES[key]['name']:24} {win_rate(key, runs=runs):5.0%}")
    print("By race (random boss):")
    for race in data.RACES:
        wins = sum(play_run(settings.rng.choice(NORMAL_BOSSES), race) for _ in range(runs))
        print(f"  {race:17} {wins / runs:5.0%}")


if __name__ == "__main__":
    report(int(sys.argv[1]) if len(sys.argv) > 1 else 500, int(sys.argv[2]) if len(sys.argv) > 2 else 0)
