# %% [markdown]
# # 01 · Data Cleaning: Savanna Logistics Staff Medical Scheme (Jan–Oct 2026)
#
# **Goal:** turn the raw extracts into a model I can trust for the 1 Jan 2027 renewal discussion.
# Every fix is logged (issue → rows affected → treatment) so the analysis can be audited.
#
# | Source | Content |
# |---|---|
# | `claims_jan_oct_2026.csv` | Claim lines for services Jan–Oct 2026, extracted 10 Dec 2026 |
# | `membership_register.csv` | Lives, benefit category (cadre), cover dates |
# | `provider_master.csv` | Provider codes, tiers, facility types |
# | `benefit_schedule_2026.csv` | Panels, limits and premium per life by category (underwriting) |

# %%
import re, sqlite3, difflib
import numpy as np
import pandas as pd
pd.set_option("display.width", 170); pd.set_option("display.max_columns", 25)
RAW, CLEAN = "../data/raw/", "../data/clean/"
claims_raw = pd.read_csv(RAW + "claims_jan_oct_2026.csv", dtype=str, keep_default_na=False)
members_raw = pd.read_csv(RAW + "membership_register.csv", dtype=str, keep_default_na=False)
providers_raw = pd.read_csv(RAW + "provider_master.csv", dtype=str)
schedule = pd.read_csv(RAW + "benefit_schedule_2026.csv")
issues = []
def log(table, issue, rows, treatment):
    issues.append({"table": table, "issue": issue, "rows_affected": int(rows), "treatment": treatment})
for n, d in [("claims", claims_raw), ("members", members_raw), ("providers", providers_raw), ("schedule", schedule)]:
    print(f"{n:10s}{str(d.shape):14s}{list(d.columns)}")
schedule

# %% [markdown]
# ## 1. Profile first
# Everything is read as text so that nothing gets silently coerced.

# %%
for col in ["Benefit", "Claim Status", "Admission Type"]:
    print(claims_raw[col].value_counts().to_string(), "\n")
print("Provider spellings:", claims_raw["Provider Name"].nunique(), "for", len(providers_raw), "providers")
print("Benefit Category labels:", sorted(members_raw["Benefit Category"].unique()))

# %%
def snake(c):
    c = re.sub(r"([a-z])([A-Z])", r"\1_\2", c.strip())          # DischargeDate -> Discharge_Date
    return re.sub(r"[^0-9a-zA-Z]+", "_", c).strip("_").lower()
claims = claims_raw.rename(columns=snake)
members = members_raw.rename(columns=snake)
providers = providers_raw.rename(columns=snake)
log("all", "Inconsistent column names ('Member No.', 'Service/Admission Date', 'DischargeDate')", 0, "Converted to snake_case")
list(claims.columns)

# %% [markdown]
# ## 2. Claims
# ### 2.1 Duplicates, labels, member numbers

# %%
n0 = len(claims); claims = claims.drop_duplicates()
log("claims", "Exact duplicate rows (double-loaded batch)", n0 - len(claims), "Dropped")
status_map = {"approved": "Approved", "paid": "Approved", "rejected": "Rejected", "declined": "Rejected"}
benefit_map = {"outpatient": "Outpatient", "op": "Outpatient", "out-patient": "Outpatient", "out patient": "Outpatient",
               "inpatient": "Inpatient", "ip": "Inpatient", "in-patient": "Inpatient", "dental": "Dental",
               "optical": "Optical", "optics": "Optical"}
claims["status"] = claims.claim_status.str.strip().str.lower().map(status_map)
claims["benefit"] = claims.benefit.str.strip().str.lower().map(benefit_map)
claims["admission_type"] = claims.admission_type.str.strip().str.title().replace("", np.nan)
assert claims.status.notna().all() and claims.benefit.notna().all()
log("claims", "Claim status in 7 spellings (Paid, Declined, APPROVED...)", (~claims_raw["Claim Status"].isin(["Approved", "Rejected"])).sum(), "Mapped to Approved / Rejected")
log("claims", "Benefit in 12 spellings (OP, IN-PATIENT, Optics...)", (~claims_raw.Benefit.isin(["Outpatient", "Inpatient", "Dental", "Optical"])).sum(), "Mapped to 4 benefits")
log("claims", "Admission type casing (DIRECT, REFERRAL)", claims_raw["Admission Type"].str.isupper().sum(), "Title-cased")

