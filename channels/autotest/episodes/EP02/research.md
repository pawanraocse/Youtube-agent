# EP02 research: why container ships sail slower than in 2008, and what slow steaming saves and costs

Source ids refer to sources.json. "Opened" means I read the document itself in this session.

## Verdict on the topic

The facts are solid and the ledger angle works. Three limits the writer must respect:

1. I found no source for the world fleet's average speed in 2008. The only 2008-era speeds are service and design speeds: about 24-25 knots (s13), 24 knots in Maersk's example (s12), 27 knots nominal in Wartsila's example (s11). The script can say "ships that once ran at 24-27 knots", not "the fleet averaged X in 2008".
2. The 2026 hook rests on Alphaliner data that I only saw second-hand (s4, s5). Both articles derive from Alphaliner, so they confirm each other's numbers but are not independent. The Alphaliner newsletter itself would not open.
3. I could not find where fleet speed stands now (25 Nov 2026). The newest evidence is BIMCO in September 2026 saying speeds are "slower, possibly to save fuel" with no number (s10). The hook is a mid-April 2026 snapshot, so the script must date it.

## The numbers that matter

### 2026 hook (measurements, Alphaliner via press)
- Fleet average speed fell 2.3%, from 15.58 knots (Q4 2025) to 15.22 knots (mid-April 2026). On 14 April 2026 it was 15.18 knots, the lowest since March 2023 [s4, s5]. 15.58 to 15.22 is -2.31%, which checks.
- The slowdown was concentrated after 28 February 2026, when the Middle East conflict began [s4, s5].
- Singapore VLSFO and LSMGO "almost doubled" between October 2025 and April 2026 [s4]. VLSFO was USD 1,104/mt on 10 March, up about USD 547 in a week [s6]. Alphaliner's record was VLSFO USD 1,201/t on 13 March and LSMGO USD 2,018/t on 3 April [s5]. These agree, since 1,104 was a 10 March reading and 1,201 the 13 March peak.
- Cause: ENGINE ties the price move to the Iran conflict and disrupted Hormuz shipments [s6]. Per the rights notes, state it as the cause of a fuel-price move only.
- Route detail [s4]: Far East-South America and Far East-ANZ about -3.6%; Far East-US East Coast -2.2%; US West Coast -1.8%; North Atlantic about -1.5%. Far East-Europe was +1.3% over the period because of Cape rerouting, though down about 0.7% since 1 March.
- A 2.3% speed cut is small (0.36 knots). By the cube rule it is about 6.7% less main-engine power per hour: 1 - 0.977^3. That is my own arithmetic, not a published figure. Label it "roughly".

### What a knot saves (calculations, not measurements)
- Wartsila, very large container ship [s11]. 27 to 22 knots (-19%) cuts engine power to 42% and hourly fuel about 58%. 27 to 18 knots saves 75% hourly. Because the voyage takes longer, savings per Asia-Europe-Asia round trip are 45% at 22 knots and 59% at 18 knots. The 59% is the per-round-trip figure, and Wartsila says the values are calculated and depend on cargo, trim and weather. Wikipedia and the brief both give "59%" without saying that.
- The cube rule is an approximation. Wartsila's own numbers imply an exponent of about 4.3 for 27 to 22 knots (0.42 = 0.815^n) and about 3.4 for 27 to 18. Lloyd's Register's 25 to 22 knots giving about 30% less power [s13] fits a cube (0.88^3 = 0.68). Safe wording: "power rises roughly with the cube of speed, a bit more steeply near top speed". Both exponents are my derivation.
- Alphaliner (1 Jan 2010): a 10% speed increase needs roughly 30% more fuel [s8]. 1.1^3 = 1.33, so this is consistent.
- Per distance travelled, fuel scales with roughly the square of speed, because fuel per hour goes with speed cubed and time goes with 1/speed. I did not open the source that states this (Psaraftis and Kontovas), so it is a derivation, not a citation.
- Lloyd's Register (Sept 2008), 6,800 TEU ship: dropping 25 to 22 knots cut engine power about 30%, and 3 knots saved about 61 tonnes/day against 192 tonnes/day [s13].
- Maersk [s12]: up to 4,000 tonnes of bunker oil saved on a round trip Europe-Singapore on Emma Maersk. Wikipedia and the brief say "voyage" or "one way", but the Maersk document says round trip. The USD 2.4-2.8 million figure is Wikipedia's own multiplication at USD 600-700/t. It is not in Maersk's document, so I did not source it. The script can do the multiplication itself and say so (4,000 t x USD 600-700 = USD 2.4-2.8 million).

