"""A Monte Carlo tree search (MCTS) boss, and an experiment comparing it with the expectimax boss.

Expectimax (combat.Enemy.expectimax) searches a hand-written model of the fight: expected
damage, poison, focus and a dozen other effects, each written in by hand. MCTS instead copies the
real fight and plays it forward with the real rules and dice, many times, keeping a search tree
over the boss's own choices (open-loop UCT: nodes are sequences of boss moves; the dice and the
player's replies are sampled, not branched on). Whatever the rules do - freezes, crits, lifesteal,
companions, thorns - it sees for free, at the cost of noise and speed.

Both planners model the player the same way: the boss's learned block_chance().

Play against it:  python main.py --difficulty hard
Run the comparison:  python mcts.py [fights per boss] [seed]"""

import copy
import math
import random
import sys
import time
from collections import Counter

import combat
import settings
import simulate
from settings import BOSS_SELF_DAMAGE_WEIGHT, KILL_BONUS, MCTS_EXPLORATION, MCTS_HORIZON, MCTS_ITERATIONS, rng


class Node:
    def __init__(self):
        self.children = {}  # boss move -> Node
        self.visits = 0
        self.total = 0.0  # sum of rewards through this node


class MCTSPlanner:
    """A boss policy: set boss.policy = MCTSPlanner() and the boss plans with MCTS."""

    def __init__(self, iterations=MCTS_ITERATIONS, horizon=MCTS_HORIZON, exploration=MCTS_EXPLORATION, seed=None):
        self.iterations = iterations
        self.horizon = horizon  # rounds each simulated future runs
        self.exploration = exploration
        self.rand = random.Random(seed)  # its own dice for choosing seeds and moves
        self.decision_times = []

    def __call__(self, boss, player, stance):
        return self.choose(boss, player, stance)

    def choose(self, boss, player, stance):
        """The boss's move this turn. The player has already acted; their stance is set."""
        start = time.perf_counter()
        root = Node()
        self.low, self.high = math.inf, -math.inf  # reward range seen, to normalize for UCT
        saved = rng.getstate()  # the futures roll the shared dice; put them back after
        policy, boss.policy = boss.policy, None  # don't copy the planner into its own futures
        try:
            for _ in range(self.iterations):
                rng.seed(self.rand.getrandbits(64))
                future_player, future_boss = copy.deepcopy((player, boss))
                path, reward = self.play_out(root, future_player, future_boss)
                self.low, self.high = min(self.low, reward), max(self.high, reward)
                for node in path:
                    node.visits += 1
                    node.total += reward
        finally:
            boss.policy = policy
            rng.setstate(saved)
        self.decision_times.append(time.perf_counter() - start)
        return max(root.children, key=lambda move: root.children[move].visits)

    def select(self, node, moves):
        """UCT: the child with the best normalized average plus an exploration bonus."""
        spread = self.high - self.low

        def score(move):
            child = node.children[move]
            mean = child.total / child.visits
            value = (mean - self.low) / spread if spread > 0 else 0.5
            return value + self.exploration * math.sqrt(math.log(node.visits + 1) / child.visits)
        return max(moves, key=score)

    def play_out(self, root, player, boss):
        """One iteration: walk the tree with UCT, add one new node, then roll out at random.
        Returns (nodes visited, reward for the boss)."""
        node, path, in_tree = root, [root], True

        def policy(enemy, _player, _stance):
            nonlocal node, in_tree
            moves = enemy.legal_moves()
            if not in_tree:
                return self.rand.choice(moves)  # rollout
            untried = [m for m in moves if m not in node.children]
            if untried:  # expansion: the first new node ends the walk down the tree
                move = self.rand.choice(untried)
                node.children[move] = Node()
                in_tree = False
            else:
                move = self.select(node, [m for m in moves if m in node.children])
            node = node.children[move]
            path.append(node)
            return move

        boss.policy = policy
        player_hp, boss_hp = player.health + player.shield, boss.health
        foes = [boss]
        # Finish this round from the boss's turn on, exactly as fight_round would
        boss.take_turn(player)
        if player.is_alive() and boss.is_alive():
            for fighter in (player, player.companion, boss):
                if fighter and fighter.is_alive():
                    fighter.end_of_turn()
            player.tick_cooldowns()
        # Then whole rounds, with the player behaving as the boss believes they do
        for _ in range(self.horizon):
            if not (player.is_alive() and boss.is_alive()):
                break
            blocks = self.rand.random() < boss.block_chance(boss.charging)
            _, outcome = combat.fight_round(player, boss, "block" if blocks else "attack", None, foes)
            if outcome not in (None, "invalid"):
                break
        reward = (player_hp - player.health - player.shield) - BOSS_SELF_DAMAGE_WEIGHT * (boss_hp - boss.health)
        reward += KILL_BONUS * (not player.is_alive()) - KILL_BONUS * (not boss.is_alive())
        return path, reward


# ---------- The experiment ----------
def always_block_windups(player, enemy, foes):
    return ("block", None) if enemy.charging else ("attack", None)


def never_block(player, enemy, foes):
    return "attack", None


def advisor(player, enemy, foes):
    return combat.suggest_action(player, enemy, foes)[:2]


