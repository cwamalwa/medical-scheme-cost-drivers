"""
Synthetic data generator - Medical Scheme Cost Drivers & Renewal (Kenya-style corporate scheme)

Scheme: "Savanna Logistics Ltd" staff medical scheme, underwritten by "Jamii Assurance" (both fictional).
Policy year 1 Jan - 31 Dec 2026; data covers services Jan - Oct 2026, extracted 10 Dec 2026, renewal 1 Jan 2027.
No maternity benefit. All provider, employer and member names are fictional.

Benefit categories (cadres) - 2026 design is an OPEN PANEL:
  Category A - Management | Category B - Middle management | Category C - Unionisable staff
  All categories may use Tier 1, 2 and 3 providers for OP and IP; no referral is required for admission.
  Categories differ only in limits and premium. Every admission carries a pre-authorisation number.

Unit costs (KES) designed to mirror the Kenyan market:
  OP per visit: Tier 1 ~5,500-9,000 | Tier 2 ~2,500-3,000 | Tier 3 ~1,200-2,200
  IP per day: Tier 1 ~38k | Tier 2 ~16k | Tier 3 ~9k, plus procedure fees for surgical cases
  Dental & optical at standalone clinics and at hospital dental/eye units (hospital units cost more)
Utilisation benchmarks the scheme is judged against (per life per year): OP 3.0, IP 10%, dental 26%, optical 26%.

Business patterns deliberately planted:
  1. TIER 1 OUTPATIENT USE BY LOWER CADRE: about a third of Category C outpatient visits happen at Tier 1
     hospitals at 2-3x the cost of Tier 2, and the share grows over the year.
  2. AVOIDABLE ADMISSIONS: direct (non-referred) Tier 1 admissions for minor diagnoses (malaria, URTI,
     gastroenteritis, bronchitis, fever), 1-3 day and weekend stays, approved at pre-auth. They are concentrated
     in families who have exhausted their OP limit (OP->IP conversion). Two Tier 1 hospitals also stretch length of stay.
Real-world mess is injected on top (see bottom of file).
"""
import numpy as np
import pandas as pd
from pathlib import Path

rng = np.random.default_rng(7)
OUT = Path(__file__).resolve().parents[1] / "data" / "raw"
OUT.mkdir(parents=True, exist_ok=True)
MONTHS = pd.period_range("2026-01", "2026-10", freq="M")
EXTRACT = pd.Timestamp("2026-12-10")

