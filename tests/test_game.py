"""Tests for the game rules, plus a balance check that plays thousands of simulated runs.

Run everything:            python -m pytest
Skip the slow balance run: python -m pytest -m "not slow"
"""
from collections import deque

import pytest

import colors
import combat
import data
import dungeon
import settings
import simulate


@pytest.fixture(autouse=True)
def fixed_seed():
    settings.rng.seed(1234)


def reachable(start):
    seen, frontier = {start}, deque([start])
    while frontier:
        for other in frontier.popleft().neighbors.values():
            if other not in seen:
                seen.add(other)
                frontier.append(other)
    return seen


# ---------- Map (#8) ----------
def test_every_floor_is_connected_and_the_compass_path_reaches_the_exit():
    for _ in range(200):
        floor = dungeon.Floor(settings.rng.choice(settings.THEMES), "")
        assert settings.MIN_ROOMS <= floor.rooms <= settings.MAX_ROOMS
        assert reachable(floor.start) == set(floor.roomlist)
        exits = [r for r in floor.roomlist if r.isexitroom]
        assert len(exits) == 1 and exits[0] is not floor.start
        room = floor.start
        for direction in floor.path_to_exit(floor.start):
            room = room.neighbors[direction]
        assert room.isexitroom


def test_doors_go_both_ways():
    floor = dungeon.Floor("Fire", "")
    for room in floor.roomlist:
        for direction, other in room.neighbors.items():
            assert other.neighbors[dungeon.OPPOSITE[direction]] is room


def test_stellar_floor_is_static_and_safe():
    floor = dungeon.Floor(settings.STELLAR, "")
    assert set(floor.grid) == set(settings.STELLAR_LAYOUT) | {settings.STELLAR_BOSS_ROOM}
    assert floor.path_to_exit(floor.start) == ["north", "north"]
    assert all(not r.enemies and r.kind == "normal" for r in floor.roomlist)


def test_compass_marks_the_exit():
    floor = dungeon.Floor("Water", "")
    player = combat.Player()
    player.add_consumable("Compass")
    used, message = player.use("Compass", floor=floor, room=floor.start)
    assert used and floor.exit_known and "Compass" not in player.consumables
    assert "E" in floor.render_map(floor.start)


# ---------- Seeds (#2) ----------
# Local variables are named `run`, not `dungeon`: that name is the dungeon module here.
def snapshot(run):
    return (run.tags, run.code,
            [sorted((pos, r.kind, tuple(e.name for e in r.enemies)) for pos, r in f.grid.items())
             for f in run.floors])


def test_a_seed_replays_the_same_dungeon():
    settings.rng.seed(42)
    first = snapshot(dungeon.Dungeon("Orc", offline=True))
    settings.rng.seed(42)
    assert snapshot(dungeon.Dungeon("Orc", offline=True)) == first
    settings.rng.seed(43)
    assert snapshot(dungeon.Dungeon("Orc", offline=True)) != first


def test_star_code_unlocks_stellar():
    run = dungeon.Dungeon("Elf", offline=True)
    assert not run.unlock_stellar("not the code at all")
    assert run.unlock_stellar("  " + "   ".join(run.code).lower())
    assert run.boss_theme == settings.STELLAR and run.floors[-1].theme == settings.STELLAR


# ---------- Combat rules ----------
def test_poison_wears_off():
    player = combat.Player()
    player.poison = 3
    taken = []
    while player.poison:
        before = player.health
        player.end_of_turn()
        taken.append(before - player.health)
    assert taken == [3, 2, 1]


def test_a_well_timed_block_beats_a_charge_for_every_boss():
    player = combat.Player()
    for theme in data.BOSSES:
        boss = combat.Boss(theme)
        blocked_charge = combat.hit_damage(boss, player, settings.CHARGE_MULTIPLIER, blocking=True)
        normal_hit = combat.hit_damage(boss, player)
        assert blocked_charge < normal_hit, theme


def test_enemies_scale_with_depth():
    def plain_enemy(depth):  # not elite, so only depth differs
        return combat.make_monster(data.ENEMIES["Fire"],
                                   settings.ENEMY_SCALE_START + settings.ENEMY_SCALE_PER_FLOOR * depth)
    shallow, deep = plain_enemy(0), plain_enemy(4)
    assert shallow.max_health < deep.max_health and shallow.attack < deep.attack


# ---------- Enemy AI (#1 planner, #3 learning, #4 extra mechanics) ----------
def test_the_boss_adapts_to_your_blocking_habit():
    for blocks, expected in ((True, "attack"), (False, "charge")):
        boss = combat.Boss("Tech")
        for _ in range(4):
            boss.charging = True
            boss.observe(blocks)
        boss.charging = False
        assert boss.plan(combat.Player(), False) == expected


def test_the_planner_counts_the_cost_of_setting_off_your_supernova():
    player = combat.Player()
    player.supernova = 200
    boss = combat.Boss("Fire")
    hp = 60  # one normal hit (40 damage) leaves you under 25% without killing you
    assert hp - combat.hit_damage(boss, player) <= player.max_health * settings.SUPERNOVA_AT / 100 < hp
    with_nova = boss.move_value(player, (hp, 0, False, 0, True, 1), "attack", None, 1)
    without = boss.move_value(player, (hp, 0, False, 0, False, 1), "attack", None, 1)
    assert with_nova < without


def test_the_planner_values_poison_it_can_stack():
    player = combat.Player()
    toad = combat.Enemy(data.ENEMIES["Poison"])
    plain = combat.Enemy({**data.ENEMIES["Poison"], "stats": {}})
    state = (100, 0, False, 0, False, 1)
    assert toad.move_value(player, state, "attack", None, 3) > plain.move_value(player, state, "attack", None, 3)


def test_the_boss_feints_against_a_player_who_always_blocks():
    # Feints only pay off against blockers, so the boss should only pick one after learning the habit.
    # (The Overseer hits hard enough that its charge can't simply kill you outright, which would favor charging.)
    boss = combat.Boss("Tech")
    assert boss.plan(combat.Player(), None) != "feint"
    for _ in range(8):
        boss.charging = True
        boss.observe(True)
    boss.charging = False
    state = (100, 0, False, 0, False, 1)
    assert boss.move_value(combat.Player(), state, "feint", None, 3) > boss.move_value(combat.Player(), state, "charge", None, 3)


