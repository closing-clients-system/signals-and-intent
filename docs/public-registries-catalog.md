# Public Registries Catalog: 10 Core B2B Signals

**CCS Signals and Intent.** Verified specifications for the 10 public government and regulator datasets used as B2B signals.

**How these were verified (December 20, 2026):** every URL below was opened from this environment and returned the file or API response described, except where noted. Column names come from the live files. Counts are snapshots from mid-December 2026 and will change with each refresh; always recount after a pull.

**Common notes:**

- Websites and emails: most registries do **not** include a company website or email. Where they do, it is listed. Everything else needs domain matching (Monid or Treg) and a contact pull (AI Ark, Treg fallback).
- SEC sites reject requests without a descriptive `User-Agent` header that includes a contact address. Use the student's own contact in that header.
- Socrata open data portals (Colorado, New York, Texas, USAC, NYC) accept SoQL query parameters (`$where`, `$select`, `$limit`, `$order`) on `.csv` endpoints. Page with `$limit` and `$offset` for large pulls.
- Play 1 = pitch the companies on the list. Play 2 = pitch the B2B vendors who sell to them and offer a filtered slice of the list (Trojan Horse, top CCS priority).
- Pull any signal with `python3 scripts/pull_signal.py --signal <id>`. YAML configs live in `signals/`. Short ids such as `sba-7a` map to catalog ids such as `sba_7a_loans`.

---

## 1. USAspending: federal contract awards

| Item | Detail |
|---|---|
| Signal ID | `usaspending_awards` |
| What it is | New US federal contract awards, with the winning company, amount, agency, NAICS, and start date |
| Source page | https://www.usaspending.gov/ |
| API | `POST https://api.usaspending.gov/api/v2/search/spending_by_award/` (JSON body; a GET returns 405) |
| Format | JSON, paginated (`page`, `limit`, `page_metadata.hasNext`) |
| Refresh | Daily. Defense awards post with about a 90-day delay, so recent pulls are mostly civilian agencies |
| Website / email in source | No |

**Request body (verified):**

```json
{
  "filters": {
    "award_type_codes": ["A", "B", "C", "D"],
    "award_amounts": [{"lower_bound": 250000}],
    "time_period": [{"start_date": "2026-11-16", "end_date": "2026-12-15", "date_type": "new_awards_only"}]
  },
  "fields": ["Award ID", "Recipient Name", "Recipient UEI", "Award Amount", "Awarding Agency", "Start Date", "NAICS", "Place of Performance State Code"],
  "limit": 100,
  "page": 1
}
```

**Filters:**

- `award_type_codes` A, B, C, D (contracts only, no grants or loans).
- `award_amounts.lower_bound` 250000.
- Rolling 30-day window with `date_type: "new_awards_only"`.

**Output columns:** Award ID, Recipient Name, Recipient UEI, Award Amount, Awarding Agency, Start Date, NAICS (code and description), Place of Performance State Code. Group by Recipient UEI.

**Timing angle:** under FAR 52.204-10, prime contractors report first-tier subcontracts by the end of the month after the subcontract is awarded, so new winners are lining up staff, suppliers, and subcontractors.

**Snapshot (Nov 16 to Dec 15, 2026):** 1,601 new contracts of $250,000 or more, won by 1,110 companies, $4.28 billion total.

**Play 1 target:** the contract winners (CEO, head of contracts, operations).
**Play 2 vendor niches:** staffing firms, subcontractors, equipment suppliers, GovCon software and compliance consultants, GovCon accounting firms, surety and insurance brokers.

---

## 2. UK Contracts Finder: public contract awards

| Item | Detail |
|---|---|
| Signal ID | `uk_contracts_finder` |
| What it is | Contract award notices published by UK public buyers |
| API | `GET https://www.contractsfinder.service.gov.uk/Published/Notices/OCDS/Search?publishedFrom=YYYY-MM-DDT00:00:00&publishedTo=YYYY-MM-DDT23:59:59&stages=award&limit=100` |
| Format | OCDS JSON. Follow `links.next` (cursor) until it is absent |
| Refresh | Continuous, as buyers publish |
| Website / email in source | No company website. Buyer contact emails can appear in `parties[].contactPoint`; those are public buyer contacts, not supplier contacts |

**Filters:**

- `stages=award`, rolling 30-day `publishedFrom` / `publishedTo`.
- Keep `awards[].value.amount` of 100,000 or more (GBP). Some notices list amount 0; treat those as unknown and drop or review.