# --------------------------------------------------------------------------- providers
P = [  # code, name, tier, type, county, date format of billing system
    ("PRV101", "Riverside Premier Hospital", "Tier 1", "Hospital", "Nairobi", "%Y-%m-%d"),
    ("PRV102", "Westlands Medical Centre", "Tier 1", "Hospital", "Nairobi", "%m/%d/%Y"),   # US format
    ("PRV103", "Upperhill Specialist Hospital", "Tier 1", "Hospital", "Nairobi", "%d/%m/%Y"),
    ("PRV104", "Nyali Coast Hospital", "Tier 1", "Hospital", "Mombasa", "%d/%m/%Y"),
    ("PRV201", "Thika Road Hospital", "Tier 2", "Hospital", "Kiambu", "%d/%m/%Y"),
    ("PRV202", "Eastlands Mission Hospital", "Tier 2", "Hospital", "Nairobi", "%Y-%m-%d"),
    ("PRV203", "Kiambu Road Hospital", "Tier 2", "Hospital", "Nairobi", "%d/%m/%Y"),
    ("PRV204", "Rift Valley Hospital", "Tier 2", "Hospital", "Nakuru", "%Y-%m-%d"),
    ("PRV205", "Coastline Hospital", "Tier 2", "Hospital", "Mombasa", "%d-%b-%Y"),
    ("PRV206", "Lakeview Medical Centre", "Tier 2", "Hospital", "Kisumu", "%Y-%m-%d"),
    ("PRV301", "Jamhuri Health Clinic", "Tier 3", "Clinic", "Nairobi", "%Y-%m-%d"),
    ("PRV302", "Githurai Medical Centre", "Tier 3", "Clinic", "Nairobi", "%d/%m/%Y"),
    ("PRV303", "Ruiru Community Clinic", "Tier 3", "Clinic", "Kiambu", "%d/%m/%Y"),
    ("PRV304", "Likoni Family Clinic", "Tier 3", "Clinic", "Mombasa", "%Y-%m-%d"),
    ("PRV305", "Kondele Medical Clinic", "Tier 3", "Clinic", "Kisumu", "%d/%m/%Y"),
    ("PRV306", "Lanet Health Centre", "Tier 3", "Clinic", "Nakuru", "%Y-%m-%d"),
    ("PRV401", "Bright Smile Dental Clinic", "Standalone", "Dental", "Nairobi", "%Y-%m-%d"),
    ("PRV402", "Pearl Dental Centre", "Standalone", "Dental", "Mombasa", "%d/%m/%Y"),
    ("PRV501", "ClearView Opticians", "Standalone", "Optical", "Nairobi", "%Y-%m-%d"),
    ("PRV502", "Sharp Eye Opticians", "Standalone", "Optical", "Kisumu", "%d/%m/%Y"),
]
prov = pd.DataFrame(P, columns=["code", "name", "tier", "type", "county", "fmt"]).set_index("code")
T1 = ["PRV101", "PRV102", "PRV103", "PRV104"]
T2 = ["PRV201", "PRV202", "PRV203", "PRV204", "PRV205", "PRV206"]
T3 = ["PRV301", "PRV302", "PRV303", "PRV304", "PRV305", "PRV306"]
local = {"Nairobi": (["PRV101", "PRV102", "PRV103"], ["PRV202", "PRV203", "PRV201"], ["PRV301", "PRV302"]),
         "Kiambu": (["PRV101", "PRV103"], ["PRV201", "PRV203"], ["PRV303", "PRV302"]),
         "Mombasa": (["PRV104"], ["PRV205"], ["PRV304"]),
         "Kisumu": (["PRV101"], ["PRV206"], ["PRV305"]),
         "Nakuru": (["PRV101"], ["PRV204"], ["PRV306"])}
LOS_INFLATORS = {"PRV101", "PRV102"}

# --------------------------------------------------------------------------- members
# op_t / ip_t1 describe observed provider choice under the open panel (not entitlements)
cat_info = {"A": dict(name="Management", op_limit=200000, dent=30000, opt=30000, premium=52000,
                      op_t=[0.62, 0.30, 0.08], ip_t1=0.70, op_rate=3.1),
            "B": dict(name="Middle management", op_limit=100000, dent=20000, opt=20000, premium=42000,
                      op_t=[0.45, 0.40, 0.15], ip_t1=0.50, op_rate=3.3),
            "C": dict(name="Unionisable staff", op_limit=60000, dent=15000, opt=15000, premium=30000,
                      op_t=[0.34, 0.46, 0.20], ip_t1=0.33, op_rate=3.6)}
counties = ["Nairobi", "Kiambu", "Mombasa", "Kisumu", "Nakuru"]
rows = []
for f in range(1650):
    cat = rng.choice(["A", "B", "C"], p=[0.08, 0.27, 0.65])
    county = rng.choice(counties, p=[0.52, 0.18, 0.14, 0.08, 0.08])
    join = pd.Timestamp("2026-01-01") if rng.random() < 0.9 else pd.Timestamp("2026-01-01") + pd.Timedelta(days=int(rng.integers(20, 250)))
    exit_ = pd.NaT if rng.random() > 0.05 else join + pd.Timedelta(days=int(rng.integers(60, 280)))
    fam = f"SLL{f+1:05d}"
    pg = rng.choice(["M", "F"], p=[0.6, 0.4])
    pdob = pd.Timestamp("2026-01-01") - pd.Timedelta(days=int(np.clip(rng.normal(38 if cat == "C" else 43, 8), 21, 62) * 365.25))
    rows.append((fam, f"{fam}-00", "Principal", pg, pdob, cat, county, join, exit_))
    if rng.random() < 0.7:
        rows.append((fam, f"{fam}-01", "Spouse", "F" if pg == "M" else "M", pdob + pd.Timedelta(days=int(rng.normal(700, 1200))), cat, county, join, exit_))
    for k in range(min(rng.poisson(1.6), 5)):
        rows.append((fam, f"{fam}-{k+2:02d}", "Child", rng.choice(["M", "F"]),
                     pd.Timestamp("2026-01-01") - pd.Timedelta(days=int(rng.uniform(0.3, 21) * 365.25)), cat, county, join, exit_))