def test_enemies_guard_against_a_focused_hit_but_never_twice_in_a_row():
    player = combat.Player()
    player.attack = 60
    golem = combat.Enemy(data.ENEMIES["Ground"])
    player.focus = settings.FOCUS_MULTIPLIER
    assert golem.plan(player, None) == "guard"
    golem.last_move = "guard"
    assert golem.plan(player, None) != "guard"


def test_a_feint_strikes_past_a_block_but_not_an_evade():
    for stance, hurt in (("block", True), ("evade", False)):
        player = combat.Player()
        boss = combat.Boss("Tech")
        boss.charging = boss.feinting = True
        player.stance = stance
        boss.take_turn(player)
        assert (player.health < player.max_health) == hurt, stance
        assert not boss.charging


def test_focus_doubles_the_next_attack_and_is_spent():
    player = combat.Player()
    enemy = combat.Enemy({**data.ENEMIES["Ground"], "stats": {}})
    enemy.dodge = 0
    plain = combat.hit_damage(player, enemy)
    player.focus = settings.FOCUS_MULTIPLIER
    result, _ = combat.player_strike(player, enemy)
    assert result["dealt"] == combat.hit_damage(player, enemy, settings.FOCUS_MULTIPLIER) > plain
    assert player.focus == 1


def test_an_enemy_on_guard_weakens_your_hit():
    player = combat.Player()
    enemy = combat.Enemy({**data.ENEMIES["Tech"], "stats": {}})
    full = combat.player_strike(player, enemy)[0]["dealt"]
    enemy.guarding = True
    guarded = combat.player_strike(player, enemy)[0]["dealt"]
    assert guarded < full


# ---------- Special moves ----------
def test_every_move_and_consumable_has_an_effect():
    assert set(combat.MOVE_EFFECTS) == set(data.MOVES)
    assert set(combat.CONSUMABLE_EFFECTS) == set(data.CONSUMABLES)
    sources = set(data.RACES) | set(data.SYNERGIES)
    assert all(move["source"] in sources for move in data.MOVES.values())
    assert all(any(m["source"] == race for m in data.MOVES.values()) for race in data.RACES)


def test_race_and_synergy_moves():
    orc = combat.Player("Orc")
    assert orc.moves() == ["Rampage"]
    orc.add_artifact("Granite Plate", data.ITEMS["Ground"]["Granite Plate"])
    orc.add_artifact("Exo Frame", data.ITEMS["Tech"]["Exo Frame"])
    assert orc.moves() == ["Rampage", "Bulwark"]


def test_move_cooldowns_and_once_per_fight():
    player = combat.Player("Human")
    enemy = combat.Enemy(data.ENEMIES["Fire"])
    player.start_fight()
    player.health = 50
    _, outcome = combat.fight_round(player, enemy, "move", "Rally")
    assert outcome != "invalid" and player.health > 50 - enemy.attack * settings.CHARGE_MULTIPLIER
    assert combat.fight_round(player, enemy, "move", "Rally")[1] == "invalid"  # once per fight
    player.end_fight()
    assert player.move_ready("Rally")

    kobold = combat.Player("Kobold (Eastern)")
    kobold.start_fight()
    combat.fight_round(kobold, combat.Enemy(data.ENEMIES["Fire"]), "move", "Scamper")
    waits = []
    while not kobold.move_ready("Scamper"):
        waits.append(kobold.cooldowns["Scamper"])
        kobold.tick_cooldowns()
    assert len(waits) == data.MOVES["Scamper"]["cooldown"]


def test_entrench_only_lasts_the_fight():
    player = combat.Player()
    before = player.defense
    player.start_fight()
    combat.MOVE_EFFECTS["Entrench"](player, None, [])
    assert player.defense == before + 4
    player.end_fight()
    assert player.defense == before


def test_an_invalid_action_costs_nothing():
    player = combat.Player()
    enemy = combat.Enemy(data.ENEMIES["Fire"])
    msgs, outcome = combat.fight_round(player, enemy, "use", "Health Potion")  # none in the bag
    assert outcome == "invalid" and player.health == player.max_health and not player.habits


def test_unknown_stats_are_rejected():
    with pytest.raises(ValueError):
        combat.Player().apply_stats({"atack": 5})


def test_every_stat_in_the_data_exists():
    player = combat.Player()
    stat_blocks = ([item["stats"] for items in data.ITEMS.values() for item in items.values()]
                   + [s["stats"] for s in data.SYNERGIES.values()] + [r["stats"] for r in data.RACES.values()]
                   + [u["stats"] for u in data.UPGRADES.values()] + [e["stats"] for e in data.ENEMIES.values()]
                   + [b["stats"] for b in data.BOSSES.values()] + [b["phase_two"]["stats"] for b in data.BOSSES.values()]
                   + list(data.ELITE_AFFIXES.values()) + [data.MIMIC["stats"], settings.COMPANION_GROWTH,
                                                          settings.COMPANION_BOND])
    for stats in stat_blocks:
        assert set(stats) <= player.stats, stats


# ---------- Speech ----------
def test_every_theme_has_a_speech_artifact():
    for theme in settings.THEMES:
        assert any(item["stats"].get("speech", 0) > 0 for item in data.ITEMS[theme].values()), theme


def test_talking_a_monster_down_gets_harder_with_each_try(monkeypatch):
    player = combat.Player()
    enemy = combat.Enemy(data.ENEMIES["Fire"])
    first = combat.talk_chance(player, enemy)
    monkeypatch.setattr(combat, "roll", lambda percent: False)
    assert combat.talk(player, enemy)[2] is None
    assert combat.talk_chance(player, enemy) == first - settings.TALK_PENALTY
    monkeypatch.setattr(combat, "roll", lambda percent: True)
    assert combat.talk(player, enemy)[2] == "pacified"


