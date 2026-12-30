// Native build-time checks only. Breakable crates are passable for connectivity.
#include <cstdio>
#include <rivet/grid.hpp>

using Board = rivet::Grid<15, 9>;
int main() {
  char data[(Board::width + 2) * Board::height + 1];
  const unsigned n = std::fread(data, 1, sizeof(data), stdin);
  Board board;
  auto result = board.load(data, n, [](char c) {
    return c == '#' || c == '.' || c == '+' || c == '@' || c == '*' ||
           c == 'D' || c == 'E';
  });
  if (!result) {
    const char *reason = "invalid tile";
    switch (result.error) {
    case Board::LayoutError::shortRow: reason = "short row"; break;
    case Board::LayoutError::longRow: reason = "long row"; break;
    case Board::LayoutError::missingRow: reason = "missing row"; break;
    case Board::LayoutError::extraRow: reason = "extra row"; break;
    default: break;
    }
    std::fprintf(stderr, "floor.txt:%d:%d: %s\n", result.where.y + 1,
                 result.where.x + 1, reason);
    return 1;
  }
  rivet::Cell spawn{};
  int counts[128]{};
  for (int y = 0; y < Board::height; ++y)
    for (int x = 0; x < Board::width; ++x) {
      char tile = board.get({x, y});
      ++counts[static_cast<unsigned char>(tile)];
      if (tile == '@')
        spawn = {x, y};
    }
  if (counts['@'] != 1 || counts['*'] != 3 || counts['D'] != 2 || counts['E'] != 1) {
    std::fprintf(stderr, "floor.txt: expected one @, three *, two D and one E\n");
    return 1;
  }
  auto distances = board.distances(spawn, [&](rivet::Cell p) {
    return board.get(p) != '#';
  });
  bool valid = true;
  for (int y = 0; y < Board::height; ++y)
    for (int x = 0; x < Board::width; ++x) {
      char tile = board.get({x, y});
      if ((tile == '*' || tile == 'E') && distances.at({x, y}) < 0) {
        std::fprintf(stderr, "floor.txt:%d:%d: unreachable %c\n", y + 1, x + 1, tile);
        valid = false;
      }
    }
  return valid ? 0 : 1;
}