**Fields to keep:** `awards[].suppliers[].name`, `awards[].suppliers[].id` (the `GB-COH-` prefix marks a Companies House number), `awards[].value.amount`, `tender.title`, `tender.classification.description`, `buyer.name`, `awards[].contractPeriod.startDate`. Group by supplier.

**Timing angle:** under the Procurement Act 2023 (sections 68 and 73, in force since February 24, 2025), public contracts must pay valid invoices within 30 days, and the same term flows down to subcontracts.

**Snapshot (Nov 17 to Dec 16, 2026):** 2,632 award notices, 1,171 worth £100,000 or more, won by 1,100 companies. Leading sectors: construction 142, IT services 128, software 116.

**Play 1 target:** the UK contract winners (CEO, managing director, head of bids).
**Play 2 vendor niches:** staffing firms, subcontractors, equipment suppliers, software companies, UK public-sector bid consultancies.

---

## 3. SEC Form D: initial filings

| Item | Detail |
|---|---|
| Signal ID | `sec_form_d` |
| What it is | Notices of exempt securities offerings (private raises) filed with the SEC |
| Quarterly data sets page | https://www.sec.gov/data-research/sec-markets-data/form-d-data-sets |
| Quarterly ZIP example | https://www.sec.gov/files/datastandardsinnovation/data/form-d-data-sets/2026q3_d.zip |
| Daily full index (for fresh filings) | https://www.sec.gov/Archives/edgar/full-index/2026/QTR4/form.idx |
| Format | Quarterly ZIP of TSV tables; the index is fixed-width text |
| Refresh | Quarterly data sets are updated quarterly. The EDGAR full index updates daily (last data received December 19, 2026 when checked) |
| Website / email in source | No website. Issuer phone number and officer names are included |

**Quarterly ZIP tables and key columns:**

- `FORMDSUBMISSION.tsv`: ACCESSIONNUMBER, FILE_NUM, FILING_DATE, SIC_CODE, SUBMISSIONTYPE (`D` = initial, `D/A` = amendment).
- `OFFERING.tsv`: ACCESSIONNUMBER, INDUSTRYGROUPTYPE, INVESTMENTFUNDTYPE, FEDERALEXEMPTIONS_ITEMS_LIST, ISAMENDMENT, SALE_DATE, TOTALOFFERINGAMOUNT, TOTALAMOUNTSOLD.
- `ISSUERS.tsv`: ACCESSIONNUMBER, CIK, ENTITYNAME, CITY, STATEORCOUNTRY, ISSUERPHONENUMBER, ENTITYTYPE, YEAROFINC_VALUE_ENTERED.
- `RELATEDPERSONS.tsv`: ACCESSIONNUMBER, FIRSTNAME, LASTNAME, RELATIONSHIP_1..3 (executive officer, director, promoter).

**Filters:**

- Initial filings only: `SUBMISSIONTYPE = D` (or `ISAMENDMENT = false`). In the 2026 Q3 set: 10,291 initial filings and 5,661 amendments.
- Raise size band, for example $2M to $50M on TOTALOFFERINGAMOUNT (skip "Indefinite" unless wanted).
- Drop `INDUSTRYGROUPTYPE = Pooled Investment Fund` when selling to operating companies; keep it when the vendor sells to funds.
- Join tables on ACCESSIONNUMBER.

**For weekly freshness:** filter `form.idx` rows where form type is `D`, then open `primary_doc.xml` in each filing folder on https://www.sec.gov/ for the same fields.

**Timing angle:** under Regulation D Rule 503, a Form D is due no later than 15 calendar days after the first sale of securities, so a filing means money was just raised.

**Snapshot:** 3,397 Form D filings from Nov 15 to Dec 14, 2026 by 3,332 filers (1,939 pooled funds, 344 technology, 283 real estate).

**Play 1 target:** founders and CEOs of newly funded operating companies.
**Play 2 vendor niches:** payroll and HR providers, recruiters, accounting firms, fund administrators, investor-portal and data-room software, securities counsel, audit firms.

---

## 4. SBA 7(a) loans ($500K+, established businesses)

