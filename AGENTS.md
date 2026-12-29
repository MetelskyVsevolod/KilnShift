# KilnShift automation
1. Read README.md and engine.rev. Run python3 build.py then python3 check.py from this directory.
2. Ask agent.py for its interface with {"describe":true} on stdin. Use one persistent subprocess per run. Reproduce issues by saving the seed and ordered input lines. Blocked actions leave the turn unchanged.
3. Edit floor.txt for layouts. Preserve 15 columns by 9 rows, one @ start, three * cells, two D drones and one E exit. Use # for wall, + for optional crate and . for floor. Build validates the shape and counts. Verify reachability by replaying an escape.
4. Keep game rules in game.cpp and rendering/input in view.html. Maintain matching state field order in agent.py. Preserve existing test coverage when changing replay fixtures.
5. Rebuild with python3 build.py --web and run python3 check.py --web for cross-target changes. Report any skipped checks. Never hand-edit build/ or silently change engine.rev.
6. For a web release run ./publish-page.sh with the pinned engine, review docs/index.html and commit it with the source. Never edit the generated page by hand.
