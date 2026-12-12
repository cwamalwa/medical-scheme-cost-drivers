# %% [markdown]
# # 02 · Cost Drivers & Renewal: Savanna Logistics Staff Medical Scheme
#
# **Business question (insurer's portfolio manager):**
# > *"The scheme renews on 1 Jan 2027 and is running well above our 75% incurred loss-ratio target. Find the cost
# > drivers, propose design changes that address them, and tell me what premium change is still needed."*
#
# **Current design (2026):** an **open panel**. All three staff categories can use Tier 1, 2 and 3 providers for outpatient
# and inpatient care, with no referral requirement. Categories differ only in limits and premium.
#
# **Approach: drivers first, loading last.**
# 1. Who is unprofitable? Cost per life vs premium per life by category
# 2. Utilisation and unit cost vs benchmark
# 3. **Problem 1:** Category C (unionisable staff) outpatient care at Tier 1 hospitals
# 4. **Problem 2:** avoidable and non-referred Tier 1 admissions, and length of stay
# 5. Propose design changes for 2027, measure their impact at the current premium, then add a loading only if still needed
#
# **Assumptions:** target incurred LR 75% (admin about 15% leaves a 10% margin) · medical trend 10% p.a. ·
# benchmarks (annualised claims per life): OP 3.0 visits (300%), IP 0.10 admissions (10%), dental 0.26 (26%), optical 0.26 (26%).

# %%
import sqlite3
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick

pd.set_option("display.width", 170); pd.set_option("display.max_columns", 25)
con = sqlite3.connect("../data/clean/scheme.db")
q = lambda f: pd.read_sql(open(f"../sql/{f}").read(), con)
BLUE, ORANGE, AQUA, GREY, INK, INK2, RED = "#257de0", "#f47230", "#00b894", "#b5b5b5", "#191919", "#666666", "#ec4647"
plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 150, "font.size": 10, "axes.edgecolor": "#cccccc",
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#eeeeee",
                     "axes.axisbelow": True, "text.color": INK, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.titleweight": "bold", "axes.titlesize": 12, "axes.titlelocation": "left"})
def save(fig, name):
    fig.tight_layout(); fig.savefig(f"../images/{name}.png", bbox_inches="tight"); plt.show()
TARGET, TREND, LOADING = 0.75, 0.10, 0.25
CAT = {"A": "A · Management", "B": "B · Middle mgmt", "C": "C · Unionisable"}

# %% [markdown]
# ## 1. Who is unprofitable? (`01_scheme_performance_by_category.sql`)

# %%
perf = q("01_scheme_performance_by_category.sql"); perf

# %%
p3 = perf[perf.category != "All"].reset_index(drop=True)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.7))
x = np.arange(3); w = 0.36
a1.bar(x - w / 2, p3.premium_per_life_pa / 1000, w, color=GREY, label="Premium per life")
a1.bar(x + w / 2, p3.cost_per_life_pa / 1000, w, color=[BLUE, BLUE, ORANGE], label="Claims cost per life")
for i, r in p3.iterrows():
    a1.text(i - w / 2, r.premium_per_life_pa / 1000 + 0.8, f"{r.premium_per_life_pa/1000:.0f}k", ha="center", fontsize=9)
    a1.text(i + w / 2, r.cost_per_life_pa / 1000 + 0.8, f"{r.cost_per_life_pa/1000:.1f}k", ha="center", fontsize=9)
a1.set_xticks(x, [CAT[c] for c in p3.category]); a1.set_ylabel("KES '000 per life per year"); a1.legend(frameon=False, loc="upper right")
a1.set_title("Category C costs more per life than middle management,\nbut pays the lowest premium")
a2.bar(x, p3.loss_ratio_pct, 0.55, color=[BLUE, BLUE, ORANGE])
for i, v in enumerate(p3.loss_ratio_pct): a2.text(i, v - 9, f"{v:.0f}%", ha="center", fontweight="bold", color="white")
a2.axhline(75, color=INK2, ls="--", lw=1); a2.text(2.32, 76, "target\n75%", ha="left", va="bottom", fontsize=9, color=INK2); a2.set_xlim(-0.5, 2.8)
a2.set_xticks(x, [CAT[c] for c in p3.category]); a2.yaxis.set_major_formatter(mtick.PercentFormatter()); a2.set_ylim(0, 145)
a2.set_title(f"Scheme LR {perf.loss_ratio_pct.iloc[-1]:.0f}%: Category C at {p3.loss_ratio_pct.iloc[2]:.0f}%\nis the problem")
save(fig, "01_cost_vs_premium_by_category")