def test_boss_story_stuns_and_finally_reveals_its_feints(monkeypatch):
    monkeypatch.setattr(combat, "roll", lambda percent: True)  # talking always works; nothing misses
    player = combat.Player()
    player.dodge = 0
    boss = combat.Boss("Darkness")
    defense = boss.defense
    for chapter in range(len(boss.story)):
        acted, msgs, _ = combat.talk(player, boss)
        assert acted and boss.stunned and boss.story[chapter] in msgs[0]
        boss.take_turn(player)  # it loses the turn
        assert not boss.stunned and player.health == player.max_health
    assert boss.read and boss.defense < defense
    assert combat.talk(player, boss)[0] and boss.resolve < settings.PERSUADE_CHECKS  # now talking persuades


def test_a_boss_you_understand_can_be_spared_once_beaten(monkeypatch):
    monkeypatch.setattr(combat, "roll", lambda percent: True)
    player = combat.Player()
    boss = combat.Boss("Water", {"spared": "Thank you."})
    for _ in boss.story:
        combat.talk(player, boss)
    combat.talk(player, boss)  # at full health, talking now persuades instead
    assert boss.resolve == settings.PERSUADE_CHECKS - 1
    boss.health = boss.max_health * settings.SPARE_AT // 100
    assert combat.suggest_action(player, boss)[0] == "talk"
    msgs, outcome = combat.fight_round(player, boss, "talk")
    assert outcome == "spared" and any("Thank you." in m for m in msgs)


def test_a_boss_can_be_talked_down_at_full_health(monkeypatch):
    player = combat.Player()
    boss = combat.Boss("Tech", {"persuaded": "Pass."})
    monkeypatch.setattr(combat, "roll", lambda percent: True)
    for _ in boss.story:
        combat.talk(player, boss)
    attack = boss.attack
    monkeypatch.setattr(combat, "roll", lambda percent: False)
    assert combat.talk(player, boss)[2] is None and boss.resolve == settings.PERSUADE_CHECKS  # a failed check
    monkeypatch.setattr(combat, "roll", lambda percent: True)
    for _ in range(settings.PERSUADE_CHECKS - 1):
        assert combat.talk(player, boss)[2] is None
    assert boss.attack < attack and boss.health == boss.max_health
    msgs, outcome = combat.fight_round(player, boss, "talk")
    assert outcome == "persuaded" and any("Pass." in m for m in msgs)
    assert all(b["accord"] for b in data.BOSSES.values())


def test_a_rumor_makes_the_boss_easier_to_talk_to():
    player = combat.Player()
    boss = combat.Boss("Fire")
    before = combat.talk_chance(player, boss)
    player.heard_rumor = True
    assert combat.talk_chance(player, boss) == before + settings.RUMOR_TALK_BONUS
    assert all(b["rumor"] and b["epilogue"] for b in data.BOSSES.values())


def test_bribes_cost_gold_and_speech_lowers_prices():
    player = combat.Player()
    enemy = combat.Enemy(data.ENEMIES["Ground"])
    cost = combat.bribe_cost(player, enemy)
    assert not combat.bribe(player, enemy)[0]
    player.gold = cost
    assert combat.bribe(player, enemy)[2] == "bribed" and player.gold == 0
    player.speech = 60
    assert combat.bribe_cost(player, enemy) < cost
    assert not combat.bribe(player, combat.Boss("Fire"))[0]


# ---------- Rooms (#7) ----------
def test_traps_go_off_once():
    room = dungeon.Room((1, 0))
    room.kind = "trap"
    player = combat.Player()
    first = room.spring_trap(player, "Poison")
    assert first and room.used
    assert room.spring_trap(player, "Poison") == []


def test_shrine_heals_and_cures_once():
    room = dungeon.Room((1, 0))
    room.kind = "shrine"
    player = combat.Player()
    player.health, player.poison, player.blinded = 20, 9, 2
    assert room.pray(player)[0]
    assert player.health == 20 + settings.SHRINE_HEAL and player.poison == 0 and player.blinded == 0
    assert not room.pray(player)[0]


def merchant(stock="Granite Plate"):
    room = dungeon.Room((1, 0))
    room.kind, room.stock = "merchant", stock
    return room


def test_merchant_takes_gold():
    player = combat.Player()
    room = merchant()
    price = room.catalog(player)["Health Potion"][1]
    player.gold = price + 5
    assert room.sell(player, "Health Potion")[0]
    assert player.gold == 5 and player.consumables["Health Potion"] == 1
    assert not room.sell(player, "Health Potion")[0]


def test_upgrades_get_pricier_and_the_artifact_sells_once():
    player = combat.Player()
    player.gold = 1000
    room = merchant()
    first = room.catalog(player)["Whetstone"][1]
    attack = player.attack
    room.sell(player, "Whetstone")
    assert player.attack == attack + 3 and room.catalog(player)["Whetstone"][1] > first
    assert room.sell(player, "Granite Plate")[0] and "Granite Plate" in player.artifacts
    assert not any(kind == "artifact" for kind, _, _ in room.catalog(player).values())  # sold out


def test_a_merchant_restocks_an_artifact_you_found_yourself():
    player = combat.Player()
    room = merchant("Granite Plate")
    player.add_artifact("Granite Plate", data.ITEMS["Ground"]["Granite Plate"])
    rare = [name for name, (kind, _, _) in room.catalog(player).items() if kind == "artifact"]
    assert len(rare) == 1 and rare[0] in data.ITEMS["Ground"] and rare[0] != "Granite Plate"


# ---------- Noise ----------
def test_quiet_searches_are_safe_and_loud_ones_draw_monsters():
    floor = dungeon.Floor("Fire", "")
    assert all(floor.make_noise() == (None, None) for _ in range(settings.QUIET_SEARCHES))
    ambushes = 0
    for _ in range(40):
        _, enemy = floor.make_noise()
        ambushes += enemy is not None
    assert ambushes and floor.noise < settings.QUIET_SEARCHES + 40