def norm_member(x):
    d = re.sub(r"\D", "", x)
    return f"SLL{d[:5]}-{d[5:7]}" if len(d) == 7 else None
bad = (claims_raw["Member No."] != claims_raw["Member No."].map(norm_member)).sum()
claims["member_no"] = claims.member_no.map(norm_member)
assert claims.member_no.notna().all()
log("claims", "Member numbers in 3 formats (sll0012301, 'SLL00123 01')", bad, "Rebuilt canonical SLL#####-## key")

# %% [markdown]
# ### 2.2 Provider names → provider codes
# Claims carry free-text provider names. I normalise the text, fuzzy-match it to the provider master and
# **print the mapping for review**. In practice, Provider Relations would sign this mapping off.

# %%
def norm_name(s):
    s = s.lower().strip()
    s = re.sub(r"[^a-z ]", " ", s)
    for a, b in [(r"\bhosp\b", "hospital"), (r"\bmed\b", "medical"), (r"\brd\b", "road"), (r"\bcenter\b", "centre"),
                 (r"\b(ltd|msa)\b", "")]:
        s = re.sub(a, b, s)
    return re.sub(r"\s+", "", s)
master = {norm_name(n): c for n, c in zip(providers.provider_name, providers.provider_code)}
mapping = {}
for raw_name in claims.provider_name.unique():
    k = norm_name(raw_name)
    best = difflib.get_close_matches(k, master, n=1, cutoff=0.75) or [m for m in master if m.startswith(k)]
    mapping[raw_name] = master[best[0]] if best else None
print(pd.Series(mapping).sort_values().to_string())
claims["provider_code"] = claims.provider_name.map(mapping)
assert claims.provider_code.notna().all()
log("claims", f"Provider as free text: {claims_raw['Provider Name'].nunique()} spellings for {len(providers)} providers",
    (~claims_raw["Provider Name"].isin(providers.provider_name)).sum(), "Normalised + fuzzy-matched to codes; mapping reviewed")

# %% [markdown]
# ### 2.3 Amounts, reversals, resubmissions

# %%
def parse_amt(x):
    x = x.strip()
    return np.nan if x == "" else float(re.sub(r"[^0-9.\-]", "", x))
claims["amount_billed"] = claims.amount_billed.map(parse_amt)
claims["amount_approved"] = pd.to_numeric(claims.amount_approved)
log("claims", "Amount billed as text ('KES 4,500', 'Ksh4500', '4,500.00')", claims_raw["Amount Billed"].str.contains(r"[^0-9.\-]", regex=True).sum(), "Parsed to numeric")
ratio = claims.amount_billed / claims.amount_approved.where(claims.amount_approved > 0)   # rejected lines have approved = 0
typo = (ratio > 50) | ((claims.status == "Rejected") & (claims.amount_billed > 80 * claims.groupby("benefit").amount_billed.transform("median")))
claims.loc[typo, "amount_billed"] = claims.loc[typo, "amount_billed"] / 100
log("claims", "Amount billed about 100x approved (extra zeros typed)", typo.sum(), "Divided by 100; approved amount (system field) used for cost")

claims["is_reversal"] = claims.claim_no.str.endswith("-R")
claims = claims.sort_values("claim_no")   # originals (JA26-2xxxxx) sort before resubmissions (JA26-9xxxxxx)
key = ["member_no", "provider_code", "service_admission_date", "benefit", "amount_billed"]
resub = claims[~claims.is_reversal].duplicated(subset=key, keep="first")
resub_idx = claims[~claims.is_reversal][resub].index
print("resubmissions:", len(resub_idx), "| share with JA26-9 prefix:", claims.loc[resub_idx, "claim_no"].str.startswith("JA26-9").mean().round(2))
claims = claims.drop(resub_idx)
log("claims", "Reversal lines (negative, suffix -R)", claims.is_reversal.sum(), "Kept; they net off the original")
log("claims", "Resubmitted claims under a new claim number", len(resub_idx), "Dropped the later copy")

