# User manual (prototype)

The Swiss public-transport assistant has two views, one per research question, plus an About
page and a page that explains the fuzzy words. Every sentence's truth is computed from the
operators' measured arrival and departure times (opentransportdata.swiss, Ist-Daten); no
language model is called. The first screenshot shows measured data (line R36), the others the
synthetic sample (`--sample`), whose stations and trains are invented.

## 1. Strict vs fuzzy punctuality (SRQ1, `?view=explore`)

![Strict vs fuzzy punctuality](../paper/figures/app_explore.png)

Official punctuality is one number for the whole network. Here you narrow it to your own trip:

- **Between two stations:** pick From and To (only stations reached on the same train are
  offered as To), optionally operator, time of day and days. You see the overall result, a
  line-by-line table and all delay words at your destination.
- **Line, station, time, days:** pick any of these, alone or combined. A trail goes from the
  whole network to your choice; each step shows the strict share (arrivals
  under 3 min late) next to the fuzzy sentence for *on time*. A map colours every station by
  the *on time* word that holds there; clicking a station selects it.

A fuzzy sentence is shown only if its truth reaches β and passes the evidence check (H1.2):
it must stay valid over the confidence interval of its proportion. **Reset** clears the choice.

## 2. Strict vs fuzzy connection (SRQ2, `?view=trip`)

![Strict vs fuzzy connection](../paper/figures/app_trip.png)

The view works like a journey planner and answers *Will I make my connection?* for your own
trains. On a phone the fields and cards stand one below the other. With `--sample` an example
search is filled in: press **Search**.

### Search and connections

| Field | Meaning |
|---|---|
| From / To | Start typing and pick a station from the suggestions (all rail stations in the data). Accents are optional ("zurich hb", "bumpliz"). A name not in the list can be typed and confirmed with Enter; it is matched to the station it names ("Bumpliz Nord" → "Bern Bümpliz Nord"). If no station or several match, the view says so. **⇄ Swap** exchanges From and To. |
| Travel date | Today or later (default today). It decides whether past weekdays or weekend days are used. |
| Depart at | Connections leaving at or after this time (default: now, rounded down to 5 minutes). |
| Search | Shows the connections. Changing a field does nothing until you press Search. |

The assistant finds the change station itself (direct, or one change at Zürich HB, Bern or
Olten) and lists up to six connections the timetable offers. Each card shows the lines, departure
→ arrival, duration, the change ("Change at Olten · 7 min (official minimum 5) · planned track 4
→ 10") and two verdicts on the *change*:

- **Fuzzy**: *Safe*, *At risk* or *Risky*, from past runs of the same trains on the same kind of
  day. A day counts as missed if you had less than the official minimum transfer time, with a
  soft edge of 1 minute on either side. Recent days count more (their weight halves every 4
  weeks).
- **Strict**: the same rule without the soft edge, and every day counts once ("under it on 4 of 65
  weekdays"). The two can therefore differ because of the soft edge or because of the weights.
- **No verdict** (grey): fewer than 10 days of history ("only 5 weekdays of history (minimum
  10)"), a direct train, a train new in the timetable, or a first train that starts at your
  station, where the data have no times.

Days on which one of the trains was cancelled are listed but not counted: a journey planner
shows a cancelled train, so you would not have planned that connection.

**‹ Earlier** / **Later ›** move the departure time by one hour. A click on a card opens it.

### One connection

**‹ All connections** goes back to the list. The first card repeats the two verdicts; if they
differ, the strict line says how. It can also carry two notes: that the last 4 weeks alone would
give another verdict ("Recently better: safe in the last 4 weeks."), and, for a safe or at-risk
answer whose sentence on enough time does not pass the interval check, that it is a rough guide.
A risky answer never carries the second note.

**Your journey** shows times, stops, lines and planned tracks. The box at the change gives the
reason ("On most weekdays you have enough time to change at Olten, but sometimes too little.")
and **plan B**, the next train to your destination if you miss the connecting one.

**How we know** holds one closed card per step of the calculation:

- **S**: every counted day as a dot at its real change time, under the curve of the word *missed*;
- **Q**: the word for how many days left enough time; **R**: which days count;
- **Verdict**: from the share of missed days to safe, at risk or risky, with a link to the fuzzy
  words where your share is marked;
- how much time you really had, by minute; what a late first train would mean (the days on which
  you would still have had the official time); how late you arrived (information only);
- **Why**, the sentences with their truth and evidence, and **Day by day**, the table of all days.

### Good to know

- The address bar holds the search and the picked connection, e.g.
  `?view=trip&from=Bern Bümpliz Nord&to=Zürich HB&date=2027-01-13&time=07:15&pick=…`; the link
  opens the same screen. A date in the past is moved to today.
- Tracks are planned tracks. The data have no actual platform for trains; check the station
  display.
- At most one change, only at the three hubs, rail only.
- With the newest timetable built, the list for travel dates from 13 December 2026 comes from the
  2027 timetable, and a train whose planned times moved by up to 15 minutes keeps its history.
  Otherwise the list shows the connections as they ran in the 13 weeks of data.
- Without the official transfer times the view shows a warning and does not search. Without the
  hub trips or planned tracks a caption says what is missing.

## 3. About (`?view=about`)

![About](../paper/figures/app_about.png)

What the prototype is, the two views, how it works, and the data and its limits, with the newest
day in the data.

## 4. Fuzzy words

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

Under the results a line names the source and months of the measurements; with `--sample` it
says that the data are invented. The assistant is not an official product of any
transport operator.