def duel(player, theme, planner, seed, strategy=advisor, max_rounds=300):
    """One boss fight on a copy of `player`, with `planner` (None for expectimax).
    Returns a dict of what happened."""
    player = copy.deepcopy(player)
    boss = combat.Boss(theme, player=player)
    boss.learn_from(player)
    moves = Counter()
    planner_times = []

    def recorded(enemy, p, stance):
        start = time.perf_counter()
        move = planner(enemy, p, stance) if planner else enemy.expectimax(p, stance)
        planner_times.append(time.perf_counter() - start)
        moves[move] += 1
        return move
    boss.policy = recorded
    rng.seed(seed)
    player.start_fight()
    outcome, rounds = "lost", 0
    for rounds in range(1, max_rounds + 1):
        action, arg = strategy(player, boss, [boss])
        _, outcome = combat.fight_round(player, boss, action, arg, [boss])
        if outcome == "invalid":
            _, outcome = combat.fight_round(player, boss, "attack", None, [boss])
        if outcome not in (None, "invalid"):
            break
    return {"boss_won": outcome == "lost", "rounds": rounds, "player_hp": max(0, player.health) / player.max_health,
            "boss_hp": max(0, boss.health) / boss.max_health, "moves": moves, "times": planner_times}


def summarize(results):
    n = len(results)
    moves = sum((r["moves"] for r in results), Counter())
    times = [t for r in results for t in r["times"]]
    total_moves = sum(moves.values()) or 1
    return {
        "boss win %": 100 * sum(r["boss_won"] for r in results) / n,
        "rounds": sum(r["rounds"] for r in results) / n,
        "player HP left %": 100 * sum(r["player_hp"] for r in results) / n,
        "boss HP left %": 100 * sum(r["boss_hp"] for r in results) / n,
        "ms / decision": 1000 * sum(times) / max(1, len(times)),
        "moves %": {m: round(100 * c / total_moves) for m, c in moves.most_common()},
    }


def snapshots(per_boss, seed):
    """Players standing at each boss's door, made by the simulator: (theme, player) pairs."""
    settings.rng.seed(seed)
    found = []
    for theme in settings.THEMES + [settings.STELLAR]:
        players = []
        while len(players) < per_boss:
            player = simulate.reach_boss(theme, settings.rng.choice(list(combat.RACES)))
            if player:
                players.append(player)
        found += [(theme, p) for p in players]
    return found


def agreement(pairs, samples, seed):
    """How often MCTS picks the same move as expectimax, at decision points from real fights."""
    states, chooser = [], random.Random(seed)

    def collect(enemy, p, stance):
        if chooser.random() < 0.3 and len(states) < samples:
            states.append(copy.deepcopy((enemy, p, stance)))
        return enemy.expectimax(p, stance)
    for i, (theme, player) in enumerate(pairs):
        if len(states) >= samples:
            break
        duel(player, theme, collect, seed + i)
    planner, same, table = MCTSPlanner(seed=seed), 0, Counter()
    for boss, player, stance in states:
        boss.policy = None
        e = boss.expectimax(player, stance)
        m = planner.choose(boss, player, stance)
        same += e == m
        table[(e, m)] += 1
    return same / max(1, len(states)), table, len(states)


def compare(per_boss=8, seed=0):
    pairs = snapshots(per_boss, seed)
    print(f"{len(pairs)} boss fights per planner ({per_boss} per boss, {len(settings.THEMES) + 1} bosses), "
          f"MCTS {MCTS_ITERATIONS} iterations x {MCTS_HORIZON}-round horizon\n")
    for name, strategy in (("advisor", advisor), ("always blocks wind-ups", always_block_windups),
                           ("never blocks", never_block)):
        print(f"Player strategy: {name}")
        for label, make in (("expectimax", lambda: None), ("MCTS", lambda: MCTSPlanner(seed=seed))):
            start = time.perf_counter()
            results = [duel(p, theme, make(), seed + i, strategy) for i, (theme, p) in enumerate(pairs)]
            row = summarize(results)
            print(f"  {label:10} " + "  ".join(f"{k} {v:.1f}" if isinstance(v, float) else f"{k} {v}"
                                               for k, v in row.items())
                  + f"  ({time.perf_counter() - start:.0f}s)")
        print()
    rate, table, n = agreement(pairs, 150, seed)
    print(f"Agreement on {n} decision points from expectimax fights: {rate:.0%}")
    for (e, m), count in table.most_common():
        print(f"  expectimax {e:7} / MCTS {m:7}: {count}")
    print("\nBy boss (advisor player), boss win %:")
    for theme in settings.THEMES + [settings.STELLAR]:
        own = [(t, p) for t, p in pairs if t == theme]
        e = summarize([duel(p, t, None, seed + i) for i, (t, p) in enumerate(own)])["boss win %"]
        m = summarize([duel(p, t, MCTSPlanner(seed=seed), seed + i) for i, (t, p) in enumerate(own)])["boss win %"]
        print(f"  {theme:9} expectimax {e:5.1f}   MCTS {m:5.1f}")


if __name__ == "__main__":
    compare(int(sys.argv[1]) if len(sys.argv) > 1 else 8, int(sys.argv[2]) if len(sys.argv) > 2 else 0)