# %% [markdown]
# **Read-out:** the scheme runs at 107% against a 75% target, and Category C (two-thirds of lives) is at 124%.
# The striking thing is that **a unionisable employee costs more per life than a middle manager** (KES 37.2k vs 36.0k a year),
# while paying the lowest premium (KES 30k). Under the open panel, unionisable staff can use the same expensive hospitals as
# management. Categories A and B are also above target, but by much less. Next: utilisation vs benchmark.
#
# ## 2. Utilisation and unit cost vs benchmark (`02_utilisation_vs_benchmark.sql`)

# %%
ub = q("02_utilisation_vs_benchmark.sql"); ub

# %%
# Present the way the business reads it: annualised claims per life (%) vs the benchmark
util = ub.assign(actual_pct=100 * ub.per_life_pa, benchmark_pct=100 * ub.benchmark_per_life)
util_tbl = util.pivot(index="category", columns="benefit", values="actual_pct")[["Outpatient", "Inpatient", "Dental", "Optical"]].round(1)
util_tbl.loc["Benchmark"] = [300, 10, 26, 26]
display(util_tbl.rename(index=CAT))
fig, axes = plt.subplots(1, 4, figsize=(12, 3.4))
for ax, (b, bm) in zip(axes, [("Outpatient", 300), ("Inpatient", 10), ("Dental", 26), ("Optical", 26)]):
    d = util[util.benefit == b].set_index("category").loc[["A", "B", "C"]]
    cols = [ORANGE if v > bm * 1.2 else (BLUE if v > bm * 1.05 else GREY) for v in d.actual_pct]
    ax.bar(range(3), d.actual_pct, color=cols, width=0.6)
    for i, v in enumerate(d.actual_pct): ax.text(i, max(v, bm) + bm * 0.03, f"{v:.1f}%" if bm < 100 else f"{v:.0f}%", ha="center", fontsize=9)
    ax.axhline(bm, color=INK, ls="--", lw=1.2)
    ax.set_xticks(range(3), ["A", "B", "C"]); ax.set_ylim(0, max(d.actual_pct.max(), bm) * 1.25)
    ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0)); ax.set_title(f"{b} (benchmark {bm}%)", fontsize=11)
fig.suptitle("Annualised claims per life vs benchmark: only Category C inpatient (15.5% vs 10%) is far out of line",
             x=0.01, ha="left", fontweight="bold", fontsize=12)
fig.text(0.01, -0.04, "A = Management · B = Middle management · C = Unionisable staff. Dashed line = benchmark. Orange = more than 20% above benchmark; blue = 5–20% above.", fontsize=8.5, color=INK2)
save(fig, "02_utilisation_vs_benchmark")

# %% [markdown]
# **Read-out:**
# - **Dental (26–27%) and optical (20–26%) are on or below their 26% benchmarks**, so they're not drivers.
# - **Outpatient: 334–340% for Categories B and C against 300%** (A is on benchmark at 304%). That's a moderate overrun, but cost
#   per visit tells a bigger story: Category C pays **KES 4,081 a visit**, against about KES 2,770 at Tier 2.
# - **Inpatient: Category C is at 15.5% against a 10% benchmark.** A (11.5%) and B (10.2%) are close to benchmark.
#
# These lead to the two problems: *where* Category C goes for outpatient care, and *why* so many members are admitted.
#
# ## 3. Problem 1: Category C outpatient care at Tier 1 hospitals (`03`, `04`, `04b`)

# %%
mix = q("03_op_tier_mix_by_category.sql"); mix