# ---------- Dialogue ----------
def test_boss_lines_know_your_race_build_and_habits():
    import dialogue

    player = combat.Player("Orc")
    player.add_artifact("Molten Edge", data.ITEMS["Fire"]["Molten Edge"])
    player.habits.update({"block": 6, "attack": 4})
    assert dialogue.habit_key(player) == "turtle" and dialogue.dominant_theme(player) == "Fire"
    lines = dialogue.boss_lines("Fire", player)
    assert set(lines) == set(dialogue.BOSS_TEMPLATES)
    text = " ".join(lines.values())
    assert data.RACES["Orc"]["address"] in text
    assert dialogue.BUILD_JABS["Fire"][0] in lines["phase_two"] and dialogue.RACE_JABS["Orc"][0] in lines["phase_two"]
    assert dialogue.HABIT_JABS["turtle"] in lines["habit"]
    assert lines["boss_defeated"] == data.BOSSES["Fire"]["last_words"]
    assert dialogue.boss_lines("Fire", player, {"habit": "Gemini wrote this."})["habit"] == "Gemini wrote this."
    assert set(lines) == set(__import__("gemini").BOSS_EVENTS)


def test_boss_says_each_line_once():
    boss = combat.Boss("Fire", {"player_low": "Weak!"})
    player = combat.Player()
    player.health = 10
    assert len(boss.react(player)) == 1 and boss.react(player) == []


def test_merchant_talk_fits_the_customer():
    import dialogue

    elf = combat.Player("Elf")
    assert "elf" in dialogue.merchant_greeting(elf).lower()
    assert "Antidote" in dialogue.merchant_advice(elf, merchant().catalog(elf))


# ---------- Advisor ----------
def test_the_advisor_blocks_a_wind_up_and_heals_when_low():
    player = combat.Player()
    enemy = combat.Enemy(data.ENEMIES["Fire"])
    enemy.charging = True
    assert combat.suggest_action(player, enemy)[0] == "block"
    enemy.charging = False
    player.health = 20
    assert combat.suggest_action(player, enemy)[:2] == ("move", "Rally")


def test_command_names_can_be_shortened():
    import main

    assert main.match_name(["pot"], ["Health Potion", "Antidote"]) == "Health Potion"
    assert main.match_name(["kobold"], data.RACES) is None  # two kobolds: ambiguous
    assert main.match_name(["west"], data.RACES) == "Kobold (Western)"
    assert main.match_name(["elf"], data.RACES) == "Elf"


# ---------- Stellar effects ----------
def test_wildcard_fills_one_missing_theme():
    player = combat.Player()
    player.add_artifact("Ember Gauntlet", data.ITEMS["Fire"]["Ember Gauntlet"])
    unlocked = player.add_artifact("Gravity Well", data.ITEMS[settings.STELLAR]["Gravity Well"])
    assert {"Wildfire", "Steam"} <= set(unlocked)  # Fire plus one stand-in theme
    assert "Nightshade" not in player.synergies  # needs two themes you don't have


# ---------- New stats ----------
def dummy(health=200, attack=10, defense=0):
    enemy = combat.Enemy({**data.ENEMIES["Fire"], "stats": {}, "health": health, "attack": attack, "defense": defense})
    return enemy


def test_freeze_costs_the_victim_its_next_turn(monkeypatch):
    monkeypatch.setattr(combat, "roll", lambda percent: percent > 0)  # a 0% dodge still fails
    player = combat.Player()
    player.dodge = 0
    enemy = dummy()
    enemy.freeze_chance = 100
    combat.strike(enemy, player)
    assert player.stunned
    msgs, _ = combat.fight_round(player, enemy, "attack")
    assert "frozen" in msgs[0] and player.habits["attack"] == 0 and enemy.health == enemy.max_health


def test_lifesteal_thorns_crits_and_wards(monkeypatch):
    monkeypatch.setattr(combat, "roll", lambda percent: percent >= 100)  # nothing chancy happens unless certain
    player, enemy = combat.Player(), dummy()
    player.health = 50
    player.lifesteal, player.crit_chance = 50, 100
    result = combat.strike(player, enemy)
    assert result["crit"] and result["dealt"] == combat.hit_damage(player, enemy, settings.CRIT_MULTIPLIER)
    assert player.health == 50 + result["dealt"] // 2
    player.thorns, player.shield = 5, 3
    before, enemy_before = player.health, enemy.health
    result = combat.strike(enemy, player)
    assert result["absorbed"] == 3 and player.health == before - (result["dealt"] - 3)
    assert enemy.health == enemy_before - 5


def test_riposte_counters_a_dodge(monkeypatch):
    monkeypatch.setattr(combat, "roll", lambda percent: True)  # the dodge always succeeds
    player, enemy = combat.Player(), dummy()
    player.dodge, player.riposte = 50, 100
    result = combat.strike(enemy, player)
    assert result["miss"] == "dodge" and enemy.health == enemy.max_health - result["riposte"] > 0


def test_berserk_hits_harder_when_hurt():
    player, enemy = combat.Player("Half-Troll"), dummy()
    player.berserk = 50
    healthy = combat.hit_damage(player, enemy)
    player.health = 1
    assert combat.hit_damage(player, enemy) > healthy


def test_haste_brings_moves_back_sooner():
    player = combat.Player("Kobold (Eastern)")
    player.haste = 1
    player.start_fight()
    combat.use_move(player, dummy(), "Scamper")
    assert player.cooldowns["Scamper"] == data.MOVES["Scamper"]["cooldown"]  # one less than without haste


def test_quiet_and_trap_sense(monkeypatch):
    floor = dungeon.Floor("Fire", "")
    for _ in range(settings.QUIET_SEARCHES + 2):
        assert floor.make_noise(quiet=2) == (None, None)
    monkeypatch.setattr(dungeon, "roll", lambda percent: True)
    room = dungeon.Room((1, 0))
    room.kind = "trap"
    halfling = combat.Player("Halfling")
    assert "spot" in room.spring_trap(halfling, "Fire")[0] and halfling.health == halfling.max_health


