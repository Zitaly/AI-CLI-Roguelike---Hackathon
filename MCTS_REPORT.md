# Monte Carlo Tree Search vs. Expectimax for the Boss AI

The final boss decides one move each turn: **attack**, **charge** (wind up, then hit for 3x),
**feint** (looks exactly like a charge, then hits for 1.5x straight through a block) or **guard**
(weakens the player's next hit; never twice in a row). This report compares the existing planner,
depth-limited **expectimax**, with a new **Monte Carlo tree search (MCTS)** planner
([mcts.py](mcts.py)). Both are in the game: `python main.py --difficulty hard` (hard mode).

## The two planners

| | Expectimax (`combat.Enemy.expectimax`) | MCTS (`mcts.MCTSPlanner`) |
|---|---|---|
| Model of the fight | Hand-written. Expected damage plus about a dozen effects (poison, focus, ward, crits, thorns, riposte, lifesteal, freeze, supernova, orbit, gravity, starfall), each added by hand. | The real game. It deep-copies the fight and plays it forward with the real rules and dice. |
| Search | Exact expectation over the player's block/attack (chance nodes) and the boss's moves (max nodes), 3 boss turns deep. | Open-loop UCT over sequences of boss moves (150 iterations, 4-round horizon). Dice and player replies are sampled, not branched on. Random rollouts after the tree. |
| Player model | `block_chance()`: a prior learned from this run's monsters (boss memory) and updated every round. | The same `block_chance()`, sampled. |
| Value | Damage dealt − 0.8 × damage taken, +100 for a kill. | The same reward, measured on the simulated outcome. |
| Deterministic? | Yes | No (its own seeded RNG; it restores the game's dice afterwards) |

Both use the same reward and the same model of the player, so the comparison isolates **how they
search**: an exact search over a simplified model, against a sampled search over the real rules.

## Setup

* **Players:** for each of the 13 bosses, 8 players made by the balance simulator playing the floors
  for real (random race, the gear and companion they ended up with): 104 boss fights.
* **Fairness:** each fight is replayed against both planners from the same starting copy and the
  same dice seed (common random numbers).
* **Player strategies:**
  1. *advisor*: the in-game advisor that the balance numbers use
  2. *always blocks wind-ups*: blocks every wind-up, which feints are designed to punish
  3. *never blocks*: always attacks, which charges are designed to punish
* **Agreement:** decision points sampled from expectimax fights, re-solved by MCTS.

Reproduce: `python mcts.py 8 0` (fights per boss, seed).

## Results

104 fights per row. "Boss win %" is how often the boss killed the player.

| Player strategy | Planner | Boss win % | Rounds | Player HP left | Boss HP left | ms / decision | Moves (attack / charge / feint / guard) |
|---|---|---|---|---|---|---|---|
| advisor | expectimax | 38.5 | 17.3 | 52.5% | 30.2% | 0.3 | 68 / 13 / 7 / 11 |
| advisor | MCTS | 40.4 | 17.4 | 50.8% | 32.7% | 53.5 | 11 / 42 / 30 / 17 |
| always blocks wind-ups | expectimax | 35.6 | 20.0 | 55.3% | 18.1% | 0.3 | 74 / 2 / 6 / 18 |
| always blocks wind-ups | MCTS | 43.3 | 19.8 | 48.9% | 25.6% | 52.2 | 12 / 31 / 41 / 16 |
| never blocks | expectimax | 35.6 | 16.4 | 57.1% | 20.1% | 0.3 | 79 / 2 / 3 / 16 |
| never blocks | MCTS | **67.3** | 9.9 | 30.3% | 38.5% | 50.8 | 11 / 37 / 34 / 18 |

**Agreement:** on 150 decision points from expectimax fights, MCTS picked the same move **29%** of
the time. Nearly all the disagreements are expectimax choosing *attack* where MCTS chooses a wind-up
(*charge* 54 times, *feint* 26 times).

**By boss** (advisor player, 8 fights each; at this size one fight is 12.5 points, so treat single
bosses as noise):

| Boss | Fire | Water | Ground | Nature | Poison | Tech | Air | Darkness | Light | Ice | Blood | Arcane | Stellar |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| expectimax | 37.5 | 12.5 | 50.0 | 37.5 | 50.0 | 12.5 | 62.5 | 37.5 | 25.0 | 25.0 | 25.0 | 25.0 | 75.0 |
| MCTS | 50.0 | 12.5 | 50.0 | 37.5 | 50.0 | 25.0 | 50.0 | 50.0 | 37.5 | 50.0 | 37.5 | 37.5 | 37.5 |

## What the numbers say

**1. Against the real player (the advisor), the two planners are equally strong.** 38.5% against
40.4% is a 2-point difference on 104 fights, well within noise (one standard error is about 7
points). They get there very differently: expectimax mostly attacks, while MCTS winds up 72% of the
time. That points to a flat value landscape. Against a player who blocks wind-ups and counters, a
charge and two plain attacks are worth about the same, so small differences in modeling or sampling
tip the choice either way. That is also why they agree only 29% of the time without either being
clearly better.

**2. MCTS exploits a predictable player; expectimax does not.** Against a player who never blocks,
charging is obviously right (3x damage, unblocked). MCTS found it and won 67% of fights in about 10
rounds. Expectimax charged 2% of the time and won 36%, the same as against the real player.

The cause is a **self-confirming belief**, a classic opponent-modeling trap. Expectimax only learns
how you answer wind-ups by winding up (`turns_seen[True]` only grows while it is charging). Its prior
says you block wind-ups often (60%, raised further by boss memory from monsters that fought the
advisor), so it values charges low, never charges, and never sees the evidence that would change its
mind. MCTS breaks the loop by accident: its sampled, noisy search picks wind-ups often enough that
the boss observes your real reaction, `block_chance(True)` collapses, and from then on charging is
correct even by its own model.

Against a player who always blocks wind-ups, MCTS also comes out ahead (43% against 36%), mostly
through feints (41% of its moves), which are built to beat exactly that habit. That gap is about one
standard error, so it is suggestive rather than proven.

**3. MCTS models the whole game for free; expectimax pays for every rule by hand.** Freeze, lifesteal,
thorns, riposte, crits, wards, companions and multi-enemy effects all had to be written into
expectimax's value function one at a time. Companions still aren't in it, and its freeze value is a
rough guess. MCTS saw all of them on day one, because it runs the real `fight_round`.

**4. The price is speed and noise.** About 52 ms per decision against 0.3 ms (about 170x slower).
That is fine for a turn-based CLI (a boss fight costs under a second of thinking), but it makes
balance simulation slow and the boss non-deterministic. Its results also depend on the iteration
count, the horizon and the random rollout policy.

## Recommendation

* **Keep expectimax as the default.** It is fast, deterministic, explainable (the hint system and
  the boss's remarks line up with what it computes), and the game is balanced against it.
* **Offer MCTS as a hard mode.** Done: `--difficulty hard` (or choosing Hard at the start) gives the boss MCTS. It punishes predictable play, which is exactly
  what a hard mode should do.
* **Fix expectimax's belief trap with principled exploration** rather than replacing it. Sample the
  player's block rate from a Beta posterior (Thompson sampling) instead of using the point estimate,
  so a boss that is unsure about your wind-up reaction occasionally tests it. That keeps
  expectimax's speed and clarity and removes the blind spot MCTS exposed.
* **Possible MCTS improvements:** a smarter rollout policy (expectimax's own one-step choice instead
  of random moves), more iterations on the final decision, and companion and multi-enemy fights in
  the experiment.

## Limitations

* 8 fights per boss per strategy. The overall rows (104 fights) support the large effect (never
  blocks: 67% against 36%) but not small ones.
* Both planners model the player only by block rate. Neither predicts focus, special moves or items,
  which is part of why their advantage against the advisor is small.
* Scripted strategies only played the boss fight. The floors were played by the advisor, so boss
  memory starts both planners believing you block wind-ups.
