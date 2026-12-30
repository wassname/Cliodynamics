# Cliodynamics
Work and code associated with looking at some research by Turchin et al
- Turchin's website: https://peterturchin.com/cliodynamics/
- Journal : http://escholarship.org/uc/irows_cliodynamics

## 2026 Fork Update: Bug Fixes & 1945–2025 Official Data Refresh

This fork fixes five verified bugs in the original 2021 Australian notebook (`notebooks/AUS_PSI.ipynb` and `data/cliodynamics_use.csv`) and updates all inputs through **2025** using official public sources via [`scripts/update_australia_psi.py`](scripts/update_australia_psi.py):

1. **`RelDebt` was the GDP deflator:** In `data/cliondynamcis.xlsx` (`fwc_annual!J2 = T2`), `RelDebt` linked to `ButlinGDPdef` (a 2010=100 price index) instead of public debt/GDP. Replaced with IMF Historical Public Debt (`d`, 1945–1988) + IMF WEO General Government Gross Debt (`GGXWDG_NGDP`, 1989–2025).
2. **`Distrust` was inverted:** `cliodynamics_use.csv` copied the AES *"People in government can be trusted"* row instead of *"People in government look after themselves"*. Replaced with [`data/aes_trust_1969_2025.csv`](data/aes_trust_1969_2025.csv) (ANU Australian Election Study 1969–2025, `74.6%` in 2019 → `70%` in 2022 → `68%` in 2025).
3. **`Age20_29` missed `/ 0.60` scaling:** `PSI2020.R` divides percent `Age20_29` by `60` (discounting children/elderly); the 2021 notebook used raw proportions without `/ 0.60` (40% understatement).
4. **Elite ODE started in `1924` instead of `1945`:** `PSI2020.R` sets `elite[1945] = 1`; starting in 1924 shrank `elite[1945]` to `0.541` and shifted `e/ε` by ~5×.
5. **Observed 2011–2025 series instead of unanchored linear fits:** Extended through 2025 with World Bank WDI (urbanization, age 20–29, nominal GDPpc AUD), IMF WEO, ANU AES, ABS AWE + RBA H4 (`NFAE`/`WPI`), FRED Penn World Table (`LABSHPAUA156NRUG`), and ILOSTAT (`LAP_2GDP_NOC_RT_A`).

![Updated Australia vs US Political Stress Indicator (1945–2025)](output/PSIAustralia_updated.png)

### Updated Australia vs. US PSI (exact `PSI2020.R` equations, `e[1945] = 1`)

| Year | US PSI | AU PSI (AWE + RBA) | AU PSI (Labor share) | AU PSI (FWC award + WPI) | AU Debt/GDP | AU Distrust | AU RelWage (AWE) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1945 | 6.3 | 8.1 | 8.1 | 7.7 | 89.7% | 49.0% | 1.012 |
| 1960 | 2.0 | 4.0 | 4.0 | 2.7 | 48.3% | 49.0% | 1.020 |
| 1980 | 2.6 | 3.3 | 3.3 | 2.8 | 21.2% | 70.4% | 1.000 |
| 2000 | 9.6 | 4.5 | 3.3 | 5.3 | 19.5% | 67.7% | 0.788 |
| 2010 | 33.4 | 7.3 | 4.2 | 13.0 | 20.3% | 63.2% | 0.739 |
| 2019 | 74.3 | 28.1 | 13.8 | 65.7 | 46.5% | 74.6% | 0.737 |
| 2020 | 80.6 | 33.7 | 16.7 | 81.3 | 56.9% | 73.1% | 0.756 |
| **2025** | **119.5** | **32.4** | **15.1** | **92.1** | **51.9%** | **68.0%** | **0.716** |

Run offline from cached inputs or refresh live APIs:

```bash
python3 scripts/update_australia_psi.py          # offline rebuild from data/australia_official_1945_2025.csv
python3 scripts/update_australia_psi.py --fetch  # re-fetch IMF, World Bank, FRED, ILOSTAT, RBA
```