# ---------- Races ----------
def test_new_race_moves(monkeypatch):
    monkeypatch.setattr(combat, "roll", lambda percent: True)
    halfling, enemy = combat.Player("Halfling"), dummy()
    assert combat.fight_round(halfling, enemy, "move", "Slip Away")[1] == "fled"
    assert combat.fight_round(halfling, combat.Boss("Fire"), "move", "Slip Away")[1] == "invalid"

    dwarf, enemy = combat.Player("Dwarf"), dummy()
    enemy.charging = True
    combat.fight_round(dwarf, enemy, "move", "Shield Bash")
    assert enemy.stunned and dwarf.focus > 1

    fae, enemy = combat.Player("Fae"), dummy()
    combat.fight_round(fae, enemy, "move", "Beguile")
    assert enemy.health == enemy.max_health - 0 and fae.health == fae.max_health  # it lost its turn

    gnome = combat.Player("Gnome")
    assert gnome.consumables["Health Potion"] == 2
    gnome.health = 10
    gnome.use("Health Potion")
    assert gnome.health == 10 + settings.POTION_HEAL * 3 // 2  # consumables work 50% better


# ---------- Several enemies, elites ----------
def test_a_pack_fight_ends_only_when_everyone_is_gone(monkeypatch):
    monkeypatch.setattr(combat, "roll", lambda percent: False)
    player = combat.Player()
    first, second = dummy(health=1), dummy(health=500)
    msgs, outcome = combat.fight_round(player, first, "attack", None, [first, second])
    assert outcome is None and not first.is_alive() and any("defeated" in m for m in msgs)
    monkeypatch.setattr(combat, "roll", lambda percent: True)
    assert combat.fight_round(player, second, "talk", None, [first, second])[1] == "won"  # one killed, one talked down
    assert second.departed == "pacified"


def test_area_attacks_hit_every_enemy():
    player = combat.Player()
    player.add_consumable("Fire Bomb")
    foes = [dummy(), dummy()]
    combat.fight_round(player, foes[0], "use", "Fire Bomb", foes)
    assert all(f.health <= f.max_health - settings.FIRE_BOMB_DAMAGE for f in foes)


def test_elites_are_tougher_and_pay_better(monkeypatch):
    plain = combat.make_monster(data.ENEMIES["Fire"], 1, "Fire")
    elite = combat.make_monster(data.ENEMIES["Fire"], 1, "Fire", "Raging")
    assert elite.is_elite and elite.name == "the Raging Ember Imp"
    assert elite.max_health > plain.max_health and elite.attack == plain.attack + 5
    monkeypatch.setattr(combat, "roll", lambda percent: True)
    player = combat.Player()
    combat.loot_enemy(player, elite)
    assert player.gold >= settings.ENEMY_GOLD[0] * 2 and player.consumables and player.artifacts


def test_floors_can_hold_packs_and_events():
    floors = [dungeon.Floor(settings.rng.choice(settings.THEMES), "", 3) for _ in range(150)]
    rooms = [r for f in floors for r in f.roomlist]
    assert any(len(r.enemies) == 2 for r in rooms)
    assert {r.event for r in rooms if r.kind == "event"} == set(data.EVENTS)
    assert any(e.is_elite for r in rooms for e in r.enemies)


# ---------- Events ----------
def event_room(kind, companion="Sera"):
    room = dungeon.Room((1, 0))
    room.kind, room.event, room.companion = "event", kind, companion
    return room


def picks(option):
    return lambda prompt, options: option if option in options else options[0]


def test_altar_trades_max_hp_for_an_artifact():
    player, floor = combat.Player(), dungeon.Floor("Fire", "")
    start = player.max_health
    event_room("altar").resolve_event(player, floor, picks("offer"))
    (item,) = player.artifacts.values()
    gained = item["stats"].get("max_health", 0)
    assert player.max_health == start - settings.ALTAR_COST + gained


def test_walking_away_leaves_the_event_for_later():
    room = event_room("fountain")
    room.resolve_event(combat.Player(), dungeon.Floor("Fire", ""), picks("leave"))
    assert not room.used


def test_a_chest_can_be_a_mimic(monkeypatch):
    monkeypatch.setattr(dungeon, "roll", lambda percent: True)
    _, enemy = event_room("chest").resolve_event(combat.Player(), dungeon.Floor("Fire", ""), picks("pick"))
    assert enemy and enemy.name == "the Mimic"


def test_the_forge_tempers_an_artifact():
    player = combat.Player()
    player.add_artifact("Molten Edge", data.ITEMS["Fire"]["Molten Edge"])
    attack = player.attack
    event_room("forge").resolve_event(player, dungeon.Floor("Fire", ""), picks("Molten Edge"))
    assert player.attack == attack + 10 and player.self_damage_per_turn == 3  # the drawback doesn't grow


def test_artifacts_upgrade_twice_at_most():
    player = combat.Player()
    player.add_artifact("Sunlance", data.ITEMS["Light"]["Sunlance"])
    assert player.upgrade_artifact("Sunlance")[0] and player.upgrade_artifact("Sunlance")[0]
    assert not player.upgrade_artifact("Sunlance")[0] and player.pierce == 6 + 3 + 3
    room = merchant()
    player.add_artifact("Exo Frame", data.ITEMS["Tech"]["Exo Frame"])
    player.gold = room.temper_price(player, "Exo Frame")
    assert room.temper(player, "Exo Frame")[0] and player.gold == 0


# ---------- Companions ----------
def test_recruiting_a_companion(monkeypatch):
    monkeypatch.setattr(dungeon, "roll", lambda percent: True)
    player = combat.Player()
    room = event_room("campfire", "Grukka")
    room.resolve_event(player, dungeon.Floor("Fire", "", 2), picks("recruit"))
    assert player.companion.name == "Grukka" and room.used
    assert player.companion.attack == data.COMPANIONS["Grukka"]["attack"] + 2 * settings.COMPANION_GROWTH["attack"]


