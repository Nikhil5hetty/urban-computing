# User manual (prototype)

The Swiss public-transport assistant has two views, one per research question, plus an About
page and a page that explains the fuzzy words. Every sentence's truth is computed from the
operators' measured arrival and departure times (opentransportdata.swiss, Ist-Daten); no
language model is called. Screenshots below use the synthetic sample data.

## 1. Strict vs fuzzy punctuality (SRQ1, `?view=explore`)

![Strict vs fuzzy punctuality](../paper/figures/app_explore.png)

Official punctuality is one number for the whole network. Here you narrow it to your own trip:

- **Between two stations:** pick From and To (only stations reached on the same train are
  offered as To), optionally operator, time of day and days. You see the overall result, a
  line-by-line table and all delay words at your destination.
- **Line, station, time, days:** pick any of these, alone or combined. A trail goes from the
  whole network to your choice; each step shows the official-style strict share (arrivals
  under 3 min late) next to the fuzzy sentence for *on time*. A map colours every station by
  the *on time* word that holds there; clicking a station selects it.

A fuzzy sentence is shown only if its truth reaches β and passes the evidence check (H1.2):
it must stay valid over the confidence interval of its proportion. **Reset** clears the choice.

## 2. Strict vs fuzzy connection (SRQ2, `?view=trip`)

![Strict vs fuzzy connection](../paper/figures/app_trip.png)

See section 5 for the full description of this journey planner.

## 3. About (`?view=about`)

![About](../paper/figures/app_about.png)

What the prototype is, the two views, how it works, and the data and its limits.

## 5. Exact trip (journey planner)

Select **Strict vs fuzzy connection** in the view selector (or open the app with `?view=trip`). It works like
a journey planner and answers *Will I make my connection?* for your own trains, for example
Bern Bümpliz Nord → Zürich HB on a weekday from 07:15. It works on a phone (390 px wide) and on
a desktop screen; on a phone the fields and cards are shown one below the other.

**Screen 1: search and connections.** The search card is in the main area (not the sidebar).

| Field | Meaning |
|---|---|
| From / To | Start typing and pick a station from the suggestions: all rail stations in the data (the 13 weeks of history; 1,613 in October 2026). Accents are optional ("zurich hb", "bumpliz"); stations with accents show their plain spelling in brackets. A name not in the list can be typed and confirmed with Enter; it is matched to the station it names ("Bumpliz Nord" → "Bern Bümpliz Nord"). If no stop or several stops match, the view says so. **⇄ Swap** exchanges From and To. |
| Travel date | Today or later (default today). Only the kind of day is used: weekday or weekend. |
| Depart at | Connections leaving your origin at or after this time (default: now, rounded down to 5 minutes). |
| Search | Shows the connections. Changing a field does nothing until you press Search. |