mem = pd.DataFrame(rows, columns=["family", "member", "rel", "gender", "dob", "cat", "county", "join", "exit"])
mem["age"] = (pd.Timestamp("2026-06-30") - mem.dob).dt.days / 365.25

# --------------------------------------------------------------------------- claims simulation
claims = []
def add(**k): claims.append(k)
op_dx = (["J06", "B54", "A09", "J02", "N39", "K29", "M54", "L30", "Z00", "I10", "E11", "J20"],
         [0.20, 0.10, 0.10, 0.09, 0.08, 0.08, 0.08, 0.05, 0.06, 0.07, 0.04, 0.05])
ip_dx = {"J18": (4, 0), "A01": (4, 0), "K35": (3, 1), "S82": (5, 1), "N20": (3, 0), "K80": (4, 1),
         "I10": (3, 0), "E11": (4, 0), "L03": (4, 0)}  # benchmark LOS, surgical flag
ip_dx_p = [0.18, 0.14, 0.10, 0.10, 0.10, 0.08, 0.12, 0.10, 0.08]
minor_dx = ["B54", "J06", "A09", "J20", "R50"]
op_cost = {"Tier 1": 6900, "Tier 2": 2750, "Tier 3": 1650}
day_rate = {"Tier 1": 38000, "Tier 2": 16000, "Tier 3": 9000}
proc = {"Tier 1": 200000, "Tier 2": 95000, "Tier 3": 70000}

def pick(lst): return lst[int(rng.integers(len(lst)))]
def rand_day(m):
    s = m.start_time; return s + pd.Timedelta(days=int(rng.integers(0, m.days_in_month)))
def weekend_day(m):
    while True:
        d = rand_day(m)
        if d.dayofweek in (4, 5): return d  # Fri / Sat admissions

def admit(member, cat, county, m, dx, avoidable):
    ci = cat_info[cat]
    t1s, t2s, t3s = local[county]
    if avoidable:
        pc = pick(["PRV101", "PRV102"]) if (county in ("Nairobi", "Kiambu") and rng.random() < 0.8) else pick(t1s + t2s[:1])
        d = weekend_day(m) if rng.random() < 0.6 else rand_day(m)
        los = int(rng.choice([1, 2, 3], p=[0.35, 0.45, 0.20]))
        atype = "Direct"
    else:
        tier1 = rng.random() < ci["ip_t1"]
        pc = pick(t1s) if tier1 else (pick(t2s) if rng.random() < 0.85 else pick(t3s))
        d = rand_day(m)
        bench, _ = ip_dx[dx]
        los = max(1, int(round(rng.normal(bench, 1))))
        if pc in LOS_INFLATORS and rng.random() < 0.55:
            los += int(rng.integers(2, 5))
        r = rng.random()
        atype = "Emergency" if r < 0.30 else ("Referral" if r < (0.30 + (0.15 if tier1 else 0.35)) else "Direct")
    tier = prov.loc[pc, "tier"]
    surg = (not avoidable) and ip_dx[dx][1] == 1
    cost = day_rate[tier] * los * rng.uniform(0.85, 1.2) + (proc[tier] * rng.uniform(0.8, 1.25) if surg else 0) \
        + rng.uniform(8000, 25000) * (1.6 if tier == "Tier 1" else 1)
    ref_from = pick(t2s + t3s) if atype == "Referral" else None
    add(member=member, provider=pc, date=d, discharge=d + pd.Timedelta(days=los), benefit="Inpatient", dx=dx,
        amount=round(cost, -1), adm_type=atype, ref_from=ref_from, preauth=True)