| Item | Detail |
|---|---|
| Signal ID | `sba_7a_loans` |
| What it is | SBA 7(a) loan approvals with borrower name, address, lender, amount, industry, and business age |
| Source page | https://data.sba.gov/dataset/7a-504-foia |
| File | https://data.sba.gov/sites/default/files/uploaded_resources/FOIA_7a_FY2020_Present_asof_260930.csv |
| Format | CSV (about 188 MB for FY2020 to present) |
| Refresh | Quarterly, typically about one month after the quarter ends. The current file is as of September 30, 2026 |
| Website / email in source | No |

**Columns (verified header):** AsOfDate, Program, LocationID, BorrName, BorrStreet, BorrCity, BorrState, BorrZip, BankName, BankFDICNumber, BankNCUANumber, BankStreet, BankCity, BankState, BankZip, GrossApproval, SBAGuaranteedApproval, ApprovalDate, ApprovalFY, FirstDisbursementDate, ProcessingMethod, InitialInterestRate, FixedorVariableInterestInd, TermInMonths, NaicsCode, NaicsDescription, FranchiseCode, FranchiseName, ProjectCounty, ProjectState, SBADistrictOffice, CongressionalDistrict, BusinessType, BusinessAge, LoanStatus, PaidInFullDate, ChargeOffDate, GrossChargeOffAmount, RevolverStatus, JobsSupported, CollateralInd, SoldSecMrktInd.

**Filters:**

- `ApprovalFY` = the latest fiscal year (2026 in the current file).
- `BusinessAge` = "Existing or more than 2 years old" (skips startups and change-of-ownership rows).
- `GrossApproval` >= 500000.

**Snapshot (FY2026):** 31,804 established businesses, 6,070 loans of $500K or more.

**Note:** the data is quarterly and lags, so use it as a "recently funded" list, not a same-week event. Say "this year" rather than naming a month unless ApprovalDate supports it.

**Play 1 target:** owners and CFOs of funded established businesses.
**Play 2 vendor niches:** commercial insurance brokers, fractional CFOs, equipment suppliers and lenders, B2B software vendors, growth marketing agencies, commercial real estate brokers.

---

## 5. SEC Investment Advisers (IAPD / RIAs, $100M to $1B AUM)

| Item | Detail |
|---|---|
| Signal ID | `sec_iapd_rias` |
| What it is | SEC-registered investment advisers and exempt reporting advisers, with registration, address, website, and regulatory AUM |
| Source page | https://adviserinfo.sec.gov/compilation |
| File (dated) | https://reports.adviserinfo.sec.gov/reports/CompilationReports/IA_FIRM_SEC_Feed_12_19_2026.xml.gz |
| Format | Gzipped XML. Root `IAPDFirmSECReport` with `GenOn` date; one `Firm` node per adviser |
| Refresh | The compilation is refreshed regularly; the file name carries the date (`MM_DD_YYYY`). Check the compilation page for the newest file |
| Website / email in source | Website yes (`WebAddr`). No email. Phone in `MainAddr PhNb` |

**Key XML fields:**

- `Info`: FirmCrdNb, SECNb, BusNm, LegalNm.
- `MainAddr`: Strt1, City, State, PostlCd, PhNb.
- `Rgstn`: FirmType (`Registered` or `ERA`), St, Dt.
- `Part1A/Item1/WebAddrs/WebAddr`: website(s).
- `Part1A/Item5F` attribute `Q5F2C`: regulatory assets under management.

**Filters:**

- `Item5F Q5F2C` between 100,000,000 and 1,000,000,000.
- `WebAddr` present.

**Verified counts (Dec 19, 2026 file):** 24,220 firms (17,292 registered, 6,928 exempt reporting advisers); 21,326 firms with at least one WebAddr; 16,916 reporting AUM; 10,090 firms with AUM from $100M to $1B, of which 9,282 have a WebAddr.

**Timing angle:** this is a registry snapshot, not an event. Use it for a well-targeted mid-market RIA list, or compare two dated files to find newly registered advisers and AUM changes.

**Play 1 target:** RIAs managing $100M to $1B (managing partner, COO, chief compliance officer).
**Play 2 vendor niches:** WealthTech software, AI meeting notes and advisor tools, compliance consultants, managed IT providers, financial marketing agencies, custodial and reporting vendors.

---

## 6. FDIC insured banks ($100M to $1B assets)