def test_every_race_has_a_companion_with_a_working_ability():
    assert {c["race"] for c in data.COMPANIONS.values()} == set(data.RACES)
    assert {c["ability"] for c in data.COMPANIONS.values()} == set(combat.COMPANION_ABILITIES)
    for name in data.COMPANIONS:
        player = combat.Player()
        player.companion = combat.Companion(name)
        player.health, player.poison = 30, 5
        foes = [dummy(), dummy()]
        msgs = player.companion.act(player, foes[0], foes)
        assert msgs, name


def test_a_companion_fights_and_tells_their_story():
    player = combat.Player()
    player.companion = combat.Companion("Lirien")
    enemy = dummy()
    combat.fight_round(player, enemy, "block")
    assert enemy.health < enemy.max_health  # Lirien shot it
    companion = player.companion
    assert "nothing more" in companion.tell()[0]
    for _ in companion.story:
        companion.new_floor()
        companion.tell()
    assert companion.bonded


def test_a_knocked_out_companion_gets_back_up_next_floor():
    companion = combat.Companion("Mosk")
    companion.health = 0
    companion.new_floor()
    assert companion.is_alive()


# ---------- Boss memory ----------
def test_the_boss_remembers_what_its_servants_saw():
    player = combat.Player()
    player.tells = {True: [20, 20], False: [20, 0]}
    boss = combat.Boss("Fire")
    fresh = boss.block_chance(True)
    assert boss.learn_from(player) and boss.block_chance(True) > fresh
    assert combat.Boss("Fire").learn_from(combat.Player()) is None


def test_monsters_report_your_habits():
    player = combat.Player()
    enemy = dummy()
    combat.fight_round(player, enemy, "block")
    assert player.tells[False] == [1, 1]


# ---------- Monte Carlo boss ----------
def test_the_mcts_boss_picks_a_legal_move_without_touching_the_game_dice():
    import mcts

    boss, player = combat.Boss("Tech"), combat.Player()
    before = settings.rng.getstate()
    move = mcts.MCTSPlanner(iterations=20, seed=1).choose(boss, player, None)
    assert move in boss.legal_moves() and settings.rng.getstate() == before
    boss.policy = mcts.MCTSPlanner(iterations=10, seed=1)
    assert combat.fight_round(player, boss, "attack")[1] in (None, "won", "lost")


# ---------- Bleed and the newer stats ----------
def test_bleed_doesnt_fade_halves_healing_and_stops_when_the_wound_closes():
    player = combat.Player()
    player.health = 50
    combat.apply_bleed(player, 4)
    assert player.heal(10) == 5  # halved
    taken = []
    while player.bleed:
        before = player.health
        player.end_of_turn()
        taken.append(before - player.health)
    assert taken == [4] * settings.BLEED_TURNS
    combat.apply_bleed(player, 4)
    player.add_consumable("Bandage")
    assert player.use("Bandage")[0] and not player.bleed


def test_constructs_shrug_off_bleed_poison_and_blindness_but_potions_half_work():
    construct = combat.Player("Construct")
    assert combat.apply_bleed(construct, 5) == [] and not construct.bleed
    enemy = dummy()
    enemy.poison_per_hit, enemy.blind_chance = 5, 100
    construct.dodge = -100
    combat.strike(enemy, construct)
    assert not construct.poison and not construct.blinded
    construct.health = 10
    construct.add_consumable("Health Potion")
    construct.use("Health Potion")
    assert construct.health == 10 + settings.POTION_HEAL // 2


def test_sap_weakens_and_the_player_gets_it_back(monkeypatch):
    monkeypatch.setattr(combat, "roll", lambda percent: percent > 0)
    player = combat.Player()
    player.dodge = 0
    enemy = dummy()
    enemy.sap = 5
    attack = player.attack
    for _ in range(3):
        combat.strike(enemy, player)
    assert player.attack == attack - settings.SAP_CAP
    player.end_fight()
    assert player.attack == attack


def test_chain_reflect_ironclad_turret_aegis_and_sandblind(monkeypatch):
    monkeypatch.setattr(combat, "roll", lambda percent: False)
    player = combat.Player()
    foes = [dummy(), dummy()]
    player.chain = 50
    combat.fight_round(player, foes[0], "attack", None, foes)
    assert foes[1].health < foes[1].max_health  # the hit arced over
    enemy = dummy()
    enemy.reflect = 50
    before = player.health
    result = combat.strike(player, enemy)
    assert player.health == before - result["mirrored"] and result["mirrored"] > 0
    plain = combat.hit_damage(player, enemy)
    player.ironclad = 100
    assert combat.hit_damage(player, enemy) > plain
    player.ironclad = 0
    player.turret, player.aegis, player.sandblind = 5, 12, 1
    player.start_fight()
    assert player.shield == 12 and player.blinded
    enemy = dummy()
    combat.fight_round(player, enemy, "block")
    assert enemy.health == enemy.max_health - 5


def test_resonance_stuns(monkeypatch):
    monkeypatch.setattr(combat, "roll", lambda percent: percent > 0)
    player, enemy = combat.Player(), dummy()
    enemy.dodge = 0
    player.resonance = 100
    assert combat.strike(player, enemy)["dazed"] and enemy.stunned


def test_a_revenant_cheats_death_once():
    player = combat.Player("Revenant")
    player.health = 0
    assert player.is_alive() and player.revives == 0
    assert combat.revival_messages(player) and not combat.revival_messages(player)
    player.health = 0
    assert not player.is_alive()


# ---------- Races ----------
def test_affinity_and_second_moves():
    player = combat.Player("Dwarf")
    enemy = dummy()
    plain = combat.hit_damage(player, enemy)
    assert player.enter_floor("Ground", 0) == [] and combat.hit_damage(player, enemy) > plain
    player.enter_floor("Air", 1)
    assert combat.hit_damage(player, enemy) < plain
    assert player.enter_floor("Fire", 2) == ["Stoneskin"] and "Stoneskin" in player.moves()