for fam, fm in mem.groupby("family"):
    cat = fm.cat.iloc[0]; ci = cat_info[cat]; county = fm.county.iloc[0]
    t1s, t2s, t3s = local[county]
    op_used = 0.0
    dent_used = {m: 0.0 for m in fm.member}; opt_used = {m: 0.0 for m in fm.member}
    for i, m in enumerate(MONTHS):
        t = i / (len(MONTHS) - 1)
        active = fm[(fm["join"] <= m.end_time) & (fm["exit"].isna() | (fm["exit"] >= m.start_time))]
        for r in active.itertuples():
            child = 1.35 if r.age < 6 else 1.0
            # ---------- outpatient
            for _ in range(rng.poisson(ci["op_rate"] / 12 * child)):
                exhausted = op_used >= ci["op_limit"]
                if exhausted:
                    # OP limit used up: some cases get converted into admissions, the rest are declined
                    if rng.random() < 0.15:
                        admit(r.member, cat, county, m, pick(minor_dx), avoidable=True)
                    else:
                        add(member=r.member, provider=pick(t2s + t1s), date=rand_day(m), discharge=None, benefit="Outpatient",
                            dx=rng.choice(op_dx[0], p=op_dx[1]), amount=round(rng.lognormal(np.log(4000), 0.4), -1),
                            adm_type=None, ref_from=None, preauth=False, declined="Benefit limit exhausted")
                    continue
                p_t1 = ci["op_t"][0] + (0.10 * t if cat == "C" else 0)  # Category C drift to Tier 1 grows over the year
                w = np.array([p_t1, ci["op_t"][1], ci["op_t"][2]]); w = w / w.sum()
                tier = rng.choice(["Tier 1", "Tier 2", "Tier 3"], p=w)
                pc = pick({"Tier 1": t1s, "Tier 2": t2s, "Tier 3": t3s}[tier])
                dx = rng.choice(op_dx[0], p=op_dx[1])
                amt = rng.lognormal(np.log(op_cost[tier]), 0.28)
                op_used += amt
                add(member=r.member, provider=pc, date=rand_day(m), discharge=None, benefit="Outpatient", dx=dx,
                    amount=round(amt, -1), adm_type=None, ref_from=None, preauth=False)
            # ---------- inpatient: necessary admissions (about benchmark rate)
            if rng.random() < 0.095 / 12 * (1.4 if r.age > 50 else 1) * (1.2 if r.age < 5 else 1):
                admit(r.member, cat, county, m, rng.choice(list(ip_dx), p=ip_dx_p), avoidable=False)
            # ---------- inpatient: avoidable admissions independent of limits (direct Tier 1, minor dx)
            if rng.random() < {"A": 0.018, "B": 0.020, "C": 0.022}[cat] / 12:
                admit(r.member, cat, county, m, pick(minor_dx), avoidable=True)
            # ---------- dental (about 15% a year) and optical (about 11% a year), standalone or hospital units
            if r.age > 3 and rng.random() < 0.29 / 12:
                standalone = rng.random() < 0.6
                pc = pick(["PRV401", "PRV402"]) if standalone else pick(t1s + t2s)
                base = 5500 if standalone else (9500 if prov.loc[pc, "tier"] == "Tier 1" else 5000)
                amt = min(rng.lognormal(np.log(base), 0.45), ci["dent"] - dent_used[r.member])
                if amt > 300:
                    dent_used[r.member] += amt
                    add(member=r.member, provider=pc, date=rand_day(m), discharge=None, benefit="Dental",
                        dx=rng.choice(["K02", "K05", "K08"]), amount=round(amt, -1), adm_type=None, ref_from=None, preauth=False)
            if r.age > 6 and rng.random() < 0.30 / 12:
                standalone = rng.random() < 0.65
                pc = pick(["PRV501", "PRV502"]) if standalone else pick(t1s + t2s)
                base = 13000 if standalone else (17000 if prov.loc[pc, "tier"] == "Tier 1" else 12000)
                amt = min(rng.lognormal(np.log(base), 0.3), ci["opt"] - opt_used[r.member])
                if amt > 300:
                    opt_used[r.member] += amt
                    add(member=r.member, provider=pc, date=rand_day(m), discharge=None, benefit="Optical",
                        dx=rng.choice(["H52", "H52", "H10"]), amount=round(amt, -1), adm_type=None, ref_from=None, preauth=False)