# %%
t1use = q("04_cat_c_tier1_op_use.sql"); display(t1use)
lm = q("04b_cat_c_tier1_monthly.sql")
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 3.7), gridspec_kw={"width_ratios": [1, 1.2]})
cm = mix[mix.category == "C"].set_index("tier")
xt = np.arange(3); wt = 0.36
a1.bar(xt - wt / 2, cm.pct_of_category_visits, wt, color=GREY, label="% of visits")
a1.bar(xt + wt / 2, cm.pct_of_category_cost, wt, color=[ORANGE, BLUE, BLUE], label="% of cost")
for i, (v, c_) in enumerate(zip(cm.pct_of_category_visits, cm.pct_of_category_cost)):
    a1.text(i - wt / 2, v + 1, f"{v:.0f}%", ha="center", fontsize=8.5); a1.text(i + wt / 2, c_ + 1, f"{c_:.0f}%", ha="center", fontsize=8.5)
a1.set_xticks(xt, ["Tier 1", "Tier 2", "Tier 3"]); a1.legend(frameon=False, fontsize=9)
a1.yaxis.set_major_formatter(mtick.PercentFormatter()); a1.set_ylim(0, 75)
a1.set_title("Category C: 37% of OP visits are at Tier 1\nand take 62% of OP cost")
a2.plot(range(len(lm)), lm.pct_at_tier1, color=ORANGE, lw=2, marker="o", ms=4)
a2.set_xticks(range(len(lm)), pd.to_datetime(lm.month).dt.strftime("%b")); a2.yaxis.set_major_formatter(mtick.PercentFormatter())
a2.set_ylim(0, 50); a2.set_title("…and the share is creeping up")
a2.set_ylabel("Category C OP visits at Tier 1")
save(fig, "03_cat_c_tier1_op_use")

# %% [markdown]
# **Read-out:** the scheme runs an **open panel**: every category can use any tier. Unionisable staff use it fully.
# **3,447 Category C outpatient visits (37%) were at Tier 1 hospitals**, at about KES 6,900 a visit against about KES 2,770 for the
# same care at Tier 2. That's **about KES 14.2M more than Tier 2 would have cost, in ten months**, spread across 2,186 members
# (61% of Category C) and all four Tier 1 hospitals, and the share is creeping up (36% in January → 40% in October).
#
# Nothing is wrong at claims level: these claims are valid under the current design. **The design itself doesn't fit the
# premium.** A KES 30,000 premium can't fund Tier 1 outpatient care for this cadre. This finding supports **introducing a
# Tier 2–3 outpatient panel for Category C at renewal**.
#
# ## 4. Problem 2: Admissions (`05`, `06`, `07`, `08`)

# %%
adm = q("05_admissions_profile.sql"); adm

# %% [markdown]
# Every admission had a pre-auth, but pre-auth today checks eligibility only: there is **no referral requirement and no
# clinical criteria**. As a result **225 Tier 1 admissions came in directly (no referral, not an emergency), and 66% were for
# minor diagnoses** (malaria, URTI, gastroenteritis, bronchitis, fever). Referred and emergency Tier 1 admissions have none.
# 56% of direct Tier 1 admissions happen on a Friday or Saturday.

# %%
av = q("06_avoidable_admissions.sql"); display(av)
ex = q("07_op_limit_exhaustion.sql")
ex["rate_before"] = 100 * ex.minor_admissions_before / ex.family_months_before
ex["rate_after"] = 100 * ex.minor_admissions_after / ex.family_months_after
ex.round(1)

# %%
los = q("08_los_vs_benchmark.sql"); display(los)
exC = ex[ex.category == "C"].iloc[0]
fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(13, 3.8), gridspec_kw={"width_ratios": [1.3, 0.8, 1.1]})
a6 = av.head(6).iloc[::-1]
a1.barh(a6.provider_name, a6.avoidable_cost_kes_m, color=[ORANGE if t == "Tier 1" else BLUE for t in a6.tier], height=0.6)
for i, (v, n) in enumerate(zip(a6.avoidable_cost_kes_m, a6.avoidable_admissions)): a1.text(v + 0.1, i, f"KES {v:.1f}m · {n:.0f} adm.", va="center", fontsize=8.5)
a1.set_xlim(0, 9.5); a1.set_xlabel("KES m"); a1.set_title("Avoidable admissions*\nby hospital", fontsize=11)
a2.bar(["Before OP\nlimit used up", "After"], [exC.rate_before, exC.rate_after], color=[GREY, ORANGE], width=0.55)
for i, v in enumerate([exC.rate_before, exC.rate_after]): a2.text(i, v + 0.4, f"{v:.1f}", ha="center", fontweight="bold")
a2.set_ylabel("Minor-dx admissions per 100 family-months"); a2.set_title(f"OP→IP conversion\n(Category C, {exC.families_exhausted:.0f} families)", fontsize=11)
l6 = los.head(6).iloc[::-1]
a3.barh(l6.provider_name, l6.avg_los, color=[ORANGE if p > 30 else BLUE for p in l6.pct_above_benchmark], height=0.6)
a3.scatter(l6.avg_benchmark_los, range(len(l6)), color=INK, marker="|", s=250, zorder=3)
a3.set_xlabel("Days (black tick = benchmark)"); a3.set_title("Average length of stay vs benchmark\n(non-minor diagnoses)", fontsize=11)
fig.text(0.01, -0.03, "*Minor diagnosis (malaria, URTI, gastroenteritis, bronchitis, fever) with a stay of 3 days or less. All approved at pre-auth.", fontsize=8.5, color=INK2)
save(fig, "04_admissions")