def test_every_race_has_two_moves_affinities_and_lines():
    import dialogue

    for race in data.RACES:
        moves = [m for m, info in data.MOVES.items() if info["source"] == race]
        assert len(moves) == 2 and sum("depth" in data.MOVES[m] for m in moves) == 1, race
        assert data.RACES[race]["affinity"] in settings.THEMES and data.RACES[race]["bane"] in settings.THEMES
        assert race in dialogue.RACE_JABS and race in dialogue.TALK_LINES and race in data.MERCHANTS


def test_every_move_works_in_a_fresh_fight():
    for name, info in data.MOVES.items():
        player = combat.Player(info["source"] if info["source"] in data.RACES else "Human")
        player.synergies, player.depth, player.gold, player.health = list(data.SYNERGIES), 9, 100, 50
        player.companion = combat.Companion("Sera")
        foes = [dummy(), dummy()]
        player.start_fight()
        msgs, outcome = combat.fight_round(player, foes[0], "move", name, foes)
        assert outcome != "invalid" and msgs, name


def test_haste_never_lets_a_move_be_chained_every_round():
    # A Fae with lots of haste once charmed a monster every round forever, so nobody ever acted
    fae = combat.Player("Fae")
    fae.haste = 9
    fae.start_fight()
    combat.use_move(fae, dummy(), "Beguile")
    fae.tick_cooldowns()  # the end of the round it was used in
    assert not fae.move_ready("Beguile")  # it sits out the next round, however much haste you have
    fae.tick_cooldowns()
    assert fae.move_ready("Beguile")


def test_the_advisor_doesnt_spend_turns_charming_minor_monsters():
    fae = combat.Player("Fae")
    assert combat.suggest_action(fae, dummy())[:2] != ("move", "Beguile")
    assert combat.suggest_action(fae, combat.Boss("Fire"))[:2] in (("move", "Beguile"), ("talk", None))


# ---------- Attunement and legendaries ----------
def test_three_artifacts_of_a_theme_attune_you():
    player = combat.Player()
    names = list(data.ITEMS["Storm"])[:3]
    unlocked = [player.add_artifact(n, data.ITEMS["Storm"][n]) for n in names]
    assert unlocked[-1] == ["Storm Attunement"] and player.attuned == ["Storm"]
    assert any("attuned" in m for m in combat.synergy_messages(unlocked[-1]))


def test_every_theme_has_a_legendary_attunement_hazard_and_two_bosses():
    for theme in settings.THEMES:
        assert sum(info["theme"] == theme for info in data.LEGENDARIES.values()) == 1, theme
        assert theme in data.ATTUNEMENTS and theme in data.HAZARDS and theme in data.IDENTITIES
        assert len(data.THEME_BOSSES[theme]) == 2 and theme in data.ALT_ENEMIES
    for key, boss in data.BOSSES.items():
        for field in ("name", "intro", "taunt", "story", "last_words", "rumor", "epilogue", "accord", "phase_two"):
            assert boss[field], (key, field)


def test_searches_can_turn_up_the_floors_legendary(monkeypatch):
    monkeypatch.setattr(dungeon, "roll", lambda percent: True)
    finds = dungeon.Room((1, 0)).inspect("Fire", {})
    assert finds[0] == ("artifact", "Heart of the Inferno")
    assert data.item_info("Heart of the Inferno")["stats"]["attack"] == 14


# ---------- Floors ----------
def test_hazards_spare_a_race_at_home(monkeypatch):
    monkeypatch.setattr(dungeon, "roll", lambda percent: True)
    floor = dungeon.Floor("Ground", "")
    dwarf, human = combat.Player("Dwarf"), combat.Player()
    assert floor.hazard(dwarf, "enter") == [] and dwarf.health == dwarf.max_health
    assert floor.hazard(human, "enter") and human.health < human.max_health
    for theme in settings.THEMES:  # every hazard does something (to a race that isn't at home there)
        player = combat.Player("Human" if theme != "Light" else "Orc")
        player.gold = 20
        trigger = data.HAZARDS[theme]["trigger"]
        assert dungeon.Floor(theme, "").hazard(player, trigger), theme


def test_darkness_hides_rooms_you_havent_entered():
    floor = dungeon.Floor("Darkness", "")
    assert "?" not in floor.render_map(floor.start)


def test_floors_use_both_kinds_of_monster_and_hard_mode_brings_more_elites():
    floor, hard = dungeon.Floor("Fire", "", 2), dungeon.Floor("Fire", "", 2, hard=True)
    names = {floor.spawn_enemy().name.split()[-1] for _ in range(200)}
    assert {"Imp", "Hound"} <= names
    assert sum(hard.spawn_enemy().is_elite for _ in range(400)) > sum(floor.spawn_enemy().is_elite for _ in range(400))


def test_merchants_of_every_race_with_specialties_and_kin_prices():
    player = combat.Player("Dwarf")
    room = merchant()
    base = room.catalog(player)["Whetstone"][1]
    room.merchant = "Orc"  # sells upgrades cheap
    assert room.catalog(player)["Whetstone"][1] < base
    tempering = room.temper_price(player, "Exo Frame")
    room.merchant = "Dwarf"  # kin, and tempering is their specialty
    assert room.temper_price(player, "Exo Frame") < tempering
    player.artisan = 50
    assert room.temper_price(player, "Exo Frame") < tempering // 2 + 1
    assert "Hourglass" not in room.catalog(player)  # secret items are never sold


# ---------- Secret floors ----------
def test_secret_floors_unlock_from_what_you_did():
    player = combat.Player()
    assert dungeon.secret_unlocks(player) == []
    player.altars, player.shards, player.quiet_floors = settings.ALTARS_FOR_DEEP, settings.MIRROR_SHARDS, 3
    player.companion = combat.Companion("Briar")
    player.companion.bonded, player.pacified = True, settings.PACIFIED_FOR_COURT
    unlocked = dungeon.secret_unlocks(player, ["won", "spared", "persuaded"])
    assert unlocked == settings.SECRET_THEMES


def test_entering_a_secret_floor_swaps_the_last_floor_and_boss():
    run = dungeon.Dungeon("Human", offline=True)
    run.enter_final(settings.FAE_COURT)
    assert run.boss_key == settings.FAE_COURT and run.floors[-1].theme == settings.FAE_COURT
    riddles = [r for r in run.floors[-1].roomlist if r.riddle]
    player = combat.Player()
    _, options, answer = riddles[0].riddle
    riddles[0].resolve_event(player, run.floors[-1], picks(answer))
    assert player.favors == 1