cl = pd.DataFrame(claims)
cl["declined"] = cl.get("declined").fillna("") if "declined" in cl else ""
cl = cl.sample(frac=1, random_state=1).reset_index(drop=True)
cl["status"] = np.where(cl.declined != "", "Rejected", np.where(rng.random(len(cl)) < 0.03, "Rejected", "Approved"))
cl.loc[(cl.status == "Rejected") & (cl.declined == ""), "declined"] = rng.choice(["Duplicate claim", "Invalid documents", "Not covered"], ((cl.status == "Rejected") & (cl.declined == "")).sum())
cl["approved"] = np.where(cl.status == "Approved", (cl.amount * rng.uniform(0.93, 1.0, len(cl))).round(-1), 0)
lag = rng.lognormal(np.log(10), 0.6, len(cl)) * np.where(cl.benefit == "Inpatient", 2.0, 1.0)
cl["received"] = cl.date + pd.to_timedelta(lag.astype(int), unit="D")
cl = cl[cl.received <= EXTRACT].reset_index(drop=True)
cl.insert(0, "claim_id", [f"JA26-{200000+i}" for i in range(len(cl))])
pa_ids = iter(range(50000, 99999))
cl["preauth_no"] = [f"PA/{next(pa_ids)}/26" if (b == "Inpatient") else "" for b in cl.benefit]

# --------------------------------------------------------------------------- quick truth check
ex = mem.copy()
ex["s"] = ex["join"].clip(lower=pd.Timestamp("2026-01-01")); ex["e"] = ex["exit"].fillna(pd.Timestamp("2026-10-31")).clip(upper=pd.Timestamp("2026-10-31"))
ex["yrs"] = ((ex.e - ex.s).dt.days + 1).clip(lower=0) / 365.25
yrs = ex.groupby("cat").yrs.sum()
c = cl[cl.status == "Approved"].merge(mem[["member", "cat"]], on="member")
prem = pd.Series({k: v["premium"] for k, v in cat_info.items()}) * yrs
print("lives", len(mem), "claims", len(cl))
print("LR by cat %:", (100 * c.groupby("cat").approved.sum() / prem).round(1).to_dict(), "| total",
      round(100 * c.approved.sum() / prem.sum(), 1))
u = c.groupby(["cat", "benefit"]).size().unstack().div(yrs, axis=0).round(3); print(u)
print("IP by type:", c[c.benefit == "Inpatient"].adm_type.value_counts().to_dict())

# =========================================================================== MESS
def fmt_date(d, code):
    r = rng.random()
    if r < 0.025: return str((d - pd.Timestamp("1899-12-30")).days)
    return d.strftime(prov.loc[code, "fmt"])