# %% [markdown]
# **Read-out:**
# - **185 potentially avoidable admissions, about KES 15.3M.** All were admitted directly and about two-thirds on a Friday or Saturday,
#   concentrated at Riverside Premier and Westlands Medical Centre.
# - **OP→IP conversion:** once a Category C family exhausts its KES 60k OP limit, minor-diagnosis admissions jump from
#   about 2.3 to about 19 per 100 family-months, roughly 8×. The inpatient benefit is being used to get around the OP limit.
# - **Length of stay:** Riverside and Westlands keep patients 1.6–1.8 days longer than benchmark, with 52–65% of stays above it.
#   That's about KES 4.6M of excess bed-days.
# - This supports **new admission controls at renewal**: Tier 1 admission for Category C only on referral from a Tier 2
#   facility, clinical criteria at pre-auth for minor diagnoses, and LOS guidelines.
#
# ## 5. Proposed 2027 changes and what they are worth
#
# | # | Proposed change | Applies to |
# |---|---|---|
# | 1 | **Outpatient panel restricted to Tier 2 and Tier 3** (no Tier 1 outpatient) | Category C |
# | 2 | **Tier 1 admission only on referral from a Tier 2 facility** (emergencies excepted) | Category C |
# | 3 | **Clinical criteria at pre-auth** for minor-diagnosis admissions; weekend direct admissions reviewed by a medical officer | All categories |
# | 4 | **LOS guidelines and concurrent review** at Riverside Premier and Westlands | All categories |
#
# Savings are re-priced claim by claim on the 2026 experience, with at most one change per claim (no double counting), applied in this order:
# - **Change 3:** an avoidable admission (minor diagnosis, ≤ 3 days) becomes a Tier 2 OP visit; 80% prevented.
# - **Change 2:** direct, non-emergency Category C Tier 1 admissions: 70% move to Tier 2 at the Tier 2 average for the same diagnosis (the rest come in on a genuine referral).
# - **Change 4:** 80% of excess bed-day cost on the remaining admissions is recovered.
# - **Change 1:** 90% of Category C Tier 1 OP visits move to Tier 2 at Category C's Tier 2 average cost per visit (10% allowance for exceptions and referrals).

# %%
c = pd.read_sql("""SELECT c.*, m.category, m.family_no, p.tier, p.provider_name FROM claims c
                   JOIN members m USING(member_no) JOIN providers p USING(provider_code) WHERE c.status='Approved'""", con)
ok = c.is_reversal == 0
minor = c.dx_code.isin(["B54", "J06", "A09", "J20", "R50"])
ipm = ok & (c.benefit == "Inpatient")
op_t2_c = c[ok & (c.benefit == "Outpatient") & (c.tier == "Tier 2") & (c.category == "C")].amount_approved.mean()
op_t2_all = c[ok & (c.benefit == "Outpatient") & (c.tier == "Tier 2")].amount_approved.mean()
t2_ip_by_dx = c[ipm & (c.tier == "Tier 2")].groupby("dx_code").amount_approved.mean()
bench = {"J18": 4, "A01": 4, "K35": 3, "S82": 5, "N20": 3, "K80": 4, "I10": 3, "E11": 4, "L03": 4}
L1, L2, L3, L4 = ("Cat C: Tier 2–3 OP panel", "Cat C: Tier 1 IP on referral", "Pre-auth clinical criteria", "LOS guidelines")

