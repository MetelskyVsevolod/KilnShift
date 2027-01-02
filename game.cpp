#include <rivet/grid.hpp>
using namespace rivet;
namespace {
constexpr int W = 15, H = 9;
constexpr char layout[] =
#include "floor.inc"
    ;
static_assert(sizeof(layout) == W * H + 1);
Grid<W, H> board;
Cell player, drones[2];
int turn, cores, hp, cooldown, status;
bool drone_phase(int parity, int recharge) {
  return parity == 0 && recharge < 4;
}
// Forecast accepted turns without another pulse or an early escape.
int drone_eta() {
  if (status)
    return 0;
  int recharge = cooldown;
  for (int n = 1; n <= 3; ++n) {
    if (recharge)
      --recharge;
    if (drone_phase((turn % 2 + n) % 2, recharge))
      return n;
  }
  return 0;
}
bool open(Cell p) {
  return board.inside(p) && board.get(p) != '#' && board.get(p) != '+';
}
} // namespace
extern "C" {
void reset(unsigned seed) {
  Random rng{seed};
  turn = cores = cooldown = status = 0;
  hp = 3;
  int n = 0;
  for (int y = 0; y < H; y++)
    for (int x = 0; x < W; x++) {
      Cell p{x, y};
      char c = layout[y * W + x];
      if (c == '@') {
        player = p;
        c = '.';
      }
      if (c == 'D') {
        drones[n++] = p;
        c = '.';
      }
      if (c == '+' && (rng.next() >> 31))
        c = '.';
      board.set(p, c);
    }
}
// 0..3 cardinal movement, 4 wait, 5 pulse. Invalid actions never spend a turn.
// Stable reason codes shared by the browser and the native agent.
enum Block { allowed, wall, crate, drone, charging, finished, invalid };
int block_reason(int action) {
  if (action < 0 || action > 5)
    return invalid;
  if (status)
    return finished;
  if (action == 5)
    return cooldown ? charging : allowed;
  if (action == 4)
    return allowed;
  Cell dest = player + directions[action];
  if (!open(dest))
    return board.get(dest) == '+' ? crate : wall;
  return dest == drones[0] || dest == drones[1] ? drone : allowed;
}
int can_act(int action) { return block_reason(action) == allowed; }
int act(int action) {
  if (!can_act(action))
    return 0;
  if (action < 4)
    player = player + directions[action];
  if (action == 5) {
    cooldown = 5;
    for (int y = 0; y < H; y++)
      for (int x = 0; x < W; x++) {
        Cell p{x, y};
        if (board.get(p) == '+' && player.distance(p) <= 2)
          board.set(p, '.');
      }
  } else if (cooldown)
    cooldown--;
  turn++;
  if (board.get(player) == '*') {
    cores++;
    board.set(player, '.');
  }
  if (board.get(player) == 'E' && cores == 3) {
    status = 1;
    return 1;
  }
  if (drone_phase(turn % 2, cooldown)) {
    for (int i = 0; i < 2; i++) {
      Cell next = board.step(drones[i], player, [&](Cell p) {
        return open(p) && p != drones[1 - i];
      });
      if (next == player) {
        if (--hp == 0) {
          status = 2;
          break;
        }
      } else
        drones[i] = next;
    }
  }
  return 1;
}
int read_state(int key) {
  if (key == 12) {
    // Waiting keeps the player stationary. Only adjacent drones can hit.
    if (drone_eta() != 1)
      return 0;
    int hits = 0;
    for (Cell drone : drones)
      if (drone.distance(player) == 1 && hits < hp)
        ++hits;
    return hits;
  }
  if (key == 11)
    return drone_eta();
  const int fields[] = {turn,        cores,       hp,         cooldown,
                        status,      player.x,    player.y,   drones[0].x,
                        drones[0].y, drones[1].x, drones[1].y};
  return key >= 0 && key < 11 ? fields[key] : -1;
}
int tile(int x, int y) { return board.get({x, y}); }
}
