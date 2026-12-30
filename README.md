# Cliodynamics
Work and code associated with looking at some research by Turchin et al
- Turchin's website: https://peterturchin.com/cliodynamics/
- Journal : http://escholarship.org/uc/irows_cliodynamics

## 2026 Fork Update: Fixed Australian Model (1945–2025)

This fork corrects five errors in the original 2021 Australian notebook and extends the data to 2025 using public government statistics.

Australia's political stress score is roughly one third of the United States level in 2025 when measured with typical worker earnings. The gap comes mostly from lower Australian public debt and stronger worker pay relative to the economy, while voter distrust in government is nearly as high in Australia as in the United States.

![Australia's political stress stays well below the United States](output/PSIAustralia_vs_US.png)

![Why Australia's score is lower: less debt and stronger relative pay](output/PSIAustralia_drivers.png)

### Snapshot of the main comparison

| Measure (2025) | Australia | United States |
|:--|--:|--:|
| Political Stress Indicator (typical pay) | 32 | 120 |
| Government debt (% of GDP) | 52% | 122% |
| Distrust in government (% of voters) | 68% | 78% |
| Worker pay vs. economy (1980 = 100) | 72 | 58 |

Full year-by-year numbers across all three Australian wage measures (total wage share, typical full-time earnings, and statutory minimum award pay) are in [`output/australia_psi_1945_2025.csv`](output/australia_psi_1945_2025.csv).

### What was fixed from the 2021 notebook

1. **Debt used a price index by mistake.** In `data/cliondynamcis.xlsx`, the debt column linked to Butlin's GDP price deflator instead of public debt. It now uses International Monetary Fund historical and current public debt data.
2. **Distrust was inverted.** The 2021 data copied the survey row for voters who *trust* government instead of those who think politicians *look after themselves*. It now uses the Australian Election Study distrust series through 2025 ([`data/aes_trust_1969_2025.csv`](data/aes_trust_1969_2025.csv)).
3. **Youth share missed the paper's scaling.** Turchin and Korotayev divide the share of adults aged 20 to 29 by 0.60 to discount children and retirees; the 2021 notebook omitted that factor.
4. **The elite-crowding count started in 1924 instead of 1945.** The paper starts the accumulation equation at 1.0 in 1945.
5. **Real 2011–2025 data replaced linear projections.** Official International Monetary Fund, World Bank, Australian Election Study, Reserve Bank of Australia, and Australian Bureau of Statistics series now run through 2025.

To rebuild the tables and charts from cached inputs or re-download official sources:

```bash
python3 scripts/update_australia_psi.py
python3 scripts/update_australia_psi.py --fetch
```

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
