# Validation and sensitivity (current climate)

## Is maize grown where the map says it is suitable?

Compared with ESA WorldCereal 2021 (10 m satellite map, main maize season; Van Tricht et al., 2023,
*Earth Syst. Sci. Data* 15, 5491–5515, https://doi.org/10.5194/essd-15-5491-2023).

- **No agreement was found.** The rank correlation between maize share and suitability is −0.04
  (weakest link) and −0.06 (AHP) at 1 km, −0.13 and −0.15 for 10 km blocks.
- **The satellite map is doubtful here.** Of 222 planted plots visited around Mekelle, Wukro and
  Samre in August 2022, 2 had maize (Ghebreyohannes et al., 2022,
  https://doi.org/10.1594/PANGAEA.951344). WorldCereal shows about 38 % maize in the same cells.
  The plots are from another year and lie in only 27 cells, so this is a warning, not proof.
- So this test neither supports nor rejects the map. **The suitability map is not validated yet.**
- 2021 was a war year in Tigray, and farmers also choose crops by food habits, price and risk.

Next: maize area by zone from the national agricultural sample survey, before the war. SPAM 2020 can be
added, but it is modelled partly from crop suitability, so agreement with it is weak evidence.

## How much do our own choices matter?

From `outputs/tables/sensitivity.csv`; each AHP weight changed by ±20 %, then all at once 1,000 times.

- **Maize (AHP):** S1 + S2 area changes by −8 % to +11 % for one weight and by −6 % to +8 % (5–95 %)
  for all weights. The season weight matters most.
- **Apple (AHP):** not stable. With 20 % less weight on chill, S1 + S2 grows from 1,598 to 10,848 km².
  The AHP apple map should not be used alone; the weakest-link map does not depend on weights.
- About three quarters of farmed cells keep their class in at least 95 % of the 1,000 runs.
- Counting land as farmed from 5 % or 20 % cropland instead of 10 % barely changes the suitable share
  (maize, weakest link: 8.5, 8.4 and 8.3 %).