The assistant finds the change station itself (direct, or one change at Zürich HB, Bern or
Olten) and lists only connections the timetable offers. Each card shows departure → arrival,
the line chips (regional lines outlined, long-distance lines filled dark), duration and number
of changes, the change ("Change at Bern · 10 min (official minimum 6) · planned track 13 →
12") and the verdict chip on the right with a short caption:

- **Safe**, **At risk**, **Risky**: the verdict on the *change*, from past runs of the same
  trains at the same planned times on the same kind of day ("at least the official 6 min
  on 20 of 20 weekdays"; "under the official 6 min on 17 of 20 weekdays" when you often had
  less time than the timetable's minimum change time).
- **No verdict** (grey): fewer than 10 days of history; the caption says how many
  ("only 3 Saturdays of history (minimum 10)"). A direct train has no change, so it gets no
  verdict either ("direct train, no change to check").
- Days on which one of the trains was **cancelled** are not counted: a journey planner shows
  a cancelled train, so you would not have planned that connection. The caption names them
  ("…; IC81 cancelled on 1 more weekday (not counted)").

**‹ Earlier** / **Later ›** move the departure time by one hour. **Check 07:19 → 08:54** opens
the connection.

**Screen 2: Will I make this connection?** **‹ All connections** goes back to the same list.

- The verdict card: the verdict chip and one fuzzy sentence about the change: "On most
  weekdays you get the planned 12 minutes to change at Bern." (Safe), "…, but sometimes you
  lose several minutes of it." (At risk) or "At Bern you often lose several of the planned 6
  minutes to change." (Risky). With little history a small line adds "Based on only 11
  weekdays of history, so this is a rough guide." Recent days count more than older ones (their
  weight halves every 4 weeks); if the last 4 weeks alone tell another story, a line says so,
  e.g. "Recently better: safe in the last 4 weeks." The verdict compares the time
  you really had with the **planned** change time: losing up to 1 minute of it is fine,
  losing 3 or more minutes counts as missed, in between partly. Below it the plan B: the
  next train to your destination if you miss the connecting train ("Missed the IR35? Next
  train to Zürich HB: 15:02 (IC81, planned track 2), arrives 15:58, 8 min earlier."), or why
  there is no verdict.
- **How is this verdict computed?** (opens on tap) starts with the **cluster graph**: one dot
  per day at the real change time you had, stacked where days bunch up, on three zones:
  kept the planned time (green circles), partly lost (orange triangles), lost (red squares).
  Above it, the fuzzy word "missed" as a curve with the same days on it; the caption gives
  the average membership, which decides the verdict. Then the share of counted days with less than
  the official change time (p_miss), its membership in each verdict word (Safe, At risk,
  Risky; the highest one is the verdict) and a link to the **Fuzzy words** view with your
  share marked.
- **Your journey**: a timeline with times, stops and lines; the light-blue box is the change
  ("Change at Bern · 10 min", the official minimum and the minutes to spare, planned tracks).
- **How much time did you really have at the change station?**: the days by real change
  time (your first train's actual arrival to the connecting train's actual departure):
  "6 min or more (official minimum)", "5 to 6 min", … "under 3 min", with how late both
  trains were.
- **How late can your feeder train be?**: a table. *How often it was* counts the days your
  first train really was that late ("on time" = under 1 minute late, the other rows = at
  least that late). *You'd still have 6 min* counts the days you would still have had the
  official change time if it were that late, given how late the connecting train really
  left. The second column is a "what if", not a count of late trains.
- **Arrival**: how late you arrived at your destination, for information; the verdict is
  about the change.
- **Why**: the sentences behind the verdict, with truth bar and evidence line as in the answer
  view; **Day by day** opens the table of all counted days.

**Sharing a screen.** The address bar holds the search and the picked connection, e.g.
`?view=trip&from=Bern Bümpliz Nord&to=Zürich HB&date=2026-12-18&time=07:15&pick=…`; opening
that link shows the same screen. A date in the past is moved to today.

**Planned tracks are planned.** They come from the published timetable. The measured data
have no platform for trains, so the assistant never tells you the actual platform; check the
station display.

**What it does not do**: at most one change, and only at the three study hubs; rail only. The
list comes from the 2027 timetable for travel dates from 13 Dec 2026 (UC-101), and a train
whose planned times moved by up to 15 minutes keeps its history (D-042); a train that starts
its run at your origin has no verdict, because the measured data has no times there. For earlier
dates the list comes from the runs of that kind of day in the last 13 weeks (D-040, D-041). The view needs the official transfer times; without them it shows a warning and
does not search. Without the timetable's hub trips or the planned tracks, a caption says what
is missing. On the synthetic sample data (`--sample`) the view only explains that the sample
holds no trip. Until the connection search of the backend is installed, the view says that it
is not available yet.

## 6. Fuzzy words

Follow a "fuzzy words" link in the other views (or open `?view=words`). It shows the membership function of every
word the assistant uses, read from `config/vocabulary.yaml`, with the breakpoints in words
("few: fully true up to 10 %; partly 10 %–35 %"). A sentence has the form "Q of the R trains
are S":

- **Q, quantifiers** (how many): few, about half, most over the share of trains or days. The
  baseline set is in a closed box below.
- **S, summarizers** (what is said about one train or day): arrival delay (on time, slightly
  late, late, very late), change slack (missed, tight, comfortable) and "late for my
  transfer" for an example margin of 4 minutes.
- **R, restrictions** (which trains or days): the time-of-day bands. They are crisp (a train
  is in a band or not), like the weekday groups and lines; in the journey planner R is the
  days your exact connection ran.
- **The verdict words**: Safe, At risk, Risky over p_miss. Opened from a connection, the
  chart marks that connection's p_miss and lists its memberships.

Two charts sit side by side on a wide screen and one below the other on a phone.

## Footer

"Data: opentransportdata.swiss (Ist-Daten, Sep to Dec 2026)": the source and months of the
measurements. The assistant is not an official product of any transport operator.