variants = {"Riverside Premier Hospital": ["RIVERSIDE PREMIER HOSP", "Riverside Premier Hosp.", "riverside premier hospital "],
            "Westlands Medical Centre": ["Westlands Medical Center", "WESTLANDS MED. CENTRE"],
            "Upperhill Specialist Hospital": ["Upper Hill Specialist Hospital", "UPPERHILL SPECIALIST"],
            "Thika Road Hospital": ["Thika Rd Hospital", "THIKA ROAD HOSP"],
            "Eastlands Mission Hospital": ["Eastlands Mission Hosp", "EASTLANDS MISSION HOSPITAL"],
            "Nyali Coast Hospital": ["Nyali Coast Hosp - Msa", "NYALI COAST HOSPITAL"],
            "Bright Smile Dental Clinic": ["Brightsmile Dental", "BRIGHT SMILE DENTAL CLINIC"],
            "ClearView Opticians": ["Clear View Opticians", "CLEARVIEW OPTICIANS LTD"]}
def messy_name(code):
    n = prov.loc[code, "name"]
    return pick(variants[n]) if n in variants and rng.random() < 0.35 else n

raw = pd.DataFrame()
raw["Claim No"] = cl.claim_id
mn = cl.member.copy()
r = rng.random(len(mn))
raw["Member No."] = np.where(r < 0.06, mn.str.replace("-", "", regex=False).str.lower(), np.where(r < 0.09, mn.str.replace("-", " ", regex=False), mn))
raw["Provider Name"] = [messy_name(x) for x in cl.provider]
raw["Service/Admission Date"] = [fmt_date(d, p) if rng.random() > 0.015 else "" for d, p in zip(cl.date, cl.provider)]
raw["DischargeDate"] = [fmt_date(d, p) if pd.notna(d) else "" for d, p in zip(cl.discharge, cl.provider)]
bad_dis = rng.choice(np.where(cl.benefit == "Inpatient")[0], 12, replace=False)  # discharge typed before admission
for j in bad_dis:
    raw.loc[j, "DischargeDate"] = (cl.date.iloc[j] - pd.Timedelta(days=int(rng.integers(1, 4)))).strftime(prov.loc[cl.provider.iloc[j], "fmt"])
raw["Date Received"] = [d.strftime("%d/%m/%Y %H:%M") for d in cl.received + pd.to_timedelta(rng.integers(28800, 61200, len(cl)), unit="s")]
bvar = {"Outpatient": ["Outpatient", "OP", "OUT-PATIENT", "Out Patient"], "Inpatient": ["Inpatient", "IP", "IN-PATIENT"],
        "Dental": ["Dental", "DENTAL"], "Optical": ["Optical", "OPTICAL", "Optics"]}
raw["Benefit"] = [b if rng.random() < 0.6 else pick(bvar[b]) for b in cl.benefit]
dx = cl.dx.astype(object).copy(); r = rng.random(len(dx))
raw["ICD10"] = np.where(r < 0.035, "", np.where(r < 0.09, dx.str.lower(), np.where(r < 0.14, dx + ".9", dx)))
raw["Admission Type"] = [("" if pd.isna(a) or a is None else (a if rng.random() < 0.75 else a.upper())) for a in cl.adm_type]
raw["Referring Facility"] = [prov.loc[x, "name"] if isinstance(x, str) else "" for x in cl.ref_from]
pa = cl.preauth_no.copy()
pa_idx = np.where(cl.benefit == "Inpatient")[0]
for j in rng.choice(pa_idx, 30, replace=False): pa.iloc[j] = ""                         # missing pre-auth on admissions
for j in rng.choice(pa_idx, 60, replace=False): pa.iloc[j] = pa.iloc[j].replace("PA/", "PA-").replace("/26", "")  # format drift
raw["Preauth No"] = pa
def amt_txt(a):
    r = rng.random()
    return f"KES {a:,.0f}" if r < 0.25 else (f"{a:,.2f}" if r < 0.35 else (f"Ksh{int(a)}" if r < 0.4 else str(int(a))))