Outputs: [`data/australia_official_1945_2025.csv`](data/australia_official_1945_2025.csv), [`output/australia_psi_1945_2025.csv`](output/australia_psi_1945_2025.csv), and [`output/PSIAustralia_updated.png`](output/PSIAustralia_updated.png).

---



## Preprint
Turchin, P., Korotayev, A., 2020. The 2010 Structural-Demographic Forecast for the 2010–2020 Decade: A Retrospective Assessment [WWW Document]. URL osf.io/preprints/socarxiv/7ahqn

- Preprint : https://osf.io/preprints/socarxiv/7ahqn/
- Supplementary : https://osf.io/7ymnw/
License
CC-By Attribution 4.0 International


## Data Sources
- Cross National Time Series - https://www.cntsdata.com/
- Production Workers - https://www.measuringworth.com/datasets/uswage/


## Plot from Paper Data
### USA Political Stress Indicator prediction [data up to 2011]
![Political Stress Indicator](https://github.com/RichardScottOZ/Cliodynamics/blob/main/Turchin_Korotayev_R/Political_Stress_indicator.png)

## Australian Reseach
### Australian Political Stress Indicator prediction [data up to 2011 - see notebook]
![Political Stress Indicator](https://github.com/RichardScottOZ/Cliodynamics/blob/main/data/PSIAustralia.png)


## Australia
### Aim to replicate this from Australian Data Sources
- ABS
- ausmacrostrat.org : http://ausmacrodata.org/categories.php
- others

### Approach
Find repos of people that have done the hard work of data mining government websites

### Need Data
- Production Wage - use Fitter Wage from FWC
- Unskilled Wage - use Minimum Wage from FWC
- GDP per capital: ausmacrodata Real GDP and ausmacrodata Estimated Resident Population - use 
- Urbanization - World Bank: https://data.worldbank.org/indicator/SP.URB.TOTL.IN.ZS?locations=AU - ABS census has this and can interpolate between for a good approximation
- Percent of population aged 20-29: ausmacrodata employed 20-24 and ausmacrodata employed 25-34 - ABS has breakdowns of 20-24 and 25-29 so can add them
- National Debt scaled by GDP: ausmacrodata Current Account and ausmacrodata Real GDP - see economic history
- Distrust [percent responding negatively to the government]
	- https://www.aph.gov.au/~/~/link.aspx?_id=1713CA0133C845D8B54945046F5C7B8B
	- https://australianelectionstudy.org/wp-content/uploads/Trends-in-Australian-Political-Opinion-1987-2019.pdf
	- https://dataverse.ada.edu.au/dataset.xhtml?persistentId=doi:10.26193/231VJS&version=2.0
		- https://australianelectionstudy.org/interactive-charts/
	
### Higher Education
- https://www.dese.gov.au/higher-education-statistics/student-data/selected-higher-education-statistics-time-series-data
- https://www.dese.gov.au/higher-education-statistics/student-data/selected-higher-education-statistics-2013-student-data
- Higher Education Students by Gender and Broad Field of Study, 1983-2000 ...

### References
#### Minimum Wage
- https://www.measuringworth.com/datasets/auswages/auswagesources.php
- https://melbourneinstitute.unimelb.edu.au/assets/documents/hilda-bibliography/other-publications/2013/Bray_Reflections_on_Evolution_of_Minimum_Wage.pdf
- https://www.fwc.gov.au/waltzing-matilda-and-the-sunshine-harvester-factory/historical-material/australian-minimum-wage-since-1906
- https://www.aph.gov.au/About_Parliament/Parliamentary_Departments/Parliamentary_Library/pubs/rp/rp1819/Quick_Guides/Earnings

#### Economic History
- https://github.com/MattCowgill/auseconhist
- https://rse.anu.edu.au/research/centre-economic-history/source-papers-economic-history
- https://github.com/MattCowgill/auseconhist
- https://rse.anu.edu.au/research/centre-economic-history/source-papers-economic-history

### Distrust
- https://dataverse.ada.edu.au/dataverse.xhtml?alias=australian-voter-study
- data from each 3 year election cycle only