# %% [markdown]
# ### 2.4 Dates: one format per provider billing system
# Service dates mix ISO, `dd/mm/yyyy`, `dd-Mon-yyyy`, Excel serials and blanks. `03/04/2026` is ambiguous, so
# I infer the slash format **per provider**: any first component above 12 means dd/mm, and any second component above 12 means mm/dd.

# %%
slash = claims[claims.service_admission_date.str.match(r"^\d{2}/\d{2}/\d{4}$")]
parts = slash.service_admission_date.str.split("/", expand=True).astype(int)
ev = pd.DataFrame({"provider_code": slash.provider_code, "first_gt12": parts[0] > 12, "second_gt12": parts[1] > 12}) \
    .groupby("provider_code").agg(rows=("first_gt12", "size"), first_gt12=("first_gt12", "sum"), second_gt12=("second_gt12", "sum"))
ev["format"] = np.where(ev.second_gt12 > 0, "%m/%d/%Y", "%d/%m/%Y")
fmt = ev.format.to_dict()
ev

# %%
def parse_dt(s, code):
    s = s.strip()
    if s == "": return pd.NaT
    if re.fullmatch(r"\d{5}", s): return pd.Timestamp("1899-12-30") + pd.Timedelta(days=int(s))
    if re.fullmatch(r"\d{2}/\d{2}/\d{4}", s): return pd.to_datetime(s, format=fmt.get(code, "%d/%m/%Y"))
    for f in ("%Y-%m-%d", "%d-%b-%Y"):
        try: return pd.to_datetime(s, format=f)
        except ValueError: pass
    return pd.NaT
claims["service_date"] = [parse_dt(s, c) for s, c in zip(claims.service_admission_date, claims.provider_code)]
claims["discharge_date"] = [parse_dt(s, c) for s, c in zip(claims.discharge_date, claims.provider_code)]
claims["received_date"] = pd.to_datetime(claims.date_received.str[:10], format="%d/%m/%Y")
log("claims", "US-format dates (mm/dd/yyyy) from one Tier 1 hospital's system", (claims.provider_code.isin([k for k, v in fmt.items() if v == "%m/%d/%Y"])).sum(), "Format inferred per provider")
log("claims", "Excel serial dates (e.g. 46100)", claims_raw["Service/Admission Date"].str.fullmatch(r"\d{5}").sum(), "Converted from 1899-12-30 base")

miss = claims.service_date.isna()
claims["lag_days"] = (claims.received_date - claims.service_date).dt.days
med_lag = claims.groupby(["provider_code", "benefit"]).lag_days.median()
claims.loc[miss, "service_date"] = [r - pd.Timedelta(days=med_lag.get((p, b), 10)) for r, p, b in
                                    zip(claims.loc[miss, "received_date"], claims.loc[miss, "provider_code"], claims.loc[miss, "benefit"])]
claims["service_date_imputed"] = miss
claims["lag_days"] = (claims.received_date - claims.service_date).dt.days
assert claims.lag_days.min() >= 0, "negative lag: date parsing problem"
log("claims", "Missing service/admission date", miss.sum(), "Imputed = received date - provider/benefit median lag; flagged")

# %% [markdown]
# **Length of stay.** A few admissions have discharge dates *before* admission, which are typing errors. I can't know the true
# discharge date, so I set LOS to null for those rows. Their cost stays in, but they drop out of the LOS analysis.

# %%
ip = claims.benefit == "Inpatient"
claims["los_days"] = np.where(ip, (claims.discharge_date - claims.service_date).dt.days, np.nan)
bad_los = ip & ((claims.los_days < 0) | claims.discharge_date.isna())
print("admissions with impossible LOS:", bad_los.sum())
claims.loc[bad_los, "los_days"] = np.nan
claims["los_days"] = claims.los_days.where(claims.los_days != 0, 1)   # same-day = 1 bed-day
log("claims", "Discharge date before admission date", bad_los.sum(), "LOS set to null (cost kept, excluded from LOS analysis)")