def test_the_hunger_devours_artifacts_and_gives_them_back():
    player = combat.Player()
    player.add_artifact("Molten Edge", data.ITEMS["Fire"]["Molten Edge"])
    attack = player.attack
    boss = combat.Boss(settings.HUNGERING_DEEP)
    for _ in range(settings.DEVOUR_EVERY):
        boss.round_start(player)
    assert player.attack == attack - 20 and boss.devoured == ["Molten Edge"]
    assert boss.release(player) and player.attack == attack


def test_the_mirror_copies_you_and_the_court_resists_weapons():
    player = combat.Player("Catfolk")
    player.lifesteal, player.favors = 30, 2
    mirror = combat.Boss(settings.MIRROR, player=player)
    assert mirror.lifesteal == 30 and mirror.crit_chance == player.crit_chance and mirror.max_health > player.max_health
    court = combat.Boss(settings.FAE_COURT, player=player)
    assert court.resolve == settings.PERSUADE_CHECKS + 2 - 2
    assert combat.hit_damage(player, court) < combat.hit_damage(player, combat.Boss("Fire"))
    assert combat.talk_chance(player, court) > combat.talk_chance(player, combat.Boss("Fire"))


def test_the_timekeeper_acts_twice_and_rewinds_once():
    boss = combat.Boss(settings.CHRONOS)
    player = combat.Player()
    turns = []
    for _ in range(settings.CHRONOS_DOUBLE_EVERY):
        boss.round_start(player)
        turns.append(boss.turns())
    assert turns[-1] == 2 and turns[0] == 1
    boss.health = 10
    boss.round_start(player)
    assert boss.health > 10 and boss.rewound


def test_the_dungeon_heart_shifts_themes():
    boss, player = combat.Boss(settings.DUNGEON_HEART), combat.Player()
    msgs = boss.round_start(player)
    assert msgs and boss.shift == data.BOSSES[next(t for t in settings.THEMES if t in msgs[0])]["stats"]


def test_progress_remembers_endings(tmp_path, monkeypatch):
    import progress

    monkeypatch.setattr(settings, "PROGRESS_FILE", str(tmp_path / "progress.json"))
    assert progress.endings_seen() == set()
    assert progress.record_ending("spared") and not progress.record_ending("spared")
    assert not progress.record_ending("lost")
    assert progress.endings_seen() == {"spared"}


def test_the_hourglass_turns_back_your_wounds():
    player = combat.Player()
    player.add_consumable("Hourglass")
    player.health_history = [100, 90]
    player.health = 40
    assert player.use("Hourglass", enemy=dummy())[0] and player.health == 100
    assert "Hourglass" not in data.COMMON_CONSUMABLES


# ---------- Race-aware dialogue ----------
def test_every_race_and_build_combination_hears_different_lines():
    import dialogue

    seen = set()
    for race in data.RACES:
        for theme in list(settings.THEMES) + [None]:
            player = combat.Player(race)
            if theme:
                name = next(iter(data.ITEMS[theme]))
                player.add_artifact(name, data.ITEMS[theme][name])
            line = dialogue.boss_lines("Fire", player)["phase_two"]
            seen.add((dialogue.RACE_JABS[race][0], dialogue.BUILD_JABS[theme][0]))
            assert dialogue.RACE_JABS[race][0] in line and dialogue.BUILD_JABS[theme][0] in line
    assert len(seen) == len(data.RACES) * (len(settings.THEMES) + 1)
    player = combat.Player("Orc")
    assert dialogue.merchant_greeting(player, "Orc") != dialogue.merchant_greeting(player, "Elf")
    assert "growl" in dialogue.talk_line(player, dummy())


# ---------- Colors (#11) ----------
def test_colors_can_be_turned_off(monkeypatch):
    monkeypatch.setattr(colors, "COLOR", False)
    assert colors.red("hit") == "hit" and colors.bold(colors.cyan("x")) == "x"
    monkeypatch.setattr(colors, "COLOR", True)
    assert colors.red("hit") != "hit"


# ---------- Module split ----------
GAME_MODULES = [settings, colors, data, combat, dungeon, simulate, __import__("dialogue")]


def test_set_color_reaches_messages_built_in_other_modules():
    colors.set_color(False)
    try:
        msgs, _ = combat.fight_round(combat.Player(), combat.Enemy(data.ENEMIES["Fire"]), "attack")
        assert msgs and not any("\033[" in m for m in msgs)
    finally:
        colors.set_color(True)


def test_no_module_keeps_its_own_copy_of_the_color_switch():
    # `from colors import COLOR` would copy the value, and set_color() would never reach it
    for module in GAME_MODULES:
        if module is not colors:
            assert not hasattr(module, "COLOR"), module.__name__


def test_every_module_shares_one_random_generator():
    # Seeding works only if nobody holds a different Random object
    assert combat.rng is settings.rng and dungeon.rng is settings.rng


# ---------- Balance ----------
@pytest.mark.slow
def test_every_boss_is_beatable_but_not_easy():
    settings.rng.seed(0)
    for key in simulate.NORMAL_BOSSES:
        rate = simulate.win_rate(key, runs=200)
        assert 0.30 <= rate <= 0.70, f"{key}: {rate:.0%}"
    for key in simulate.SPECIAL_BOSSES:  # Stellar and the secret floors may be harder
        rate = simulate.win_rate(key, runs=200)
        assert 0.20 <= rate <= 0.65, f"{key}: {rate:.0%}"


@pytest.mark.slow
def test_no_race_is_far_ahead():
    settings.rng.seed(0)
    rates = {}
    for race in data.RACES:
        rates[race] = sum(simulate.play_run(settings.rng.choice(simulate.NORMAL_BOSSES), race) for _ in range(300)) / 300
    assert max(rates.values()) - min(rates.values()) <= 0.20, rates