raw["Amount Billed"] = [amt_txt(a) for a in cl.amount]
for j in rng.choice(len(raw), 6, replace=False): raw.loc[j, "Amount Billed"] = str(int(cl.amount.iloc[j]) * 100)
raw["Amount Approved"] = cl.approved
svar = {"Approved": ["Approved", "APPROVED", "Paid", "approved"], "Rejected": ["Rejected", "Declined", "REJECTED"]}
raw["Claim Status"] = [s if rng.random() < 0.7 else pick(svar[s]) for s in cl.status]
raw["Decline Reason"] = cl.declined
# reversals, double-loaded batch and resubmissions
rev = raw[raw["Claim Status"].str.lower().isin(["approved", "paid"])].sample(35, random_state=3).copy()
rev["Claim No"] = rev["Claim No"] + "-R"; rev["Amount Approved"] = -rev["Amount Approved"]
dups = raw.sample(frac=0.015, random_state=7)
resub = raw[raw.Benefit.str.upper().str.startswith("O")].sample(frac=0.006, random_state=8).copy()
resub["Claim No"] = resub["Claim No"].str.replace("JA26-", "JA26-9", regex=False)
raw = pd.concat([raw, rev, dups, resub]).sample(frac=1, random_state=11).reset_index(drop=True)
raw.to_csv(OUT / "claims_jan_oct_2026.csv", index=False)

catvar = {"A": ["A", "Cat A", "MANAGEMENT", "Category A"], "B": ["B", "Cat B", "Middle Mgt", "Category B"],
          "C": ["C", "Cat C", "UNIONISABLE", "Category C", "Unionisable Staff"]}
mr = pd.DataFrame({"Family No": mem.family, "Member Number": mem.member, "Relationship": [x if rng.random() < 0.85 else x.upper() for x in mem.rel],
                   "Gender": [g if rng.random() < 0.75 else pick({"M": ["Male", "m"], "F": ["Female", "f"]}[g]) for g in mem.gender],
                   "Date of Birth": [d.strftime(str(rng.choice(["%Y-%m-%d", "%d/%m/%Y", "%d-%b-%y"]))) for d in mem.dob],
                   "Benefit Category": [pick(catvar[c]) for c in mem.cat],
                   "County": [c if rng.random() < 0.85 else pick([c.upper(), c.lower(), c + " County"]) for c in mem.county],
                   "Cover Start": mem["join"].dt.strftime("%d/%m/%Y"), "Cover End": mem["exit"].dt.strftime("%d/%m/%Y")})
for j in rng.choice(len(mr), 10, replace=False): mr.loc[j, "Date of Birth"] = "1900-01-01"
mr = pd.concat([mr, mr.sample(25, random_state=5)]).reset_index(drop=True)
mr.to_csv(OUT / "membership_register.csv", index=False)

pr = prov.reset_index()[["code", "name", "tier", "type", "county"]].rename(columns={"code": "Provider Code", "name": "Provider Name",
                                                                                 "tier": "Tier", "type": "Facility Type", "county": "County"})
pr.loc[[1, 8], "Tier"] = ["TIER 1", "tier 2"]
pr.to_csv(OUT / "provider_master.csv", index=False)

bs = pd.DataFrame([
    ("A", "Management", "Open (Tier 1, Tier 2, Tier 3)", "Open (Tier 1, Tier 2, Tier 3)", 200000, 2000000, 30000, 30000, 52000),
    ("B", "Middle management", "Open (Tier 1, Tier 2, Tier 3)", "Open (Tier 1, Tier 2, Tier 3)", 100000, 1000000, 20000, 20000, 42000),
    ("C", "Unionisable staff", "Open (Tier 1, Tier 2, Tier 3)", "Open (Tier 1, Tier 2, Tier 3)", 60000, 500000, 15000, 15000, 30000)],
    columns=["Category", "Cadre", "OP Panel", "IP Panel", "OP Limit per Family (KES)", "IP Limit per Family (KES)",
             "Dental Limit per Person (KES)", "Optical Limit per Person (KES)", "Annual Premium per Life (KES)"])
bs.to_csv(OUT / "benefit_schedule_2026.csv", index=False)
print("raw claims rows:", len(raw))