# %% [markdown]
# ### 2.5 Pre-authorisation numbers and diagnosis codes
# Every admission should carry a pre-auth number. Some come as `PA-12345` instead of `PA/12345/26`, and a few are blank.
# A blank pre-auth on a paid admission is a **claims-control finding**, so I flag it and don't drop it.

# %%
claims["preauth_no"] = claims.preauth_no.str.extract(r"(\d{5})", expand=False).radd("PA/").add("/26")
claims["missing_preauth"] = ip & claims.preauth_no.isna()
log("claims", "Pre-auth number format drift (PA-12345 vs PA/12345/26)", claims_raw["Preauth No"].str.startswith("PA-").sum(), "Standardised to PA/#####/26")
log("claims", "Admissions paid without a pre-auth number", claims.missing_preauth.sum(), "Flagged as control gap")

claims["dx_code"] = claims.icd10.str.upper().str.strip().str[:3].replace("", "UNKNOWN")
log("claims", "ICD-10 casing / sub-codes (j06, I10.9)", claims_raw.ICD10.str.contains(r"[a-z]|\.", regex=True).sum(), "Upper-cased, 3-char category")
log("claims", "Missing diagnosis", (claims.dx_code == "UNKNOWN").sum(), "Labelled UNKNOWN; cost kept")
dx_names = {"J06": "Upper respiratory infection", "B54": "Malaria", "A09": "Gastroenteritis", "J02": "Pharyngitis",
            "N39": "Urinary tract infection", "K29": "Gastritis", "M54": "Back pain", "L30": "Dermatitis", "Z00": "General check-up",
            "I10": "Hypertension", "E11": "Type 2 diabetes", "J20": "Acute bronchitis", "R50": "Fever, unspecified",
            "J18": "Pneumonia", "A01": "Typhoid", "K35": "Appendicitis", "S82": "Lower leg fracture", "N20": "Kidney stones",
            "K80": "Gallstones", "L03": "Cellulitis", "K02": "Dental caries", "K05": "Gum disease", "K08": "Other dental",
            "H52": "Refractive error", "H10": "Conjunctivitis", "UNKNOWN": "Unknown"}
claims["dx_description"] = claims.dx_code.map(dx_names)
assert claims.dx_description.notna().all()

# %% [markdown]
# ## 3. Members

# %%
n0 = len(members); members = members.drop_duplicates()
log("members", "Duplicated member rows", n0 - len(members), "Dropped"); assert members.member_number.is_unique
cat_map = {"a": "A", "cat a": "A", "category a": "A", "management": "A", "b": "B", "cat b": "B", "category b": "B",
           "middle mgt": "B", "c": "C", "cat c": "C", "category c": "C", "unionisable": "C", "unionisable staff": "C"}
members["category"] = members.benefit_category.str.strip().str.lower().map(cat_map)
assert members.category.notna().all()
log("members", f"Benefit category in {members_raw['Benefit Category'].nunique()} labels (Cat C, UNIONISABLE, Category C...)", (~members.benefit_category.isin(["A", "B", "C"])).sum(), "Mapped to A / B / C")
members["gender"] = members.gender.str.strip().str[0].str.upper()
members["relationship"] = members.relationship.str.title()
members["county"] = members.county.str.replace("County", "", case=False).str.strip().str.title()
def parse_dob(s):
    for f in ("%Y-%m-%d", "%d/%m/%Y", "%d-%b-%y"):
        try:
            d = pd.to_datetime(s, format=f)
            return d - pd.DateOffset(years=100) if (f == "%d-%b-%y" and d > pd.Timestamp("2026-12-31")) else d
        except ValueError: pass
    return pd.NaT