### What it costs (the shipper's side)
- Time [s11]: 27 to 22 knots adds 3-4 days Asia to Europe; 27 to 18 adds about one week. Trans-Pacific +4-7 days (Journal of Commerce via Wikipedia). I did not open that source, so it is not in sources.json.
- Ships [s8, s11, s13]: weekly frequency needs more ships. Lloyd's Register 2008: lines moving from batches of eight to a ninth ship per loop. American Shipper 2010: Maersk considered raising Asia/Europe loops from 8 to 12 or 14 ships. Average Asia/Europe loop length rose from 8.1 weeks (2005) to 9.2 weeks (Jan 2010). The 12-14 figure is "considered", not delivered.
- The headline saving shrinks: Wartsila says the 59% is not the carrier's overall saving, because the capital and operating cost of extra ships has to be paid. "Industry players" put overall savings at 10-25% [s11]. That is an unattributed range, so say "industry estimates cited by Wartsila".
- Inventory: Wartsila says cargo owners face higher "goods in progress" costs [s11]. I have no number for it. Maersk's DAMCO study put door-to-door China to Europe/US at 70-80 days [s12].
- Peer-reviewed side [s3]: Notteboom and Vernimmen model a North Europe-East Asia loop and find carriers responded late to high fuel costs, for reasons including transit-time concerns and the cost of keeping schedules reliable.

### The 2008 side
- Fuel went from about USD 350 to about USD 700/tonne between July 2007 and July 2008 [s13]. The brief and Wikipedia say "about USD 700" and drop the starting point. It was a doubling, and "peaked near USD 700" is the safe wording.
- Fuel was about USD 200/ton in December 2008 and near USD 500 in December 2009 [s8].
- Maersk: tests from 2007, a fleet-wide low-load policy for about 500 vessels in early 2009, 22% bunker savings in 2010, and group bunker use down from 13.8 to 10.7 million tonnes between 2007 and 2010 [s12]. Part of that fall may reflect other measures and volumes, so do not attribute all of it to speed.
- Overcapacity [s8, s11, s13]: slow steaming soaked up idle ships. Wartsila says about 450 idle container ships were reactivated from January 2010. American Shipper cites an estimate that slow steaming absorbed about 200,000 TEU. Lloyd's Register quotes a CMA CGM executive calling the oversupply a "conveniently timed respite".
- Wartsila 2010 describes slow steaming as new and as having no 20-year history. Lloyd's Register 2008 shows the industry had cut speeds before (next section).

## The counter-intuitive fact

Slow steaming is the third swing of a pendulum, not a 2008 invention. Lloyd's Register (Sept 2008) shows container design speeds fell from 22-23 knots in the mid-1970s to under 20 knots in 1983-84 after the oil shocks, then climbed to about 24 knots over 1986-1999 as fuel got cheap [s13]. The IMO study makes the same point about the present: operating speeds "are currently susceptible to fluctuating market forces". They are not fixed by ship design, and container speeds rose in 2015-2016, the years with the fastest CO2 growth [s1]. The throttle follows the fuel price, and the 2026 slowdown is the same behaviour on a three-month fuse.

Supporting surprises, in order of strength:
1. The 59% headline falls to roughly 10-25% once you pay for the extra ships [s11]. This is the ledger point, with the cost shown on the shipper's and carrier's side.
2. In 2026 the Far East-Europe lane sped up (+1.3%) while every other lane slowed [s4]. That is the Cape-routing paradox in the Alphaliner data itself.
3. The IMO study finds emissions fell between 2008 and 2014 while demand grew, and more than half of the carbon-intensity gain since 2008 came before 2012 [s1]. Slow steaming is not the only cause the study names, so say "alongside other changes".
4. Maersk sold slower service on reliability, not just fuel [s12].

## What is contested, and by whom

- Which "average speed". The measures disagree. Alphaliner: 15.18 knots (14 April 2026). BIMCO capacity-weighted: 14.7 knots year to date 2025, 14.8 for 2024, 14.4 for 2023 [s9]. Clarksons: 13.8 knots in Q1 2023 [s7]. Splash247 also quotes Alphaliner at 16.5 knots in May 2023 [s7], which I could not reconcile with Alphaliner's "lowest since March 2023" at 15.18 in April 2026. It may be a different fleet scope or a typo in the article. Never put two of these numbers on one chart. If the script uses one series, name it.
- The 2026 speed outlook. BIMCO's December 2025 assumption was a 0.25-knot cut per year in 2026 and 2027 [s9]. A BIMCO spokesperson-level summary of its September 2026 view says only "slower speeds, possibly to save fuel" [s10]. The word "possibly" matters. BIMCO itself did not say fuel prices caused it.
- How much the bill is. Overall savings of 10-25% are "industry players" cited by Wartsila, a vendor with an interest in the answer [s11]. Maersk and Wartsila are interested parties, and their numbers are calculations or self-reports.
- Cape routing and emissions. The IMF PortWatch blog gives the traffic effect: Cape transits +74%, +10 or more days [s2]. The emissions effect is contested. UNCTAD, Sea-Intelligence and a Cardiff University study all give estimates, but I could not open any of them (see below), so the script should not quote an emissions percentage.

