# KilnShift
A turn-based foundry escape built on RivetStep. Recover the three amber cells and reach the top-right exit. Red drones advance on even turns. If they would step onto you, they damage your suit instead. A pulse stops the next drone advance and breaks crates within two orthogonal steps. It takes five subsequent turns to recharge.

**Play** with arrows or WASD, Space to pulse, period to wait and R to restart. Tap the on-screen buttons on mobile. This prototype contains one room. The browser starts with seed 7. Open **Scenario seed** below the controls,
enter a decimal integer from 0 to 4294967295 and select **Start scenario**.
Restart keeps that seed. Reloading restores 7. The same seed in the JSON agent
reproduces the initial crate layout.

操作ボタンの下の「シード値」を開き、0〜4294967295 の整数を入力して
「開始」を押します。再開始では同じ値を使い、ページを再読み込みすると
初期値の 7 に戻ります。エージェントでも同じ木箱の配置を再現できます。

## Build and verify
Use Linux with Python 3.10+ and a C++20 compiler. Place RivetStep and KilnShift side by side. The tested engine commit is recorded in `engine.rev`. Set `RIVET_ROOT` to try a different checkout.

```sh
cd KilnShift
python3 build.py
python3 check.py
printf '%s\n' '{"describe":true}' '{"reset":7}' '{"act":"down"}' '{"inspect":true}' | python3 agent.py
```

For the browser version, put Zig 0.13.0 on PATH or set ZIG to its executable. Install Python Playwright and Chromium for the browser tests.

```sh
python3 build.py --web
python3 check.py --web
```

Open `build/play.html` locally. It includes the compiled simulation and canvas renderer. The test compares all fields and tiles after each input with the headless simulation. No server, API keys or model calls are required.

## Agent interface v1
Send one JSON object per line to agent.py. Each process owns one isolated simulation. The first command can be `{"describe":true}` for a machine-readable action list and tile legend. Send `{"reset":7}` for a reproducible run. Each accepted action advances one turn. A blocked action returns an error and the unchanged state. Invalid requests return an error. Inspect with `{"inspect":true}` at any time.

The map is terrain only. Coordinates start at the top left. Player position is x,y and drones use d1x,d1y and d2x,d2y. Status is playing, caught or escaped. The interface accepts game actions only. Agents edit files using their own workspace permissions.

## 日本語
工場で電池を 3 個集め、右上の出口を目指します。矢印キーまたは WASD で移動、スペースでパルス、ピリオドで待機、R で再開始します。敵は偶数ターンに行動します。パルスで次の敵の行動を止め、近くの木箱を壊せます。再使用には 5 ターン必要です。

RivetStep と KilnShift を同じ親フォルダーに配置し、上記の手順でビルドしてください。ブラウザ版は build/play.html を開くとオフラインで遊べます。agent.py は 1 行につき 1 件の JSON コマンドを受け取り、ゲームの状態を返します。

## GitHub Pages
Publish from the `/docs` directory on `main`. The [playable file](docs/index.html) embeds the WebAssembly module and works offline. With the pinned engine checked out, run `./publish-page.sh` to rebuild and test before replacing the page. Review and commit the generated file with the source change.

GitHub Pages の公開元は `main` の `/docs` です。指定されたエンジンのリビジョンで `./publish-page.sh` を実行すると、テストに合格したブラウザ版が生成されます。

## Motion and sound / 動きと音

Select **Sound off** to enable synthesized effects. Movement, pickups, pulses,
damage and extraction have distinct cues. The game respects reduced motion.
The browser caches terrain and draws spinning 3D amber cells over it.
All effects run independently of the turn simulation.

「音オフ」を押すと効果音が有効になります。移動、電池回収、パルス、
被弾、脱出を音で区別できます。端末の「視差効果を減らす」設定に対応しています。

Adjust master volume with the header slider. Its arrow keys change volume without
spending a turn. Walking uses three sprite poses and a short lift animation.
Reduced motion skips both. The game uses RivetStep's small browser adapter only.
The optional WebGL lab is a separate download.

上部のスライダーで音量を調整できます。スライダーの操作ではターンは進みません。

### Reproducible agent scenarios / シナリオの再現

Send one JSON line to reset and run up to 256 actions. Use `{"describe":true}`
to discover the limit, map dimensions, state fields and accepted actions.

```json
{"scenario":{"seed":7,"actions":["up","down","pulse","wait"]}}
```

The reply includes the seed, final state and zero-based blocked input indices
(`[0]` here). Inputs after escape or defeat also count as blocked. Continue
from that state with `act`. Invalid scenarios leave the current run intact.

シードと最大256件の操作を一括で指定できます。応答には最終状態と、
実行できなかった操作の番号（0始まり）が含まれます。不正な入力では
現在の状態を維持し、成功後はそのまま操作を続けられます。

### Drone timing / 敵の行動予告

