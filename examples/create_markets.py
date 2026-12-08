"""Create spread and player-prop markets on an upcoming NBA game, as your app.

1. Reads the market types your app can create and picks the next NBA game with
   a published roster.
2. Sends a dry run: the home team's full-game, 1st half and 1st quarter spreads,
   a player points line and a whole-number spread. Every check runs on STX and
   nothing is created; the whole-number spread is rejected with invalid_line.
3. With --create, creates the markets that passed, then sends them again to show
   that a repeat answers exists with the same market_id.

Creating markets needs an app (OAuth client) that STX has granted the
markets.write scope, called from an address on its IP allow-list. An API key
cannot create markets. See https://docs.stxapp.io/build/creating-markets/

Run: STX_CLIENT_ID=... STX_CLIENT_SECRET=... python examples/create_markets.py
     ... python examples/create_markets.py --create
"""

import os
import sys

from stx import PlayerStatLine, Spread, Spreads, Stats, oauth


def show(results, markets):
    for r, m in zip(results, markets):
        what = f"{m.rule} {m.line}" if isinstance(m, Spread) else f"{m.stat} {m.line}"
        detail = r.market_id if r.market_id else (r.reason or "")
        print(f"  {r.index}  {r.status:<8} {what:<20} {detail}")


# The exchange: STX_HOST, or STX_REGION and STX_ENV (default US demo).
exchange = (
    {"host": os.environ["STX_HOST"]}
    if os.environ.get("STX_HOST")
    else {"region": os.environ.get("STX_REGION", "us"), "env": os.environ.get("STX_ENV", "demo")}
)
app = oauth.OAuthClient.discover(
    client_id=os.environ["STX_CLIENT_ID"], client_secret=os.environ["STX_CLIENT_SECRET"], **exchange
)

with app.app_client("events markets.write") as stx:
    # 1. Spreads run on the event types market_types() lists for them.
    types = stx.market_types()
    print("Spreads can be created on:", types["spread"].creatable_on() if "spread" in types else [])

    game = players = None
    for event in stx.iter_events(status="scheduled", competitions="NBA"):
        players = stx.event_players(event.event_id)
        if players.teams:
            game = event
            break
    if game is None:
        print("No scheduled NBA game with a published roster.")
        sys.exit(0)
    home = next((p["name"] for p in game.participants or [] if p.get("role") == "home"), "the home team")
    player = players.teams[0].players[0]
    print(f"{game.title} {game.event_id}, starts {game.start_time_iso}")

    # Spread lines are the home team's: -6.5 means it wins by 7 or more.
    markets = [
        Spread(line=-6.5),
        Spread(line=4.5),
        Spread(rule=Spreads.FIRST_HALF, line=-3.5),
        Spread(rule=Spreads.Q1, line=-1.5),
        PlayerStatLine(player_id=player.player_id, stat=Stats.Basketball.POINTS, line=24.5),
        Spread(line=-6),  # a whole number can push, so it is rejected
    ]
    print(f"\nDry run ({home} spreads, {player.name} points):")
    results = stx.create_markets(game.event_id, markets, dry_run=True)
    show(results, markets)

    if "--create" in sys.argv:
        ok = [m for m, r in zip(markets, results) if r.ok]
        print("\nCreating:")
        show(stx.create_markets(game.event_id, ok), ok)
        print("\nSending again:")
        show(stx.create_markets(game.event_id, ok), ok)