c["lever"] = ""; c["saving"] = 0.0
m3 = ipm & minor & (c.los_days.fillna(99) <= 3)
c.loc[m3, "lever"] = L3
c.loc[m3, "saving"] = 0.80 * (c.loc[m3, "amount_approved"] - op_t2_all)
m2 = ipm & ~m3 & (c.category == "C") & (c.tier == "Tier 1") & (c.admission_type == "Direct")
alt = c.loc[m2, "dx_code"].map(t2_ip_by_dx).fillna(c[ipm & (c.tier == "Tier 2")].amount_approved.mean())
c.loc[m2, "lever"] = L2
c.loc[m2, "saving"] = 0.70 * (c.loc[m2, "amount_approved"] - alt).clip(lower=0)
excess = (c.los_days - c.dx_code.map(bench) - 1).clip(lower=0)
m4 = ipm & ~m3 & c.dx_code.isin(list(bench)) & (excess > 0)
los_sav = 0.80 * excess * c.amount_approved / c.los_days
share_left = np.where(m2, 0.30, 1.0)        # only the 30% that stay at Tier 1 still carry LOS excess
c.loc[m4, "saving"] += (los_sav * share_left)[m4]
c.loc[m4 & ~m2, "lever"] = L4
m1 = ok & (c.benefit == "Outpatient") & (c.category == "C") & (c.tier == "Tier 1")
c.loc[m1, "lever"] = L1
c.loc[m1, "saving"] = 0.90 * (c.loc[m1, "amount_approved"] - op_t2_c)

lever_order = [L1, L2, L3, L4]
prem = perf.set_index("category").earned_premium_kes_m * 1e6
sav = c[c.lever != ""].groupby("lever").saving.sum().reindex(lever_order)
sizing = pd.DataFrame({"saving_kes_m": (sav / 1e6).round(2), "claims_affected": c[c.lever != ""].lever.value_counts().reindex(lever_order),
                       "lr_points": (100 * sav / prem["All"]).round(1)})
sizing

# %% [markdown]
# ### Impact on the loss ratio, premium unchanged
# Three views, all at the **current premium**:
# 1. **2026 experience re-run with the new design**: what the loss ratio would have been this year.
# 2. **2027 projection with the new design**: adds 10% medical inflation, the cost increase hospitals will pass on next year.
# 3. **2027 projection with the new design plus a premium loading.** A 10% loading is tested first, then the proposed 25%.

# %%
inc = c.groupby("category").amount_approved.sum()
sav_cat = c.groupby("category").saving.sum()
r = pd.DataFrame({"lr_2026_actual": 100 * inc / prem.drop("All"),
                  "lr_2026_new_design": 100 * (inc - sav_cat) / prem.drop("All")})
r.loc["All"] = [100 * inc.sum() / prem["All"], 100 * (inc.sum() - sav_cat.sum()) / prem["All"]]
r["lr_2027_new_design_same_premium"] = r.lr_2026_new_design * (1 + TREND)
r["lr_2027_new_design_plus_10pct_loading"] = r.lr_2027_new_design_same_premium / 1.10
r["lr_2027_new_design_plus_25pct_loading"] = r.lr_2027_new_design_same_premium / (1 + LOADING)
r["loading_needed_for_75pct"] = 100 * (r.lr_2027_new_design_same_premium / 100 / TARGET - 1)
r["lr_2027_no_changes_same_premium"] = r.lr_2026_actual * (1 + TREND)
r.round(1)

# %%
tot = r.loc["All"]
steps = [("2026 LR\n(open panel)", tot.lr_2026_actual)] + [(l.replace(": ", ":\n"), -v) for l, v in zip(sizing.index, sizing.lr_points)] + \
        [("2026 with\nnew design", tot.lr_2026_new_design), ("2027, same\npremium (+10%\nmedical trend)", tot.lr_2027_new_design_same_premium),
         ("2027 with\n10% loading", tot.lr_2027_new_design_plus_10pct_loading),
         ("2027 with\n25% loading", tot.lr_2027_new_design_plus_25pct_loading)]