members["dob"] = members.date_of_birth.map(parse_dob)
ph = members.dob == pd.Timestamp("1900-01-01"); members.loc[ph, "dob"] = pd.NaT
log("members", "DOB in 3 formats incl. 2-digit years; placeholder 1900-01-01", ph.sum(), "Explicit formats with century pivot; placeholder set to null")
members["cover_start"] = pd.to_datetime(members.cover_start, format="%d/%m/%Y")
members["cover_end"] = pd.to_datetime(members.cover_end.replace("", np.nan), format="%d/%m/%Y")
members["age"] = ((pd.Timestamp("2026-06-30") - members.dob).dt.days / 365.25).round(0)
members["age_band"] = pd.cut(members.age, [-1, 5, 17, 29, 39, 49, 59, 120], labels=["0-5", "6-17", "18-29", "30-39", "40-49", "50-59", "60+"]).astype(str).replace("nan", "Unknown")
# exposure: life-years on cover within Jan-Oct 2026
s = members.cover_start.clip(lower=pd.Timestamp("2026-01-01"))
e = members.cover_end.fillna(pd.Timestamp("2026-10-31")).clip(upper=pd.Timestamp("2026-10-31"))
members["life_years"] = (((e - s).dt.days + 1).clip(lower=0) / 365.25).round(4)
members = members.rename(columns={"member_number": "member_no"})[["member_no", "family_no", "relationship", "gender", "dob", "age",
                                                                   "age_band", "category", "county", "cover_start", "cover_end", "life_years"]]
m = claims.merge(members[["member_no", "cover_start", "cover_end"]], on="member_no", how="left", indicator=True)
assert (m._merge == "both").all(), "claims with unknown member"
claims["outside_cover"] = ((m.service_date < m.cover_start) | (m.cover_end.notna() & (m.service_date > m.cover_end))).values
log("claims", "Service date outside member cover period", claims.outside_cover.sum(), "Kept and flagged (recovery opportunity)")

# %% [markdown]
# ## 4. Providers & benefit schedule

# %%
providers["tier"] = providers.tier.str.title()
log("providers", "Tier casing ('TIER 1', 'tier 2')", 2, "Title-cased")
sched = schedule.rename(columns=snake).rename(columns={"category": "category", "annual_premium_per_life_kes": "premium_per_life_pa"})
sched

# %% [markdown]
# ## 5. Completeness check and final table
# Services run to the end of October, and the extract is 10 December. How complete is October?

# %%
print(claims.groupby("benefit").lag_days.quantile([0.5, 0.9, 0.99]).unstack().round(0))
print("share of claims received within 40 days:", (claims.lag_days <= 40).mean().round(3))

# %% [markdown]
# About 98% of claims arrive within 40 days, and October has 40+ days of run-off, so I treat Jan–Oct as complete for
# this purpose and note it as a small understatement. For pricing, these 10 months are **annualised** using
# life-years of exposure, not multiplied by 12/10, because members joined and left mid-year.

# %%
claims = claims[(claims.service_date >= "2026-01-01") & (claims.service_date <= "2026-10-31")]
fact = claims[["claim_no", "member_no", "provider_code", "service_date", "discharge_date", "received_date", "lag_days", "benefit",
               "dx_code", "dx_description", "admission_type", "referring_facility", "preauth_no", "missing_preauth", "los_days",
               "amount_billed", "amount_approved", "status", "decline_reason", "is_reversal", "service_date_imputed", "outside_cover"]].copy()
fact["service_month"] = fact.service_date.dt.strftime("%Y-%m")
fact["admit_weekday"] = np.where(fact.benefit == "Inpatient", fact.service_date.dt.day_name(), None)
for c in ["service_date", "discharge_date", "received_date"]:
    fact[c] = fact[c].dt.strftime("%Y-%m-%d")
issues_df = pd.DataFrame(issues); issues_df.to_csv(CLEAN + "data_issues_log.csv", index=False); display(issues_df)

# %%
mem_out = members.copy()
for c in ["dob", "cover_start", "cover_end"]: mem_out[c] = mem_out[c].dt.strftime("%Y-%m-%d")
con = sqlite3.connect(CLEAN + "scheme.db")
for name, d in [("claims", fact), ("members", mem_out), ("providers", providers), ("benefit_schedule", sched)]:
    d.to_sql(name, con, if_exists="replace", index=False); d.to_csv(CLEAN + f"{name}_clean.csv", index=False)
con.close()
print(f"{len(claims_raw):,} raw rows -> {len(fact):,} clean claim lines | {len(members):,} lives | "
      f"{members.life_years.sum():,.0f} life-years of exposure")