## What I could not find or open

- Fleet average speed in 2008, and a continuous 2008-2026 series. The Alphaliner and BIMCO series I could see start in 2023 or later. A "2008 versus 2026" claim needs a source that does not exist in this file.
- Where speed stands now (after April 2026), and whether the Iran-driven bunker prices have fallen back. The briefing's search summary on BIMCO's "14.5 and 14.2 knots in 2026 and 2027" projections is unconfirmed: the article I opened does not contain those figures, so they are not in sources.json. The 14.7 / 14.8 / 14.4 and the 0.25-knot assumption are confirmed [s9].
- UNCTAD Review of Maritime Transport 2024 and 2025: pdf and landing page returned 403. A search summary says UNCTAD cites Cape speeds rising from 16 to 20 knots (attributed there to World Cargo News), a 31% fuel rise from 14 to 16 knots, and +70% round-trip emissions. Those are NOT confirmed and NOT in sources.json.
- Argus (Ship speeds on Red Sea rerouting to 'erode' GHG cuts) and the World Economic Forum slow-steaming explainer (March 2024): both returned 403. The brief's "Cape routing erodes slow-steaming gains" claim therefore rests only on the ENGINE route data [s4] for 2026 and on the IMF traffic data [s2], with no opened emissions source.
- A Cardiff University AIS study (Sun, Abouarghoub, Demir, Potter) reportedly finds Cape routing adds 17-21 days to a round trip and that adding ships creates less environmental cost than speeding up. The repository returned 403, so it is unverified.
- Alphaliner's own newsletter, BIMCO's own page, the Journal of Commerce 2010 piece, Britannica (403) and the Psaraftis and Kontovas survey. I cited none of them.
- Encyclopedia tier: I opened Wikipedia's "Slow steaming" only as a route to its references (s11, s12, s13 and others came from it). I did not cite it. The pack lists encyclopedia tier but does not require it.
- Asia-Europe 2026 transit-time cost and any inventory-carrying figure in dollars. None found.
- Alphaliner VLSFO "almost doubled" is ENGINE's phrase. I did not see the October 2025 price, so do not quote a start figure.

## Source-tier caveat

The pack lists four tiers and none fits company or industry documents, but ingest only accepts those four. Wartsila's technical journal (s11), Maersk's publication (s12), and the Lloyd's Register newsletter (s13) are filed under reputable_press as the nearest fit. They are primary documents from interested parties, not independent press. The script should attribute them by name ("Wartsila calculated", "Maersk reported"), not as neutral findings.

The statistical-agency tier is thinly met: the IMO study (s1) and the IMF blog (s2) support the emissions-and-speed context and the Cape traffic effect. No statistics office publishes the fleet average speed, so the core 2026 number sits in trade press quoting a private analyst (Alphaliner). That is an honest limitation of the topic.

## Safe claims, in order of how well they are supported

1. Fleet speed was 15.18 knots on 14 April 2026, lowest since March 2023, after falling from 15.58 in Q4 2025. Alphaliner via ENGINE and SAFETY4SEA. Measurement.
2. Most of the fall came after 28 February, when Singapore bunker prices spiked. Same sources, with ENGINE's 10 March prices. Measurement, with causation as the reporters' attribution.
3. Wartsila calculated that 27 to 18 knots cuts fuel on a round trip by 59%. Calculation. Overall carrier savings after extra ships: 10-25% per industry players quoted by Wartsila.
4. A week or so longer Asia-Europe at 18 knots; extra ships needed for weekly frequency. Calculation plus reported practice.
5. Design speeds fell after the 1970s oil shocks and rose again once fuel cheapened (Lloyd's Register 2008).
6. Far East-Europe sped up 1.3% in the same 2026 period because of Cape routing while other lanes slowed (ENGINE via Alphaliner).
7. BIMCO expects slower speeds to continue through 2027 and a large orderbook (14 million TEU, 42% of the fleet). Forecast.