fig, ax = plt.subplots(figsize=(13, 4.4)); run = 0
for i, (lab, v) in enumerate(steps):
    if i == 0 or lab.startswith("2026 with"):
        ax.bar(i, v, color=BLUE, width=0.6); ax.text(i, v + 2, f"{v:.0f}%", ha="center", fontweight="bold"); run = v
    elif lab.startswith("2027, same"):
        ax.bar(i, v, color=GREY, width=0.6); ax.text(i, v + 2, f"{v:.0f}%", ha="center", fontweight="bold")
    elif lab.startswith("2027 with\n10%"):
        ax.bar(i, v, color=GREY, width=0.6); ax.text(i, v + 2, f"{v:.0f}%", ha="center", fontweight="bold")
    elif lab.startswith("2027 with\n25%"):
        ax.bar(i, v, color=AQUA, width=0.6); ax.text(i, v + 2, f"{v:.0f}%", ha="center", fontweight="bold")
    else:
        ax.bar(i, v, bottom=run, color=AQUA, width=0.6); ax.text(i, run + 2, f"{v:.1f} pts", ha="center", fontsize=9); run += v
ax.axhline(75, color=INK2, ls="--", lw=1); ax.text(4.0, 70, "target 75%", ha="center", fontsize=9, color=INK2)
ax.set_xticks(range(len(steps)), [s[0] for s in steps], fontsize=8); ax.yaxis.set_major_formatter(mtick.PercentFormatter()); ax.set_ylim(0, 130)
ax.set_title(f"New design takes the scheme from {tot.lr_2026_actual:.0f}% to {tot.lr_2026_new_design:.0f}% at today's premium; "
             f"a 25% loading brings 2027 to {tot.lr_2027_new_design_plus_25pct_loading:.0f}%")
save(fig, "05_renewal_impact")

# %% [markdown]
# ## 6. Renewal proposal (1 Jan 2027)
#
# **Benefit design changes:**
# 1. **Category C (unionisable staff): outpatient panel restricted to Tier 2 and Tier 3.** Configure it on member cards/biometrics
#    so Tier 1 hospitals see the restriction at the point of care, and add a matching claims rule. If the employer wants
#    Tier 1 access kept, offer it as a priced buy-up or with a 30–40% copay.
# 2. **Category C: Tier 1 admission only on referral from a Tier 2 facility** (emergencies excepted).
# 3. **All categories: clinical criteria at pre-auth** for minor-diagnosis admissions, and medical-officer review of weekend direct admissions.
# 4. **LOS guidelines and concurrent review** at Riverside Premier and Westlands, and use this data in their rate negotiations.
# 5. **Category C OP limit:** 182 families used up the KES 60k limit, and admissions then surged. Review the limit, or route
#    post-limit cases to a Tier 3 outpatient channel, so change 3 isn't worked around.
# 6. Communicate the new panels to HR and members before 1 January. Most of the saving depends on members knowing where to go.
#
# **Impact at the current premium:** the 2026 loss ratio would have been **~84% instead of 107%** (about 23 points better).
# But costs rise about 10% next year, so at the same premium 2027 is projected at **~93%**, still above the 75% target
# (without the changes it would be ~118%).
#
# **A 10% loading isn't enough.** With the new design plus 10%, 2027 is still projected at **~84%**. The loading only
# absorbs next year's medical inflation.
#
# **Premium proposal: 25% loading across the scheme, together with the design changes.** 2027 is then projected at **~74%**,
# within the 75% target. By category: A ~68%, B ~70%, C ~78%.
# - Category C stays slightly above target even with 25%, because its outpatient use (340% against a 300% benchmark) is
#   still high. Track it in a **six-month experience review**; if it hasn't improved, add a Tier 3 "family doctor"
#   gatekeeper for Category C outpatient care.
# - For context, with no design changes the scheme would need about a 57% increase to reach target.
#
# **Housekeeping:** 30 admissions were paid with no pre-auth number (control gap), and 127 claims fall outside members'
# cover periods (recover from providers or the employer).

# %% [markdown]
# ## 7. Tableau extracts

# %%
c.to_csv("../tableau/claims_fact.csv", index=False)
perf.to_csv("../tableau/category_performance.csv", index=False)
ub.to_csv("../tableau/utilisation_vs_benchmark.csv", index=False)
sizing.reset_index(names="change").to_csv("../tableau/renewal_changes_sizing.csv", index=False)
r.reset_index(names="category").round(2).to_csv("../tableau/renewal_impact_by_category.csv", index=False)
print("extracts written")