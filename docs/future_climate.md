# Climate in 2041–2060: method and limits

**Data.** NEX-GDDP-CMIP6 (`NASA/GDDP-CMIP6`, 0.25°, daily), scenarios SSP2-4.5 and SSP5-8.5.

**Models.** GFDL-ESM4, IPSL-CM6A-LR, MPI-ESM1-2-HR, MRI-ESM2-0 and UKESM1-0-LL, the five models
of ISIMIP3b. They were chosen there as structurally independent models that represent the mean and
range of climate sensitivity in CMIP6 (Frieler et al., 2026, *Geosci. Model Dev.* 19, 4095–4135,
section 3.1, https://doi.org/10.5194/gmd-19-4095-2026).

**Method (delta method).** For each model and month, the change between 1995–2014 and 2041–2060 is
added to the observed climate of 2001–2024: °C for temperature, a ratio for rain. Chill hours, growing
season and suitability are then calculated again for each model. Maps show the median of the five.
Chill hours use the change in daily minimum temperature, because chill falls mostly at night.

**Impossible rain values.** The dataset has single days with up to 4,000 mm of rain around Tigray,
mostly in May and October. Daily model rain is therefore cut at 120 mm, about the wettest CHIRPS day (120.6 mm) of
May–December 2001–2024 on cells of the same size. This changes June–September ratios by 0.01 or less.
Two more rules are our own choices: a monthly ratio is at most 3, and stays 1 where a month has less
than 1 mm in the reference period. All settings are in `FUTURE` in `config/params.py`.

**Limits**
- Observations cover 2001–2024 but the change is counted from 1995–2014, so the change may be
  slightly too large.
- The delta method keeps today's pattern of dry spells and today's year-to-year variation.
- Rain differs a lot between the models; temperature is more certain.
- Cropland, soil, varieties and farming methods stay as they are today. CO2 effects are not included.