The JSON state field `drone_eta` counts accepted turns until drones can act,
assuming no new pulse or early escape. It is zero after a win or loss. A pulse
on an even turn cancels that turn's drone phase. On an odd turn it cancels the
next one. The browser shows a warning and lights above drones one turn ahead.

`drone_eta` は次に敵が行動するまでの残りターン数です。ゲーム終了時は
ゼロです。偶数ターンのパルスはそのターン、奇数ターンのパルスは次の
ターンの敵の行動を止めます。行動の1ターン前に警告とランプが表示されます。

### Floor checks / マップの検証

Check out the exact RivetStep commit in `engine.rev` before building.
The native validator checks the tile alphabet, row lengths, entity counts
and paths from the spawn to every cell and the exit before replacing floor.inc.
Diagnostics use one-based line and column numbers. Breakable crates count
as passable. A valid layout can still be difficult or impossible with drones,
so keep a successful replay for each room.

ビルド前に RivetStep を engine.rev のコミットに合わせてください。
マップの形式、配置数、開始地点から各電池と出口への経路を検証します。
行と列は1から始まります。木箱は破壊可能として扱い、敵の動きは考慮しません。

Agent input uses UTF-8 and a 16,384-byte limit per line including its newline.
Duplicate JSON fields, malformed UTF-8 and oversized commands are rejected
without changing the simulation. The next line starts a fresh request.

入力は UTF-8 で改行を含めて1行16,384バイトまでです。キーの重複、文字コードの
誤り、長すぎる入力は状態を変えずに拒否し、次の行から処理を続けます。

Send `{"legal":true}` to list actions the C++ simulation would accept right now.
The query consumes no turn. After escape or defeat the list is empty.

`{"legal":true}` はターンを進めず、現在実行できる操作を返します。
脱出後または敗北後は空のリストを返します。

Open **Text map** to read the player position, adjacent tiles, drone positions,
remaining cells and exit lock. Coordinates start at column 1, row 1 in this
panel. Agent coordinates still start at zero.

「マップ情報」で現在地、上下左右のマス、敵と残りの電池の位置、出口の状態を
確認できます。画面は1列1行から、エージェントは0から数えます。

The browser remembers language and volume where local storage is available.
Sound stays off until enabled on each visit. A blocked or full store does
not prevent changing either setting during play.

ブラウザで保存できる場合は言語と音量を記憶します。効果音は毎回オフで
始まります。保存できない場合でもプレイ中の設定変更は可能です。

### Compare a replay frame by frame

Send `{"trace":{"seed":7,"actions":["up","down"]}}` for a reset snapshot
followed by one snapshot per input in `frames`. Compare input i against frames
i and i+1. Blocked inputs repeat the previous frame and appear in the zero-based
`blocked` list. Like `scenario`, this replaces the active run after validation
and accepts up to 256 inputs. Use `scenario` for a smaller final-state reply.

`{"trace":{"seed":7,"actions":["up","down"]}}` を送ると、`frames` に初期状態と
各入力後の状態が順番に入ります。無効な移動では直前の状態が繰り返され、
`blocked` に入力番号（0始まり）が入ります。`scenario` と同様、最大256件の
入力を検証してから現在のプレイを置き換えます。

**Wait −1** means waiting now costs one suit point. The number on Wait
shows immediate damage only. Agents can read the same forecast in
`wait_damage` (zero for a safe wait or a finished run).

「待機 −1」は今待機すると耐久が1減ることを示します。表示は次の1ターン分です。
エージェントは `wait_damage` で同じ値を取得できます。安全な場合や終了後は0です。

Tab to the foundry floor to use Space for Pulse. On a focused button,
Space activates that button instead.
Tab キーでゲーム画面に移動するとスペースキーでパルスを使えます。
ボタンにフォーカスがあるときは、そのボタンを実行します。

### Browser to agent / ブラウザからの再現

Open **Replay for agent.py**, choose **Select JSON** and copy the selected
line into a running `python3 agent.py` from the same game revision. It includes
the active seed and attempted actions, even blocked moves. Restart or starting
a scenario clears the recording. Beyond 256 inputs, play continues and export
stops so a partial run cannot be mistaken for the current state.

「agent.py 用リプレイ」で「JSON を選択」を押し、コピーした1行を同じ版の
`python3 agent.py` に入力します。シード値と、移動できなかった操作も記録します。
再開始で記録を消去します。256件を超えるとプレイは続きますが出力は停止します。

### Blocked actions / 操作できない理由

A rejected `act` still returns `"error":"blocked"` and the unchanged state.
Read `reason` to distinguish a wall, crate, drone, charging pulse or finished
run. The browser explains the obstacle without advancing the turn.
Use `{"describe":true}` for the reason names and `{"legal":true}` for alternatives.

操作を拒否した場合はターンを進めず、変更前の状態と `reason` を返します。
壁、木箱、ドローン、パルス充電中、ゲーム終了を区別できます。
`{"legal":true}` で現在実行できる操作を確認できます。
