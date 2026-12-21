# Data card: three IPL 2026 matches from Cricsheet, and the replayed feed

Used by the project page `level-5/12-proj-cricket-live.md` (lesson `proj-cricket-live`). Session 5.5 keeps its own files in `../de-5.5/`.

Contains information from Cricsheet (https://cricsheet.org/) which is made available under the ODC Attribution License (https://opendatacommons.org/licenses/by/1-0/).

## Files

| File | Match | Notes |
|---|---|---|
| `1535465.json` | IPL 2026 final, 31 May 2026, Ahmedabad: Gujarat Titans 155/8, Royal Challengers Bengaluru 161/5 (18 overs); RCB won by 5 wickets | Two upheld reviews (first innings 0.5, second innings 13.6); an Impact Player each side |
| `1529281.json` | IPL 2026 match 38, 26 Apr 2026, Lucknow: Kolkata Knight Riders 155/7, Lucknow Super Giants 155/8; tied, KKR won the Super Over | Innings 3 and 4 are the Super Over (`"super_over": true`) |
| `1535462.json` | IPL 2026 Qualifier 1, 26 May 2026: Royal Challengers Bengaluru 254, Gujarat Titans 162; RCB won by 92 runs | For "Make it yours" |
| `LICENSE.txt` | | Cricsheet's copy of the ODC Attribution License 1.0, from inside the download, kept as the licence asks |

## Source

- **Publisher**: Cricsheet (https://cricsheet.org/), run by Stephen Rushe.
- **Downloaded**: 22 Dec 2026, from https://cricsheet.org/downloads/ipl_json.zip (5,214,168 bytes, last modified 3 Nov 2026; 1,243 IPL matches). These three files are copied from it unchanged.
- **Format**: Cricsheet JSON, data version 1.3.0, revision 2 (https://cricsheet.org/format/json/).
- **Licence**: "Most of the data is covered by the Open Data Commons Attribution License, whereas the XML match data alone is available under the Creative Commons Attribution 4.0 International License" (https://cricsheet.org/licensing/, read 22 Dec 2026). Cricsheet stated a licence for its match data for the first time on 7 Oct 2026 (https://cricsheet.org/article/licensing-and-venues-registry/).

## What's odd about it

- **No times.** Cricsheet records the match date, not when each ball was bowled. Every time in the feed is made up.
- **`actual_delivery` repeats** after a wide or a no-ball (the ball is bowled again), so it can't be a key on its own. Number deliveries by their place in the over.
- **Reviews record the outcome, not the on-field call.** An upheld review by the batting side means the on-field "out" was overturned; by the fielding side, the "not out" was. The feed's first message for such a ball is our reconstruction of the on-field decision; for an overturned "out" the kind of dismissal is a guess ("caught", no fielder).
- **No player roles**: Cricsheet lists each side's players (the eleven and any substitute who played, such as an Impact Player) but not who is a batter, bowler or wicketkeeper.
- **388 matches are withheld** from Cricsheet's downloads (those involving Afghanistan or the Afghanistan Premier League), per https://cricsheet.org/downloads/ .

## The replayed feed (`../../cricket_sim.py`)

`cricket_sim.feed(path, seed=31)` turns one of these files into the messages a live feed would send: one per delivery, status messages, and corrections. The cricket is Cricsheet's, unchanged. Synthetic, on purpose: every `event_time` and `sent_time`; the message format; a connection drop late in the second innings (about four minutes, then a rush with repeats and out-of-order arrivals); a correction after each upheld review; and a scorer's slip in the first innings (leg byes first sent as runs off the bat, corrected three overs later). For the final, with the default seed, it sends 246 messages: 235 deliveries, 3 corrections and 8 status messages. Counts from our run on 22 Dec 2026, checked by the workbook's verifier.
