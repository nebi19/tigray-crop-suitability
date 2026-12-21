# Crop limits and their sources

Limits proposed for the suitability step. "Start" is the value in the project requirements.
Limits used in the suitability maps (step 04). "Start" is the value in the first project plan; **bold** marks where the literature led to a different value.

## Maize

| Factor | Start | Proposed | Source |
|---|---|---|---|
| Rainfall (mm) | 500–1,200 | **best 600–1,200; possible 400–1,800** | [1] |
| Mean temperature (°C) | 18–30 | **best 18–33; possible 10–47** | [1] |
| Soil pH | 5.5–7.5 | best 5.5–7.5; possible 4.5–8.5 | best [2], possible [1]; [1] gives best 5.0–7.0 |
| Slope (%) | < 8 | **S1 0–4, S2 4–8, S3 8–16, N > 16** | [2] |
| Soil texture | loam, sandy loam, clay loam | **S1 loam, sandy clay loam, sandy clay; S2 sandy loam, loamy sand; S3 clay** | [2]; it does not list clay loam |
| Season length (days) | 100 / 130 | **85 / 105 / 130 / 145 / 183, see below** | [3], [4] |

### Days to maturity of Ethiopian varieties

| Variety | Days | Source |
|---|---|---|
| Melkassa-1, Melkassa-1Q | 85, 90 | [3], [4] |
| Melkassa-4 | 105 | [3] |
| Melkassa-6Q, Melkassa-7 | 120 | [3]; 6Q also [4] |
| Melkassa-3, Melkassa-5 | 125 | [3] |
| Melkassa-2 | 130 | [3] |
| MHQ138, BHQPY545, BHQP542 (hybrids) | 140, 144, 145 | [4] |
| AMH760Q (highland hybrid, developed from BH660) | 183 | [4] |

No figure was found for BH660 or BH540 themselves. Maize ripens more slowly in cool highlands,
so these days are likely too short for high areas.

## Apple

| Factor | Start | Proposed | Source |
|---|---|---|---|
| Chill hours | 200 / 400 | **250 / 400 / 800** | 250: low end of the need of 'Anna' and 'Dorsett Golden' [5]; 400 and 800: low, medium and high chill groups [6] |
| Rainfall (mm/year) | 600–1,200 | **best 700–2,500; possible 500–3,200** | [1] |
| Growing-season temperature (°C) | 12–24 | **best 14–27; possible 8–33** | [1] |
| Soil pH | 5.5–7.0 | **best 6.0–7.0; possible 4.5–8.0** | [1] |
| Slope (%) | < 15 | **S1 < 12, S2 12–27, S3 27–58, N > 58** (7°, 15°, 30°) | [6] |
| Soil texture | loam, well drained | S1 clay loam, loam; S2 loamy sand; S3 sandy clay, sandy clay loam; N sandy loam | [6] |

## Points to state in the README

- [1] was read from a public copy of the ECOCROP database, not from FAO's own site. ECOCROP's
  "possible" temperature limit of 47 °C for maize is very wide.
- [2] is a study in Nigeria. It cites Sys (1985); the original Sys tables were not checked.
- [6] scores apple chill for high-chill cultivars (best 1,000–1,200 h). Only its low, medium and
  high groups are used here, not that scoring.
- The 200 h limit in the project requirements has no source. The 10 % cropland limit is our choice.

## Sources

1. FAO ECOCROP database, *Zea mays* ssp. *mays* (238663) and *Malus domestica* (1407). Copy used:
   https://github.com/OpenCLIM/ecocrop
2. Ukabiala, M.E. and Obazi, S.A. (2022). Characterization and suitability evaluation of upland soils for
   maize, cassava and oil palm production in Kogi East, Nigeria. J Soil Water Sci 6(1), 272-285, Table 5.
   doi:10.36959/624/454
3. Kidane Georgis (2010). Agricultural based livelihood systems in drylands in the context of climate
   change. FAO, Rome. Table 3. https://www.fao.org/4/i1786e/i1786e00.pdf
4. Adefris Teklewold et al. (2015). Quality Protein Maize (QPM): a guide to the technology and its
   promotion in Ethiopia. CIMMYT, Addis Ababa. Table 2.
   https://nume.cimmyt.org/wp-content/uploads/sites/15/2015/12/QPM-Ethiopia-2015-manual-web.pdf
5. University of Florida IFAS Extension, publication MG368 (250–300 h).
   https://edis.ifas.ufl.edu/publication/MG368. Taken from a search summary; check in the original.
6. Gurmessa, M.M. et al. (2026). Land suitability analysis for sustainable cultivation of apple
   (*Malus domestica*) ... in Southwestern Ethiopia. Discover Sustainability 7, 353.
   doi:10.1007/s43621-026-02905-7