| Item | Detail |
|---|---|
| Signal ID | `fdic_banks` |
| What it is | Active FDIC-insured US banks and savings institutions, with assets, deposits, branches, and website |
| API docs | https://banks.data.fdic.gov/docs/ |
| CSV | https://banks.data.fdic.gov/api/institutions?filters=ACTIVE:1&fields=CERT,NAME,CITY,STALP,ASSET,DEP,OFFDOM,WEBADDR,DATEUPDT&limit=10000&format=csv |
| Format | CSV (JSON also available) |
| Refresh | Quarterly financials (call reports); the index is updated as institutions change |
| Website / email in source | Website yes (`WEBADDR`). No email |

**Columns (verified):** ASSET, CERT, CITY, DATEUPDT, DEP, ID, NAME, OFFDOM, STALP, WEBADDR.

**Filters:**

- `ACTIVE:1`.
- `ASSET` is reported in **thousands**: between 100000 and 1000000 for $100M to $1B.

**Snapshot (Dec 2026):** 4,191 active banks, 4,120 with a website.

**Timing angle:** registry snapshot. Useful as a targeted list; look for FDIC enforcement actions or mergers as event overlays if needed.

**Play 1 target:** community and mid-size banks (COO, chief digital officer, VP lending, CMO).
**Play 2 vendor niches:** fintech and core-adjacent software, AI customer support, lending automation, bank marketing agencies, audit and compliance consultants, managed IT and cybersecurity providers.

---

## 7. State new business filings (Colorado, New York, Texas)

### 7a. Colorado new entities

| Item | Detail |
|---|---|
| Signal ID | `co_new_business` |
| Source | https://data.colorado.gov/resource/4ykn-tg5h.csv |
| Example filtered pull | `https://data.colorado.gov/resource/4ykn-tg5h.csv?$select=entityid,entityname,entitytype,principalcity,entityformdate&$where=entityformdate>='2026-11-19T00:00:00' AND entitystatus='Good Standing'&$order=entityformdate DESC&$limit=50000` |
| Format | CSV (Socrata) |
| Refresh | Daily |
| Website / email in source | No. Registered agent name is included |

**Columns (verified):** entityid, entityname, principaladdress1, principaladdress2, principalcity, principalstate, principalzipcode, principalcountry, mailingaddress1 ... mailingcountry, entitystatus, jurisdictonofformation (spelled this way in the file), entitytype, agentfirstname, agentmiddlename, agentlastname, agentsuffix, agentorganizationname, agent address fields, entityformdate.

**Filters:** `entityformdate` within the last 30 days, `entitystatus = 'Good Standing'`, `entitytype` in DLLC or DPC. Optional `principalcity` filter.

