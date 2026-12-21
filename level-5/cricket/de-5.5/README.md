# Data card: session 5.5's cricket replays

Two small files that replay two IPL 2026 matches as if they had arrived as a stream. Used by session 5.5 (`de-5.5`) only. The Level 5 projects keep their own cricket data in `../ipl-2026/`; these files are separate and named apart.

| File | Match | Rows | Used in |
|---|---|---|---|
| `final-2026.csv` | IPL 2026 Final, 31 May 2026, Gujarat Titans v Royal Challengers Bengaluru (Cricsheet match 1535465) | 233 deliveries | Workshop |
| `qualifier2-2026.csv` | IPL 2026 Qualifier 2, 29 May 2026, Rajasthan Royals v Gujarat Titans (Cricsheet match 1535464) | 241 deliveries | Lab |

## Source and licence

- **Source**: Cricsheet, `ipl_json.zip` (JSON format 1.3.0), downloaded from https://cricsheet.org/downloads/ipl_json.zip on 22 Dec 2026. Both matches' files say `"revision": 2`.
- **Licence**: Open Data Commons Attribution License 1.0 (ODC-By), https://opendatacommons.org/licenses/by/1-0/ . Cricsheet's licensing page: https://cricsheet.org/licensing/ . The licence text from the zip is kept next to these files as `LICENSE.txt`.
- **Notice (ODC-By §4.3)**: Contains information from Cricsheet (https://cricsheet.org/) which is made available under the ODC Attribution License (https://opendatacommons.org/licenses/by/1-0/).
- **Changes we made**: kept two matches; flattened them to one row per delivery; added `seq`, `event_time` and `arrival_time`; sorted rows by `arrival_time`. Team and league names are trademarks of their owners; the licence covers the data, not the marks.

## Columns

| Column | Meaning |
|---|---|
| `seq` | The delivery's place in the match, 1 to n, in the order it was bowled |
| `match_id`, `stage` | Cricsheet's match id; "Final" or "Qualifier 2" |
| `innings`, `batting_team` | 1 or 2, and the team batting |
| `ball` | Cricsheet's `actual_delivery` label, such as `13.6`: over 13 (counted from 0), sixth delivery of that over, counting wides and no-balls |
| `over_no` | The over counted from 1, as commentators say it (`ball` 13.6 is in the 14th over) |
| `batter`, `bowler` | As Cricsheet names them |
| `runs_batter`, `runs_extras`, `runs_total` | Runs off the bat, extras, and both together |
| `is_wicket`, `wicket_kind`, `player_out` | 1 when a wicket fell on the delivery, with its kind and who was out |
| `event_time` | **Synthetic.** When the ball was bowled, on a made-up clock |
| `arrival_time` | **Synthetic.** When our imagined stream received the delivery |

## What's real and what's synthetic

Everything that happened on the field (deliveries, runs, extras, wickets, names) comes from Cricsheet unchanged. Cricsheet's files carry no times, so both time columns are made up by `build_replay.py` with fixed seeds (55 and 56):

- **event_time**: the clock starts at 19:30:00 on the match date; deliveries are 30 to 46 seconds apart, with 50 to 70 more seconds at the end of each over and a 20-minute innings break. These are not the real times of the matches.
- **arrival_time**: normally 1 to 8 seconds after `event_time`. Planted on purpose:
  - In `final-2026.csv`, the six deliveries of the chase's 14th over (`ball` 13.1 to 13.6, innings 2, including the wicket at 13.6) are held back and arrive together just after ball 14.3 arrived, 3 to 6 minutes late, as if a scorer's phone had lost signal while a backup feed carried on. Three first-innings deliveries (rows with `seq` 31, 62 and 96) arrive 7.2, 8.1 and 9.0 minutes late, as if re-sent after an app restart.
  - In `qualifier2-2026.csv`, nine deliveries arrive 1 to 4 minutes late and two (`seq` 71 and 181) 11 minutes late. (The script plants ten; one of them is `seq` 71 or 181, which the 11-minute delay then overwrites.)

The stories behind the planted delays are illustrations, not events that happened.

## Odd things to know

- Ordered by `arrival_time`, `seq` goes backwards in places: that's the point of the file.
- Timestamps are to the second; `build_replay.py` drops fractions of a second.
- `ball` looks like a number but is a label: read it as text (`types = {'ball': 'VARCHAR'}` in DuckDB's `read_csv`), or 13.10 and 13.1 would be the same.

## How to rebuild

Download `ipl_json.zip` from Cricsheet, unzip it into a folder of its own, then run `python -I build_replay.py <that folder> <output folder>`. The output is identical for the same Cricsheet revision.