**Rule:** entities must keep a registered agent on file and file a periodic report in their window or become noncompliant (https://www.sos.state.co.us/pubs/business/FAQs/status.html).

**Snapshot:** 13,509 new businesses formed Nov 19 to Dec 17, 2026.

### 7b. New York new LLCs (120-day publication rule)

| Item | Detail |
|---|---|
| Signal ID | `ny_new_llc` |
| Source | https://data.ny.gov/resource/n9v6-gdp6.csv (Active Corporations: Beginning 1800) |
| Format | CSV (Socrata) |
| Refresh | Regular updates (the Dec 2026 pull showed an update dated Dec 16, 2026) |
| Website / email in source | No. Process address and registered agent are included |

**Columns (verified):** dos_id, current_entity_name, initial_dos_filing_date, county, jurisdiction, entity_type, dos_process_name, dos_process_address_1, dos_process_address_2, dos_process_city, dos_process_state, dos_process_zip, chairman_name and address, registered_agent_name and address, location_name and address.

**Filters:** `entity_type = 'DOMESTIC LIMITED LIABILITY COMPANY'`, `initial_dos_filing_date` within the last 30 days.

**Deadline:** `initial_dos_filing_date` + 120 days. Under NY LLC Law section 206, a new LLC must publish notice once a week for six weeks in two newspapers designated by the county clerk, then file a Certificate of Publication with a $50 fee. If it misses, its authority to do business in New York is suspended (https://dos.ny.gov/certificate-publication-domestic-limited-liability-company-0).

**Snapshot:** 13,594 new domestic LLCs filed Nov 16 to Dec 15, 2026, with deadlines from Mar 16 to Apr 14, 2027.

### 7c. Texas new sales tax permits

| Item | Detail |
|---|---|
| Signal ID | `tx_new_sales_tax_permit` |
| Source | https://data.texas.gov/resource/jrea-zgmq.csv (Active Sales Tax Permit Holders) |
| Format | CSV (Socrata) |
| Refresh | Regular updates |
| Website / email in source | No |

**Columns (verified):** taxpayer_number, taxpayer_name, taxpayer_address, taxpayer_city, taxpayer_state, taxpayer_zip_code, taxpayer_county_code, taxpayer_organization_type, outlet_number, outlet_name, outlet_address, outlet_city, outlet_state, outlet_zip_code, outlet_county_code, outlet_naics_code, outlet_inside_outside_city_limits_indicator, outlet_permit_issue_date, outlet_first_sales_date.

**Filters:** `outlet_permit_issue_date` within the last 30 days. Group by `taxpayer_number`.

**Rule:** every permit holder files a return each period, even with no sales. Monthly filers report by the 20th of the next month; quarterly filers report October to December sales by January 20. Late reports carry a $50 penalty each (https://comptroller.texas.gov/taxes/sales/).

**Snapshot:** 13,907 businesses with new permits issued Nov 16 to Dec 12, 2026.

**Play 1 target (all three states):** founders and owners of brand-new businesses.
**Play 2 vendor niches:** bookkeeping and accounting firms, payroll providers, business insurance brokers, banks and business banking, formation and legal publishing services (NY), POS and sales tax software (TX), AI phone receptionist and business software vendors, registered agent services (CO).

---

## 8. NIH SBIR/STTR research grants

| Item | Detail |
|---|---|
| Signal ID | `nih_sbir_sttr` |
| What it is | NIH small business research grants (SBIR/STTR) to for-profit US companies |
| Search / export | https://reporter.nih.gov/advanced-search and https://reporter.nih.gov/exporter |
| API docs | https://api.reporter.nih.gov/ |
| API | `POST https://api.reporter.nih.gov/v2/projects/search` (JSON body) |
| Format | JSON (the exporter gives CSV or Excel) |
| Refresh | As awards are issued; weekly pulls are enough |
| Website / email in source | No |

**Request body (verified):**

```json
{
  "criteria": {"fiscal_years": [2026, 2027], "activity_codes": ["R41", "R42", "R43", "R44", "SB1", "U44"]},
  "include_fields": ["ProjectNum", "Organization", "ContactPiName", "AwardAmount", "AwardNoticeDate", "AgencyIcAdmin", "FiscalYear", "ActivityCode", "ProjectTitle"],
  "offset": 0,
  "limit": 500
}
```

**Output fields:** organization.org_name, organization.org_city, organization.org_state, organization.primary_uei, award_amount, award_notice_date, contact_pi_name, agency_ic_admin.abbreviation, activity_code, project_title. Deduplicate by organization name.

**Activity codes:** R43/R44 = SBIR Phase I/II, R41/R42 = STTR Phase I/II, plus SB1 and U44.

**Snapshot:** the API returned 1,437 FY2026 and FY2027 SBIR/STTR projects on December 20, 2026 (the mid-December snapshot counted 1,428 awards across 1,159 companies).

**Timing angle:** award notice means non-dilutive cash that must be spent on research, trials, lab supplies, and compliance.

**Play 1 target:** CEOs, heads of R&D, and clinical operations leads at funded companies.
**Play 2 vendor niches:** contract research organizations, lab equipment suppliers, FDA regulatory consultants, life-sciences staffing, biotech software, grant accounting firms.

---

## 9. California WARN layoff notices

| Item | Detail |
|---|---|
| Signal ID | `ca_warn` |
| What it is | California WARN Act notices of mass layoffs, closures, and relocations |
| Program page | https://edd.ca.gov/en/jobs_and_training/layoff_services_warn/ |
| File | https://edd.ca.gov/siteassets/files/jobs_and_training/warn/warn_report1.xlsx |
| Format | Excel. Sheets: Index, WARN Report Summary, `Detailed WARN Report ` (note the trailing space in the sheet name), Call Center Relocations Summary, Call Center Relocations Report, Industry List |
| Refresh | Updated every Tuesday and Thursday (per the file's Index sheet). The file covers the current fiscal year from July 1 |
| Website / email in source | No |

**Columns (Detailed WARN Report, verified):** County/Parish, Notice Date, Processed Date, Effective Date, Company, Layoff/Closure, No. Of Employees, Address, Related Industry.

**Filters:** `Effective Date` today or later (upcoming layoffs). Keep County, Company, Layoff/Closure, No. Of Employees, Address, Related Industry.

**Rule:** employers planning a mass layoff, closure, or relocation must give 60 days written notice to workers and the state; late or incomplete notices can bring civil penalties.

**Play 1 target:** HR leaders at employers with upcoming layoffs. Handle with care: the tone must be respectful, never opportunistic.
**Play 2 vendor niches:** outplacement firms, staffing and recruiting agencies, benefits administrators, employment law firms, HR consultants.

---

## 10. E-Rate school and library bids

| Item | Detail |
|---|---|
| Signal ID | `erate_form_470` |
| What it is | FCC Form 470 requests from schools and libraries asking vendors to bid on internet, Wi-Fi, and network equipment and services |
| Program page | https://www.usac.org/e-rate/applicant-process/competitive-bidding/ |
| CSV | https://opendata.usac.org/resource/jt8s-3q52.csv?funding_year=2027&$limit=100000 |
| Format | CSV (Socrata). One row per service request, so keep one row per `application_number` |
| Refresh | Updated regularly (the Dec 2026 pull noted an update on Dec 11) |
| Website / email in source | **Yes.** `website_url`, `billed_entity_email`, `contact_name`, `contact_email`, `contact_phone`, and technical contact fields are in the file |

**Key columns (verified):** application_number, funding_year, fcc_form_470_status, allowable_contract_date, certified_date_time, billed_entity_name, applicant_type, website_url, billed_entity_city, billed_entity_state, contact_name, contact_email, service_category, service_type, function.

**Filters:**

- `fcc_form_470_status = Certified`.
- `allowable_contract_date` today or later (still inside the bid window).
- `service_type` / `function` matching what the vendor sells.

**Rule (E-Rate competitive bidding):** after a Form 470 is posted, the applicant must wait at least 28 days before selecting a vendor, and price must be the most heavily weighted factor. `allowable_contract_date` is the first day the applicant may sign.

**Snapshot (FY2027, Dec 2026):** 5,920 certified Form 470 requests since July 1, 2,996 still inside their 28-day window.

**Play 1 target:** schools, libraries, and districts with open bid windows. They publish a contact email, but cold outreach to public entities should respect procurement rules; many vendors respond through the formal bid instead.
**Play 2 vendor niches:** ISPs and telecom carriers, Wi-Fi and network integrators, cabling contractors, E-Rate consultants, managed IT providers serving schools.

---

## Play 2 Trojan Horse example: NYC façade inspection deadline (Local Law 11, FISP Cycle 10)

| Item | Detail |
|---|---|
| Signal ID | `nyc_facade_fisp` |
| What it is | NYC DOB NOW façade compliance filings for buildings over six stories |
| Data | https://data.cityofnewyork.us/resource/xubg-57si.csv (Socrata). The older `/api/views/xubg-57si/rows.csv` download returns 410 Gone (deprecated) |
| Rule page | https://www.nyc.gov/site/buildings/safety/facade-fees-penalties.page |
| Refresh | Updated regularly |
| Website / email in source | No. Owner name, owner business name, and owner address are included |

**Columns (verified):** tr6_no, control_no, filing_type, cycle, bin, house_no, street_name, borough, block, lot, submitted_on, current_status, qewi_name, qewi_bus_name, owner_name, owner_bus_name, owner_bus_street_name, owner_city, owner_state, owner_zip, filing_date, filing_status, prior_status, late_filing_amt, failure_to_file_amt, failure_to_correct_amt.

**Filters:**

1. Keep rows where `cycle = 9` and `block` ends in 4, 5, 6, or 9 (sub-cycle 10A).
2. Drop every `bin` that also has a `cycle = 10` row.
3. Keep the latest filing per `bin`.

**Verified recount (Dec 20, 2026):** 6,315 sub-cycle 10A buildings in cycle 9, 4,328 with no cycle 10 row yet.

**Rule:** buildings over six stories need a façade inspection every 5 years. Sub-cycle 10A deadline is **February 21, 2027**. Late filing costs $1,000 a month; failure to file costs $5,000 a year; unsafe findings need a sidewalk shed and repairs within 90 days.

**Play 1 target:** building owners and property managers of buildings that have not filed.
**Play 2 vendor niches:** façade engineers and qualified inspectors, sidewalk shed and scaffolding companies, masonry and restoration contractors, property management firms, expediters.

This is the model Play 2 deadline campaign: a fixed date, a public list of who has not complied, and a clear set of vendors racing to book the work before the deadline.
