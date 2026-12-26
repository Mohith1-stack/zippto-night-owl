from __future__ import annotations

import csv
import math
import shutil
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from fpdf import FPDF

ROOT_DIR = Path(__file__).resolve().parents[2]
REPORTS_DIR = ROOT_DIR / "analytics" / "reports"
CHARTS_DIR = REPORTS_DIR / "charts"
SCREENSHOTS_DIR = REPORTS_DIR / "ui_screenshots"
SQL_DIR = ROOT_DIR / "analytics" / "sql"
DOCS_DIR = ROOT_DIR / "docs"
SUBMISSION_DIR = ROOT_DIR / "submission"

CHARTS_DIR.mkdir(parents=True, exist_ok=True)
SUBMISSION_DIR.mkdir(parents=True, exist_ok=True)

FONT_REG = Path(r"C:\Windows\Fonts\segoeui.ttf")
FONT_BOLD = Path(r"C:\Windows\Fonts\segoeuib.ttf")
FONT_MONO = Path(r"C:\Windows\Fonts\consola.ttf")


def _register_fonts(pdf: FPDF) -> None:
    if FONT_REG.is_file() and FONT_BOLD.is_file():
        pdf.add_font("UI", "", str(FONT_REG))
        pdf.add_font("UI", "B", str(FONT_BOLD))
    else:
        pdf.add_font("UI", "", r"C:\Windows\Fonts\arial.ttf")
        pdf.add_font("UI", "B", r"C:\Windows\Fonts\arialbd.ttf")
    if FONT_MONO.is_file():
        pdf.add_font("MONO", "", str(FONT_MONO))
    else:
        pdf.add_font("MONO", "", r"C:\Windows\Fonts\cour.ttf")


def generate_supporting_charts() -> Dict[str, Path]:
    """Generate high-resolution static charts for the Final Technical Report PDF."""
    plt.rcParams.update({
        "figure.facecolor": "#FFFFFF",
        "axes.facecolor": "#F8FAFC",
        "axes.edgecolor": "#CBD5E1",
        "axes.grid": True,
        "grid.color": "#E2E8F0",
        "grid.linestyle": "--",
        "grid.alpha": 0.8,
        "font.sans-serif": ["Segoe UI", "Arial", "DejaVu Sans"],
        "font.size": 9,
    })

    # 1. Data Cleaning Funnel
    p_funnel = CHARTS_DIR / "09_cleaning_funnel.png"
    stages = [
        "1. Raw orders.csv",
        "2. Unique order_ids (-3,702 dup)",
        "3. Non-test orders (-900 test)",
        "4. Order rows (-10,005 refunds)",
        "5. Delivered orders (-8,661 cancel)",
    ]
    counts = [340249, 336547, 335647, 325642, 316981]
    colors = ["#475569", "#64748B", "#6366F1", "#8B5CF6", "#16A34A"]
    fig, ax = plt.subplots(figsize=(8.0, 3.3), dpi=220)
    y_pos = list(range(len(stages)))[::-1]
    bars = ax.barh(y_pos, counts, color=colors, height=0.58)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(stages, fontsize=9)
    ax.set_xlim(0, 395000)
    ax.set_title("Phase 1 Data Cleaning Funnel (All 16 Weeks)", fontweight="bold", pad=10)
    ax.set_xlabel("Record Count")
    for b, c in zip(bars, counts):
        ax.text(c + 4000, b.get_y() + b.get_height() / 2, f"{c:,}", va="center", fontsize=8.5, fontweight="bold")
    fig.tight_layout()
    fig.savefig(p_funnel)
    plt.close(fig)

    # 2. Night vs Day Contribution Margin per Order Components
    p_ue = CHARTS_DIR / "10_night_day_unit_economics.png"
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.6, 3.6), dpi=220)
    cats = ["Net Rev\n/ Order", "Rider\nCost", "Packaging\nCost", "Night Store\nFixed", "CM /\nOrder"]
    night_vals = [113.71, -58.00, -7.00, -70.23, -21.52]
    day_vals = [138.99, -34.81, -7.00, 0.00, 97.17]
    x = range(len(cats))
    w = 0.36
    ax1.bar([i - w / 2 for i in x], night_vals, width=w, color="#EF4444", label="Night (00-03h)")
    ax1.bar([i + w / 2 for i in x], day_vals, width=w, color="#22C55E", label="Day (06-23h)")
    ax1.axhline(0, color="#0F172A", linewidth=0.9)
    ax1.set_xticks(list(x))
    ax1.set_xticklabels(cats, fontsize=8)
    ax1.set_ylabel("INR per Delivered Order")
    ax1.set_title("Unit Economics Build-Up (INR / Order)", fontweight="bold")
    ax1.legend(fontsize=8)

    hours = ["00h", "01h", "02h", "03h", "06-09h", "10-16h", "17-21h", "22-23h"]
    hr_cm = [-21.24, -21.84, -21.55, -21.68, 97.65, 98.51, 97.58, 90.02]
    hr_cols = ["#EF4444" if v < 0 else "#16A34A" for v in hr_cm]
    b2 = ax2.bar(hours, hr_cm, color=hr_cols, width=0.58)
    ax2.axhline(0, color="#0F172A", linewidth=0.9)
    ax2.set_title("Contribution Margin / Order by Hour Band", fontweight="bold")
    ax2.set_ylabel("CM / Order (INR)")
    ax2.tick_params(axis="x", labelsize=7.5)
    for b, v in zip(b2, hr_cm):
        offset = 3.0 if v >= 0 else -8.0
        ax2.text(b.get_x() + b.get_width() / 2, v + offset, f"{v:+.0f}", ha="center", fontsize=7.5, fontweight="bold")
    fig.tight_layout()
    fig.savefig(p_ue)
    plt.close(fig)

    # 3. City Night Profitability
    p_city = CHARTS_DIR / "11_city_night_profitability.png"
    cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    cm_ord = [-1.77, -9.41, -50.65, -52.14]
    cm_tot_k = [-17.82, -84.42, -265.38, -263.90]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.4, 3.2), dpi=220)
    b_ord = ax1.bar(cities, cm_ord, color=["#F59E0B", "#F97316", "#EF4444", "#DC2626"], width=0.52)
    ax1.axhline(0, color="#0F172A", linewidth=0.9)
    ax1.set_ylim(-64, 8)
    ax1.set_title("Night CM per Order by City (INR)", fontweight="bold")
    for b, v in zip(b_ord, cm_ord):
        ax1.text(b.get_x() + b.get_width() / 2, v - 4.5, f"₹{v:.2f}", ha="center", fontsize=8, fontweight="bold")

    b_tot = ax2.bar(cities, cm_tot_k, color=["#F59E0B", "#F97316", "#DC2626", "#EF4444"], width=0.52)
    ax2.axhline(0, color="#0F172A", linewidth=0.9)
    ax2.set_ylim(-320, 30)
    ax2.set_title("Total Night CM by City (INR Thousands)", fontweight="bold")
    for b, v in zip(b_tot, cm_tot_k):
        ax2.text(b.get_x() + b.get_width() / 2, v - 22, f"₹{v:.1f}K", ha="center", fontsize=8, fontweight="bold")
    fig.tight_layout()
    fig.savefig(p_city)
    plt.close(fig)

    # 4. Historical 28-day Forecast from CSV
    p_fc = CHARTS_DIR / "12_historical_forecast_paths.png"
    fc_csv = REPORTS_DIR / "night_demand_forecast.csv"
    dates, pt, lo80, hi80, lo95, hi95 = [], [], [], [], [], []
    if fc_csv.is_file():
        with fc_csv.open("r", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                if row.get("city") == "ALL":
                    dates.append(row["date"][5:])
                    pt.append(float(row["point_forecast"]))
                    lo80.append(float(row["pi_80_low"]))
                    hi80.append(float(row["pi_80_high"]))
                    lo95.append(float(row["pi_95_low"]))
                    hi95.append(float(row["pi_95_high"]))
    fig, ax = plt.subplots(figsize=(8.4, 3.2), dpi=220)
    xi = list(range(len(dates)))
    ax.fill_between(xi, lo95, hi95, color="#C4B5FD", alpha=0.4, label="Daily 95% PI")
    ax.fill_between(xi, lo80, hi80, color="#8B5CF6", alpha=0.35, label="Daily 80% PI")
    ax.plot(xi, pt, color="#4C1D95", marker="o", markersize=3, linewidth=1.8, label="Seasonal Naive Forecast (Total: 14,152)")
    ax.set_xticks(xi[::4])
    ax.set_xticklabels([dates[i] for i in xi[::4]], fontsize=8)
    ax.set_title("Historical 28-Day Forecast (Cutoff: 2026-11-22 | Horizon: 2026-11-23 to 2026-12-20)", fontweight="bold")
    ax.set_ylabel("Daily Night Orders")
    ax.legend(fontsize=8, loc="lower left")
    fig.tight_layout()
    fig.savefig(p_fc)
    plt.close(fig)

    return {
        "funnel": p_funnel,
        "ue": p_ue,
        "city": p_city,
        "forecast": p_fc,
    }


def generate_cfo_memo_pdf(out_path: Path) -> int:
    """Generate a single-page A4 CFO Decision Memo PDF cleanly without page overflow."""
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    _register_fonts(pdf)
    pdf.set_margins(11, 9, 11)
    pdf.set_auto_page_break(False)
    pdf.add_page()

    # Navy Header Banner
    pdf.set_fill_color(11, 18, 32)
    pdf.rect(11, 9, 188, 18, style="F")
    pdf.set_xy(14, 11.2)
    pdf.set_font("UI", "B", 13)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(182, 6, "ZIPPTO NIGHT OWL — CFO DECISION MEMORANDUM", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(14)
    pdf.set_font("UI", "", 8.2)
    pdf.set_text_color(196, 188, 255)
    pdf.cell(182, 4.5, "Midnight-to-4 AM Delivery Profitability & Free-Delivery Experiment Readout  |  Date: 2026-12-26")

    # Metadata box
    pdf.set_xy(11, 29)
    pdf.set_fill_color(241, 245, 249)
    pdf.set_draw_color(203, 213, 225)
    pdf.rect(11, 29, 188, 13.5, style="FD")
    pdf.set_text_color(15, 23, 42)
    pdf.set_xy(13.5, 30.2)
    pdf.set_font("UI", "B", 8)
    pdf.cell(18, 4, "TO:")
    pdf.set_font("UI", "", 8)
    pdf.cell(75, 4, "Zippto CFO and Executive Leadership")
    pdf.set_font("UI", "B", 8)
    pdf.cell(16, 4, "DATE:")
    pdf.set_font("UI", "", 8)
    pdf.cell(70, 4, "2026-12-26 (Post-Launch Wks 9-16: 2026-09-28 to 2026-11-22)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(13.5)
    pdf.set_font("UI", "B", 8)
    pdf.cell(18, 4, "SUBJECT:")
    pdf.set_font("UI", "", 8)
    pdf.cell(165, 4, "Midnight-to-4 AM Delivery — Profitability and Free-Delivery Experiment Decision", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(13.5)
    pdf.set_font("UI", "B", 8)
    pdf.cell(18, 4, "SOURCE:")
    pdf.set_font("UI", "", 7.6)
    pdf.cell(165, 4, "173,726 post-launch delivered orders (29,343 night) via verified local_sqlite_test_db (PostgreSQL 18 auth pending)")

    # KPI Highlight Strip
    kpis = [
        ("Night CM / Order", "-₹21.52", (220, 38, 38)),
        ("Day CM / Order", "+₹97.17", (22, 163, 74)),
        ("Total Night CM", "-₹631,513", (220, 38, 38)),
        ("Hyderabad Night", "-₹52.14/ord", (220, 38, 38)),
        ("Free-Deliv Lift", "+14.86% / -₹12.48", (124, 58, 237)),
        ("Wk 8 / Repeat", "-0.03% / 85.72%", (30, 41, 59)),
    ]
    y_kpi = 44.5
    box_w = 30.0
    for idx, (lbl, val, col) in enumerate(kpis):
        x0 = 11 + idx * (box_w + 1.6)
        pdf.set_fill_color(248, 250, 252)
        pdf.set_draw_color(203, 213, 225)
        pdf.rect(x0, y_kpi, box_w, 12.0, style="FD")
        pdf.set_xy(x0 + 1.5, y_kpi + 1.4)
        pdf.set_font("UI", "", 6.8)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(box_w - 3, 3.5, lbl)
        pdf.set_xy(x0 + 1.5, y_kpi + 5.6)
        pdf.set_font("UI", "B", 8.6)
        pdf.set_text_color(*col)
        pdf.cell(box_w - 3, 4.5, val)

    def add_section_heading(title: str) -> None:
        pdf.ln(1.8)
        pdf.set_font("UI", "B", 9.0)
        pdf.set_text_color(15, 23, 42)
        pdf.set_fill_color(237, 233, 254)
        pdf.cell(188, 5.2, f"  {title}", fill=True, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(0.8)

    def add_body(text: str, bullet: bool = False) -> None:
        pdf.set_font("UI", "", 7.9)
        pdf.set_text_color(30, 41, 59)
        prefix = "•  " if bullet else ""
        pdf.multi_cell(188, 3.9, f"{prefix}{text}", new_x="LMARGIN", new_y="NEXT")

    pdf.set_xy(11, 58)
    add_section_heading("A. EXECUTIVE DECISION")
    add_body(
        "Discontinue blanket free-delivery fee waivers at night immediately, keep Night Owl running with targeted city restructuring, "
        "and tighten minimum basket economics. Midnight-to-4 AM orders currently lose ₹21.52/order (-₹631,513.43 total) vs +₹97.17/order daytime, "
        "yet Bengaluru (-₹1.77/order) and Mumbai (-₹9.41/order) sit near breakeven with an 85.72% repeat customer base. Blanket free delivery destroys "
        "-₹12.48 of variable margin per assigned user without building lasting habit."
    )

    add_section_heading("B. THREE PILLARS OF EVIDENCE")
    add_body(
        "1. Structural Night Cost Gap & City Concentration: Night orders face ₹58/order rider payouts (vs ₹34 daytime), lower AOV (₹475.08 vs ₹575.30), "
        "2.72% refunds (vs 1.81%), and ₹2,060,800.00 in store fixed overhead (₹2,300/night across 896 store-nights = ₹70.23/order). Hyderabad loses -₹52.14/order "
        "(-₹263,896.17; 22.59 orders/store-night) and Gurugram loses -₹50.65/order (-₹265,379.95, worst total loss), whereas Bengaluru (-₹1.77) and Mumbai (-₹9.41) nearly cover overhead.",
        bullet=True,
    )
    add_body(
        "2. Free Delivery Destroys Variable Margin & Exhibits Novelty Decay: Across 42,000 randomized users (21,098 treatment vs 20,902 control), free delivery lifted night "
        "orders/user by +14.86% (0.7467 vs 0.6501, p=0.0001) but left conversion flat (+0.35 pp, p=0.3773) and cut variable contribution by -₹12.48/user (₹27.82 vs ₹40.30, p=0.0004) "
        "and -₹24.73/order. Crucially, weekly lift plunged from +36.57% in Week 1 to -0.03% in Week 8 (p=0.994; decay slope -0.0034/wk).",
        bullet=True,
    )
    add_body(
        "3. High Retention Exists Independently of Daytime Halo: 85.72% (7,687 / 8,968) of night buyers reordered at night at 80.31% on-time SLA (vs 66.58% daytime). "
        "However, night buyers order no more during the day (3.4391 vs 3.4373 daytime orders/user), proving night economics must be self-sustaining.",
        bullet=True,
    )

    add_section_heading("C. BUSINESS INTERPRETATION & SENSITIVITY SCENARIOS (PILOT HYPOTHESES)")
    add_body(
        "Before fixed store costs, night orders earn +₹48.71/order variable margin (+₹1,429,286.57; Control +₹61.99/order). "
        "The financial engine models three operational pilot hypotheses—none are proven optimal without live store-level testing: "
        "(A) Basket Thresholds (descriptive only): 17.79% of night orders (5,221 orders, 31.85% GMV) had GMV >= ₹650 (var CM +₹130.69/ord) vs 36.71% >= ₹500; causal elasticity is unmeasured. "
        "(B) Rider Cost Reduction: ₹58 -> ₹50 or ₹46/order saves ₹234.7K or ₹352.1K (night CM -₹13.52 or -₹9.52/ord), assuming supply & SLA hold. "
        "(C) Store Consolidation (4 -> 2 Hyd & Gur): saves ₹515,200 fixed cost (-₹52.14 -> -₹1.24 Hyd; -₹50.65 -> -₹1.49 Gur), assuming unverified conditions: demand serviceable, remaining 2 stores absorb volume, coverage viable, rider costs flat, zero added capacity costs."
    )

    add_section_heading("D. RECOMMENDED PILOT ACTIONS & E. KEY RISKS")
    add_body("Proven Action: End blanket free delivery immediately (Wk 9+). Pilot Tests (30-60d): store-clustered ₹500/₹650 MOV test, ₹50/ord rider batching in Blr/Mum, and 4->2 store consolidation or 00-02h peak hours in Hyd/Gur.", bullet=True)
    add_body("Risks: Fee reinstatement may trim frequency; shared-store user randomization risks SUTVA rider spillovers; 8-week history excludes seasonal peaks.", bullet=True)

    add_section_heading("F. FINAL MANAGEMENT DECISION SUMMARY")
    cols = [36, 46, 24, 82]
    headers = ["Lever", "Approved Action / Pilot Hypothesis", "Timeline", "Verified Impact & Key Assumption"]
    rows = [
        ["Blanket Free Delivery", "STOP fee waivers (Proven A/B)", "Immediate (Wk 9+)", "Halts -₹12.48/user variable CM burn; Wk 8 lift = -0.03%"],
        ["Bengaluru & Mumbai", "RETAIN + pilot MOV & ₹50 rider", "Next 30 Days", "Currently -₹1.77 & -₹9.41/ord; ₹50 rider lifts Blr positive"],
        ["Hyderabad & Gurugram", "PILOT 4->2 stores or 00-02h peak", "Next 30 Days", "Theoretical ₹515.2K savings (5 unverified ops assumptions)"],
        ["Overall Program", "REFORMULATE, DO NOT EXIT ALL", "Q1 Review", "Preserves 85.72% repeat base while piloting path to profit"],
    ]
    pdf.set_font("UI", "B", 7.2)
    pdf.set_fill_color(15, 23, 42)
    pdf.set_text_color(255, 255, 255)
    for h, w in zip(headers, cols):
        pdf.cell(w, 5.2, f" {h}", border=1, fill=True)
    pdf.ln()
    for r_idx, row in enumerate(rows):
        pdf.set_fill_color(248, 250, 252) if r_idx % 2 == 0 else pdf.set_fill_color(255, 255, 255)
        pdf.set_text_color(15, 23, 42)
        for c_idx, (val, w) in enumerate(zip(row, cols)):
            pdf.set_font("UI", "B" if c_idx <= 1 else "", 6.9)
            pdf.cell(w, 4.9, f" {val}", border=1, fill=True)
        pdf.ln()

    # Footer
    pdf.set_xy(11, 283)
    pdf.set_font("UI", "", 7.0)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(188, 4, "Zippto Night Owl | One-Page CFO Decision Memo | Data Source: local_sqlite_test_db (PostgreSQL 18 disconnected) | Page 1 of 1", align="C")

    assert pdf.page == 1, f"CFO Memo overflowed to {pdf.page} pages!"
    pdf.output(str(out_path))
    return pdf.page


class MasterReportPDF(FPDF):
    def header(self) -> None:
        if self.page_no() == 1:
            return
        self.set_font("UI", "", 7.5)
        self.set_text_color(100, 116, 139)
        self.set_xy(14, 8)
        self.cell(110, 4, "ZIPPTO NIGHT OWL — FINAL ANALYTICS & EXPERIMENTATION REPORT")
        self.cell(72, 4, "Source: local_sqlite_test_db (PG pending)", align="R")
        self.set_draw_color(226, 232, 240)
        self.line(14, 13, 196, 13)
        self.set_y(16)

    def footer(self) -> None:
        if self.page_no() == 1:
            return
        self.set_draw_color(226, 232, 240)
        self.line(14, 283, 196, 283)
        self.set_xy(14, 284.5)
        self.set_font("UI", "", 7.5)
        self.set_text_color(100, 116, 139)
        self.cell(110, 4, "Date: 2026-12-26 | Confidentiality: Internal Analytics Review")
        self.cell(72, 4, f"Page {self.page_no()} of {{nb}}", align="R")

    def heading_1(self, title: str, toc_recorder: List[Tuple[str, int]] | None = None) -> None:
        if self.get_y() > 250:
            self.add_page()
        if toc_recorder is not None:
            toc_recorder.append((title, self.page_no()))
        self.ln(2.5)
        self.set_fill_color(15, 23, 42)
        self.set_text_color(255, 255, 255)
        self.set_font("UI", "B", 10.5)
        self.cell(182, 6.8, f"  {title}", fill=True, new_x="LMARGIN", new_y="NEXT")
        self.ln(2.0)

    def heading_2(self, title: str) -> None:
        if self.get_y() > 262:
            self.add_page()
        self.ln(1.5)
        self.set_font("UI", "B", 9.5)
        self.set_text_color(67, 56, 202)
        self.cell(182, 5.2, title, new_x="LMARGIN", new_y="NEXT")
        self.ln(0.5)

    def para(self, text: str) -> None:
        self.set_font("UI", "", 8.6)
        self.set_text_color(30, 41, 59)
        self.multi_cell(182, 4.4, text, new_x="LMARGIN", new_y="NEXT")
        self.ln(1.2)

    def bullet(self, text: str) -> None:
        self.set_font("UI", "", 8.5)
        self.set_text_color(30, 41, 59)
        x0 = self.get_x()
        self.cell(5, 4.3, "•")
        self.multi_cell(177, 4.3, text, new_x="LMARGIN", new_y="NEXT")
        self.set_x(x0)

    def code_block(self, title: str, code: str) -> None:
        lines = code.strip().splitlines()
        est_h = 8 + len(lines) * 3.4
        if self.get_y() + min(est_h, 45) > 276:
            self.add_page()
        self.set_font("UI", "B", 8.0)
        self.set_text_color(15, 23, 42)
        self.cell(182, 4.5, title, new_x="LMARGIN", new_y="NEXT")
        self.set_font("MONO", "", 6.8)
        self.set_fill_color(248, 250, 252)
        self.set_text_color(30, 41, 59)
        self.multi_cell(182, 3.3, code.strip(), border=1, fill=True, new_x="LMARGIN", new_y="NEXT")
        self.ln(2.0)

    def table(
        self,
        headers: Sequence[str],
        rows: Sequence[Sequence[str]],
        widths: Sequence[float],
        aligns: Sequence[str] | None = None,
        font_size: float = 7.4,
    ) -> None:
        if aligns is None:
            aligns = ["L"] * len(headers)

        def draw_header() -> None:
            self.set_font("UI", "B", font_size)
            self.set_fill_color(15, 23, 42)
            self.set_text_color(255, 255, 255)
            for h, w, a in zip(headers, widths, aligns):
                self.cell(w, 5.5, f" {h} ", border=1, fill=True, align=a)
            self.ln()

        if self.get_y() + 18 > 276:
            self.add_page()
        draw_header()

        for r_idx, row in enumerate(rows):
            self.set_font("UI", "", font_size)
            max_lines = 1
            for val, w in zip(row, widths):
                n_lines = len(self.multi_cell(w - 2, 3.8, str(val), dry_run=True, output="LINES"))
                max_lines = max(max_lines, n_lines)
            row_h = max(4.8, max_lines * 3.8 + 1.4)

            if self.get_y() + row_h > 278:
                self.add_page()
                draw_header()

            y_start = self.get_y()
            x_cur = 14.0
            fill_rgb = (248, 250, 252) if r_idx % 2 == 0 else (255, 255, 255)
            for val, w, a in zip(row, widths, aligns):
                self.set_fill_color(*fill_rgb)
                self.set_draw_color(203, 213, 225)
                self.rect(x_cur, y_start, w, row_h, style="FD")
                self.set_xy(x_cur + 1.0, y_start + 0.8)
                self.set_font("UI", "", font_size)
                self.set_text_color(15, 23, 42)
                self.multi_cell(w - 2.0, 3.8, str(val), align=a)
                x_cur += w
            self.set_xy(14.0, y_start + row_h)
        self.ln(2.0)

    def add_chart(self, img_path: Path, caption: str, width_mm: float = 172) -> None:
        if not img_path.is_file():
            return
        if self.get_y() + 68 > 276:
            self.add_page()
        x = (210 - width_mm) / 2
        self.image(str(img_path), x=x, w=width_mm)
        self.ln(1.0)
        self.set_font("UI", "", 7.6)
        self.set_text_color(100, 116, 139)
        self.cell(182, 4.0, caption, align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(2.0)


def _render_master_body(
    pdf: MasterReportPDF,
    charts: Dict[str, Path],
    toc_pages: List[Tuple[str, int]] | None,
    toc_recorder: List[Tuple[str, int]] | None,
) -> None:
    # Page 1: Cover Page
    pdf.add_page()
    pdf.set_fill_color(11, 18, 32)
    pdf.rect(0, 0, 210, 297, style="F")
    pdf.set_fill_color(139, 124, 255)
    pdf.rect(18, 38, 6, 42, style="F")

    pdf.set_xy(30, 38)
    pdf.set_font("UI", "B", 23)
    pdf.set_text_color(255, 255, 255)
    pdf.multi_cell(162, 10.5, "ZIPPTO NIGHT OWL\nFINAL ANALYTICS &\nEXPERIMENTATION REPORT", align="L")

    pdf.set_xy(30, 72)
    pdf.set_font("UI", "", 11)
    pdf.set_text_color(196, 188, 255)
    pdf.cell(160, 6, "Are Midnight-to-4 AM Orders Generating Profitable Growth or Burning Cash?")

    # Cover Summary Cards
    cards = [
        ("Cleaned Delivered Orders (16 Wks)", "316,981", "173,726 post-launch | 29,343 night (16.8904%)"),
        ("Night vs Day Unit Economics", "-₹21.52 vs +₹97.17", "Total Night CM: -₹631,513.43 | Worst City: Hyderabad (-₹52.14)"),
        ("Free-Delivery A/B Experiment", "+14.86% Orders | -₹12.48 CM", "42,000 users | Wk 8 novelty decay to -0.03% (p=0.994)"),
        ("Analytical Warehouse & AI Mode", "local_sqlite_test_db", "PostgreSQL 18 auth pending | AI_PROVIDER=none (deterministic)"),
    ]
    y_c = 104
    for title, val, sub in cards:
        pdf.set_fill_color(17, 26, 43)
        pdf.set_draw_color(36, 49, 73)
        pdf.rect(24, y_c, 162, 24, style="FD")
        pdf.set_xy(29, y_c + 3.5)
        pdf.set_font("UI", "", 8.5)
        pdf.set_text_color(148, 163, 184)
        pdf.cell(150, 4, title)
        pdf.set_xy(29, y_c + 8.5)
        pdf.set_font("UI", "B", 13)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(150, 6, val)
        pdf.set_xy(29, y_c + 16.0)
        pdf.set_font("UI", "", 8.0)
        pdf.set_text_color(169, 158, 255)
        pdf.cell(150, 4, sub)
        y_c += 28

    pdf.set_xy(24, 255)
    pdf.set_font("UI", "", 8.5)
    pdf.set_text_color(148, 163, 184)
    pdf.multi_cell(
        162,
        4.5,
        "Prepared: 2026-12-26  |  Dataset Window: 2026-08-03 to 2026-11-22 IST (Launch: 2026-09-28)\n"
        "Reproducible Build: python backend/scripts/generate_final_report.py",
        align="L",
    )

    # Page 2: Table of Contents
    pdf.add_page()
    pdf.set_font("UI", "B", 14)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(182, 8, "Table of Contents", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    if toc_pages:
        for sec_title, pno in toc_pages:
            pdf.set_font("UI", "", 8.8)
            pdf.set_text_color(30, 41, 59)
            pdf.cell(160, 5.6, sec_title)
            pdf.set_font("UI", "B", 8.8)
            pdf.cell(22, 5.6, str(pno), align="R", new_x="LMARGIN", new_y="NEXT")
            pdf.set_draw_color(241, 245, 249)
            pdf.line(14, pdf.get_y(), 196, pdf.get_y())
    else:
        for i in range(22):
            pdf.ln(5.6)

    # Sections
    pdf.add_page()
    pdf.heading_1("1. Executive Summary", toc_recorder)
    pdf.para(
        "Zippto launched Midnight-to-4 AM grocery delivery across Bengaluru, Mumbai, Gurugram, and Hyderabad on 2026-09-28 IST, "
        "alongside an 8-week customer-level free-delivery A/B experiment (21,098 treatment vs 20,902 control). Across 29,343 delivered night orders "
        "(16.8904% of 173,726 post-launch delivered orders), aggregate night operations generate -₹21.52 contribution margin per order (-₹631,513.43 total), "
        "compared to +₹97.17/order (+₹14,030,313.76) during daytime."
    )
    pdf.bullet("Evidence 1 (Localized Losses): Before ₹2,060,800.00 in fixed night store overhead (896 store-nights x ₹2,300), night orders generate +₹48.71/order "
               "in variable CM. Losses concentrate in Hyderabad (-₹52.14/order) and Gurugram (-₹50.65/order, worst total loss -₹265,379.95), whereas Bengaluru (-₹1.77) and Mumbai (-₹9.41) are near breakeven.")
    pdf.bullet("Evidence 2 (Free Delivery Destroys Margin & Decays): Waiving the ₹25 delivery fee increased orders/user by +14.86% (0.7467 vs 0.6501, p=0.0001) without lifting conversion "
               "(+0.35 pp, p=0.3773), burned -₹12.48 variable CM/user (₹27.82 vs ₹40.30, p=0.0004), and decayed from +36.57% in Week 1 to -0.03% (zero lift, p=0.994) by Week 8.")
    pdf.bullet("Evidence 3 (Retention Exists Without Subsidies): 85.72% of night buyers (7,687 / 8,968) placed 2+ night orders at 80.31% on-time SLA, yet night buyers do not order more during the day (3.4391 vs 3.4373 orders/user).")
    pdf.para("Management Recommendation: Discontinue blanket free delivery immediately, shift to ₹650+ MOV waivers, consolidate Hyderabad/Gurugram dark stores, and retain Bengaluru/Mumbai night operations.")

    pdf.heading_1("2. Business Context & Dataset Overview", toc_recorder)
    pdf.para(
        "Raw inputs under data/raw/ span 16 weeks (2026-08-03 to 2026-11-22 IST; launch on 2026-09-28): orders.csv (340,249 rows), customers.csv (42,000), "
        "stores.csv (28 stores; 4 night-enabled per city = 16 night stores), riders.csv (240), experiment_assignment.csv (42,000), cost_rider_by_hour.csv (₹58 for 00-03h, ₹42 for 04-05h/22-23h, ₹34 for 06-21h), "
        "and cost_sheet.json (22% merchandise margin, ₹7 packaging/order, ₹2,300/store-night fixed cost). Because local PostgreSQL 18 authentication failed (FATAL: password authentication failed), "
        "all database analytics run against the verified local SQLite warehouse (local_sqlite_test_db)."
    )

    pdf.heading_1("3. Data Quality Assessment & Cleaning Methodology (M1)", toc_recorder)
    pdf.table(
        ["Cleaning Funnel Stage", "Rows Before", "Affected", "Rows After", "Methodology / Treatment"],
        [
            ["Raw orders.csv population", "340,249", "0", "340,249", "Immutable raw ingestion preserved in raw_orders"],
            ["Duplicate order_id removal", "340,249", "-3,702", "336,547", "1,133 exact + 2,569 app/legacy_pos cross-system duplicates after IST & city norm"],
            ["QA test orders (is_test=True)", "336,547", "-900", "335,647", "917 raw rows (C_TEST_QA / T0* IDs) excluded from analytics"],
            ["Refund separation (REFUNDED)", "335,647", "-10,005", "325,642", "Negative GMV rows moved to fact_refunds & linked via base_order_id"],
            ["Unresolved city / timestamp", "325,642", "0", "325,642", "102,224 UTC rows converted to IST; 102,359 city strings normalized (0 unknowns)"],
            ["Cancelled orders exclusion", "325,642", "-8,661", "316,981", "Retained in fact_orders (CANCELLED); excluded from delivered KPIs"],
        ],
        widths=[46, 20, 18, 20, 78],
        aligns=["L", "R", "R", "R", "L"],
    )
    pdf.para("Why IST Normalization Matters: All 102,224 legacy_pos rows carry UTC 'Z' timestamps. Treating UTC strings naively shifts 17,710 Day/Night boundary classifications (00:00-04:00 IST) and 201 Launch-date boundaries.")
    pdf.add_chart(charts["funnel"], "Figure 1: Phase 1 deterministic data cleaning funnel from 340,249 raw rows to 316,981 delivered orders.", width_mm=164)

    pdf.heading_1("4. Database Architecture & Metric Definitions (Phase 2-3)", toc_recorder)
    pdf.para(
        "Warehouse schema (SQLAlchemy / local_sqlite_test_db): Dimensions dim_customers (42,000), dim_stores (28), dim_riders (240), dim_date (512), dim_hour (24); "
        "Transactions fact_orders (325,642), fact_refunds (10,005), fact_experiment_assignments (42,000); Cost Tables fact_rider_hourly_costs (24), fact_packaging_costs (1), "
        "and fact_store_night_costs (896 = 16 night-enabled stores x 56 nights, counting zero-order nights exactly once)."
    )
    pdf.para("Accounting Definitions: Gross AOV = SUM(gmv)/COUNT(*); Net GMV = Delivered GMV + SUM(negative linked refunds); Net Revenue = 0.22*(GMV - Discount) + Delivery Fee; "
             "Contribution Margin = Net Revenue - Rider Cost - Packaging Cost - Night Store Fixed Cost (0 fixed cost for Day orders).")

    pdf.heading_1("5. The Twelve Business Questions — Consolidated Answer Table (M3)", toc_recorder)
    q_rows = []
    with (REPORTS_DIR / "12_questions_answers.csv").open("r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            q_rows.append([
                f"Q{r['Question Number']}",
                r["Business Question"],
                r["Answer"],
                f"q{int(r['Question Number']):02d}_*.sql",
                "Verified" if r["Question Number"] != "12" else "Reconciled",
            ])
    pdf.table(["#", "Business Question", "Verified Answer", "SQL File", "Status"], q_rows, widths=[10, 68, 64, 24, 16], aligns=["R", "L", "L", "L", "C"], font_size=7.0)

    pdf.heading_1("6. Unit Economics & City Profitability Analysis (M2)", toc_recorder)
    pdf.table(
        ["Segment (Since Launch)", "Orders", "Gross GMV (₹)", "Net Revenue (₹)", "Rider + Pack (₹)", "Night Store (₹)", "Total CM (₹)", "CM / Order (₹)"],
        [
            ["Night (00:00-03:59)", "29,343", "13,940,154.26", "3,336,581.57", "1,907,295.00", "2,060,800.00", "-631,513.43", "-21.52"],
            ["Day (06:00-23:59)", "144,383", "83,063,651.18", "20,067,264.76", "6,036,951.00", "0.00", "14,030,313.76", "+97.17"],
            ["Bengaluru (Night)", "10,070", "4,806,626.25", "1,151,934.28", "654,550.00", "515,200.00", "-17,815.72", "-1.77"],
            ["Mumbai (Night)", "8,973", "4,243,680.65", "1,014,023.42", "583,245.00", "515,200.00", "-84,421.58", "-9.41"],
            ["Gurugram (Night)", "5,239", "2,469,618.56", "590,355.05", "340,535.00", "515,200.00", "-265,379.95", "-50.65"],
            ["Hyderabad (Night)", "5,061", "2,420,228.80", "580,268.83", "328,965.00", "515,200.00", "-263,896.17", "-52.14"],
        ],
        widths=[34, 15, 23, 23, 23, 21, 23, 20],
        aligns=["L", "R", "R", "R", "R", "R", "R", "R"],
        font_size=6.8,
    )
    pdf.para("*City night orders share equal ₹515,200 fixed store overhead (4 stores x 56 nights x ₹2,300), summing identically to ₹2,060,800.00. "
             "Hyderabad has the worst per-order loss (-₹52.14/order) due to lowest night density (22.59 orders/store-night = ₹101.80 store cost/order), whereas Gurugram has the worst total loss (-₹265,379.95).")
    pdf.add_chart(charts["ue"], "Figure 2: Night vs Day per-order contribution margin bridge and hour-band profitability.", width_mm=168)
    pdf.add_chart(charts["city"], "Figure 3: Four-city night profitability comparison (per-order vs aggregate INR losses).", width_mm=164)

    pdf.heading_1("7. Randomized Experiment Readout & Novelty Decay (M4)", toc_recorder)
    pdf.para(
        "Allocation & Randomization: 42,000 customers assigned on 2026-09-28 (21,098 free_delivery vs 20,902 control; SRM binomial p = 0.3413; city chi-sq p = 0.4925). "
        "All pre-launch covariate SMDs satisfy |SMD| < 0.031 (pre-GMV SMD=-0.0061, pre-orders SMD=-0.0021). Delivery fee compliance was 100.0% across all 29,343 night orders."
    )
    pdf.table(
        ["Outcome (ITT N=42,000)", "Control", "Free Delivery", "Abs Diff [95% CI]", "Rel Lift", "Raw p", "Holm Adj p"],
        [
            ["Night Orders / User (Primary)", "0.6501", "0.7467", "+0.0966 [+0.0671, +0.1265]", "+14.86%", "9.999e-5", "Primary"],
            ["Night Conversion Rate", "21.18%", "21.53%", "+0.35 pp [-0.43, +1.14]", "+1.67%", "0.3773", "0.3773 (NS)"],
            ["ITT Gross Night GMV / User", "₹308.51", "₹355.09", "+₹46.57 [+32.14, +61.48]", "+15.10%", "9.999e-5", "4.000e-4"],
            ["Variable CM / User", "+₹40.30", "+₹27.82", "-₹12.48 [-14.14, -10.78]", "-30.96%", "9.999e-5", "4.000e-4"],
            ["Cond. Night AOV (Desc.)", "₹474.54", "₹475.54", "+₹0.99 [-4.26, +6.10]", "+0.21%", "0.7091", "Descriptive"],
            ["Variable CM / Order (Desc.)", "+₹61.99", "+₹37.26", "-₹24.73 [-25.87, -23.61]", "-39.89%", "—", "Descriptive"],
        ],
        widths=[42, 18, 22, 42, 16, 19, 23],
        aligns=["L", "R", "R", "R", "R", "R", "R"],
        font_size=6.8,
    )
    pdf.add_chart(CHARTS_DIR / "05_variable_cm_per_user.png", "Figure 4: Free delivery destroyed -₹12.48 variable CM/user despite higher frequency.", width_mm=152)
    pdf.add_chart(CHARTS_DIR / "08_novelty_interaction_plot.png", "Figure 5: Eight-week novelty decay (Treatment lift fell from +36.57% in Wk 1 to -0.03% in Wk 8).", width_mm=158)

    pdf.heading_1("8. Customer Intelligence & 28-Day Historical Forecast (Bonus)", toc_recorder)
    pdf.para(
        "Day/Night Customer Overlap: Night buyers (8,968 users) placed 3.4391 daytime orders/user (86.31% daytime conversion) vs 3.4373 daytime orders/user (86.62% conversion) for non-night buyers (33,032 users). "
        "Night ordering does not generate a meaningful daytime spillover (observational only). 85.72% of night buyers placed >=2 night orders, and 925 high-frequency night buyers (>=6 orders) generated 6,140 night orders."
    )
    pdf.para(
        "Historical Demand Forecast (Cutoff: 2026-11-22; Horizon: 2026-11-23 to 2026-12-20): Selected Seasonal Naive (Lag-7) won rolling-origin 4-fold backtesting (MAE 18.64, RMSE 24.96, WAPE 3.66%, MASE 0.707) over NegBin GLM (4.31% WAPE), Poisson GLM (4.32%), and DoW Mean (4.55%). "
        "Projected 28-day demand = 14,152 orders (Bengaluru 4,892 | Mumbai 4,444 | Gurugram 2,476 | Hyderabad 2,340) with cumulative path 80% PI [13,974.0, 14,329.0] and 95% PI [13,873.0, 14,423.0]. "
        "Limitation: Short 56-day post-launch training history excludes seasonal peaks and assumes unchanged pricing."
    )
    pdf.add_chart(charts["forecast"], "Figure 6: Historical 28-day night demand projection (cutoff 2026-11-22) with simulated uncertainty bands.", width_mm=164)

    pdf.heading_1("9. Live Dashboard & Ask Zippto AI (M5 & Phase 7)", toc_recorder)
    pdf.para(
        "Nine interactive modules built in React + TypeScript + Recharts over FastAPI with synchronized global filters (Since Launch vs 16 Wks, City, Week, Hour Band, Experiment Group) "
        "and Ask Zippto AI running 11 Pydantic-allowlisted deterministic analytics tools (AI_PROVIDER=none). Verified clean across 54 backend pytest cases, 0 oxlint errors, and live headless Chrome inspection."
    )
    pdf.add_chart(SCREENSHOTS_DIR / "01_overview_desktop.png", "Figure 7: Live Dashboard — Executive Overview (Desktop 1440x900).", width_mm=158)
    pdf.add_chart(SCREENSHOTS_DIR / "18_assistant_chat_desktop.png", "Figure 8: Live Ask Zippto AI — Evidence-Grounded Hyderabad Margin Analysis & Inline Chart.", width_mm=158)

    pdf.heading_1("10. Pilot Sensitivity Scenarios (Scenarios A, B & C)", toc_recorder)
    pdf.para(
        "Operational proposals (MOV fee thresholds, rider payout cuts, store consolidation) are modeled below as sensitivity hypotheses using the validated financial engine—NOT as proven optimal actions:"
    )
    pdf.table(
        ["Sensitivity Scenario", "Scope / Assumption", "Impact vs Baseline (-₹631.5K)", "Unverified Operational Caveats"],
        [
            ["Scenario A: MOV >= ₹650", "5,221 historical orders (17.79% night orders, 31.85% GMV)", "Segment avg var CM +₹130.69/ord (+₹119.18 if waived)", "Descriptive historical slice only; no causal basket elasticity"],
            ["Scenario A: MOV >= ₹500", "10,772 historical orders (36.71% night orders, 54.46% GMV)", "Segment avg var CM +₹98.64/ord (+₹87.09 if waived)", "Descriptive historical slice only; no causal basket elasticity"],
            ["Scenario B: Rider ₹58 -> ₹50", "Assumes -₹8/order rider cost across 29,343 orders", "Saves ₹234,744.00; total night CM -₹396,769 (-₹13.52/ord)", "Assumes rider supply & 80.31% on-time SLA stay intact"],
            ["Scenario B: Rider ₹58 -> ₹46", "Assumes -₹12/order rider cost across 29,343 orders", "Saves ₹352,116.00; total night CM -₹279,397 (-₹9.52/ord)", "Assumes rider supply & 80.31% on-time SLA stay intact"],
            ["Scenario C: Stores 4 -> 2 (Hyd & Gur)", "Halves Hyd+Gur fixed costs (₹1,030.4K -> ₹515.2K)", "Theoretical savings ₹515,200; Hyd -₹1.24, Gur -₹1.49/ord", "Assumes serviceable demand, 2-store absorption, constant rider cost & zero added capacity cost"],
        ],
        widths=[36, 46, 50, 50],
        aligns=["L", "L", "L", "L"],
        font_size=6.8,
    )

    pdf.heading_1("11. AI Judgment, Documented Error & Limitations (M7)", toc_recorder)
    pdf.para(
        "Where AI Helped & How Checked: AI assisted in scaffolding ingestion pipelines, SQL drafts, vectorized bootstraps, UI views, and tool routing; all outputs were cross-verified via SQL vs Pandas tie-outs, 54 pytest tests, and manual financial checks. "
        "Real Documented Mistake Corrected: In Phase 6, cumulative 28-day prediction intervals initially summed daily endpoint quantiles ([12,734.0, 15,609.0] 95% PI), erroneously assuming +1.0 correlation across days. "
        "Phase 7 pre-flight audit replaced this with empirical percentiles across 4,000 full simulated 28-day paths ([13,873.0, 14,423.0]). Runtime assistant discloses AI_PROVIDER=none (deterministic_tools_only) and PostgreSQL auth pending."
    )

    pdf.heading_1("12. Appendix — Verified SQL Queries (Q01–Q12)", toc_recorder)
    sql_files = sorted(SQL_DIR.glob("q*.sql"))
    for sf in sql_files:
        pdf.code_block(f"SQL File: analytics/sql/{sf.name}", sf.read_text(encoding="utf-8"))


def generate_final_report_pdf(out_path: Path, charts: Dict[str, Path]) -> Tuple[int, List[Tuple[str, int]]]:
    # Pass 1: discover exact TOC page numbers
    pass1 = MasterReportPDF(orientation="P", unit="mm", format="A4")
    _register_fonts(pass1)
    pass1.set_margins(14, 16, 14)
    pass1.set_auto_page_break(True, margin=16)
    pass1.alias_nb_pages()
    toc_recorded: List[Tuple[str, int]] = []
    _render_master_body(pass1, charts, toc_pages=None, toc_recorder=toc_recorded)

    # Pass 2: render final PDF with exact page numbers in TOC
    pass2 = MasterReportPDF(orientation="P", unit="mm", format="A4")
    _register_fonts(pass2)
    pass2.set_margins(14, 16, 14)
    pass2.set_auto_page_break(True, margin=16)
    pass2.alias_nb_pages()
    _render_master_body(pass2, charts, toc_pages=toc_recorded, toc_recorder=None)
    pass2.output(str(out_path))
    return pass2.page_no(), toc_recorded


def build_submission_directory() -> None:
    """Populate clean consolidated submission/ folder directly from verified reports & PDFs."""
    copies = [
        (REPORTS_DIR / "Zippto_Night_Owl_Final_Report.pdf", SUBMISSION_DIR / "Zippto_Night_Owl_Final_Report.pdf"),
        (REPORTS_DIR / "CFO_Decision_Memo.pdf", SUBMISSION_DIR / "CFO_Decision_Memo.pdf"),
        (REPORTS_DIR / "CFO_Decision_Memo.md", SUBMISSION_DIR / "CFO_Decision_Memo.md"),
        (REPORTS_DIR / "12_questions_answers.md", SUBMISSION_DIR / "12_Questions_Answers.md"),
        (REPORTS_DIR / "12_questions_answers.csv", SUBMISSION_DIR / "12_Questions_Answers.csv"),
        (DOCS_DIR / "data_quality_report.md", SUBMISSION_DIR / "Data_Quality_Report.md"),
        (REPORTS_DIR / "unit_economics.md", SUBMISSION_DIR / "Unit_Economics_Report.md"),
        (REPORTS_DIR / "experiment_analysis.md", SUBMISSION_DIR / "Experiment_Analysis.md"),
        (REPORTS_DIR / "AI_Judgment_Report.md", SUBMISSION_DIR / "AI_Judgment_Report.md"),
    ]
    for src, dst in copies:
        shutil.copy2(src, dst)

    # Combined validated Forecasting_Report.md
    fc_summary = (REPORTS_DIR / "forecast_summary.md").read_text(encoding="utf-8")
    fc_method = (REPORTS_DIR / "forecasting_methodology.md").read_text(encoding="utf-8")
    fc_combined = (
        f"{fc_summary.strip()}\n\n---\n\n{fc_method.strip()}\n"
    )
    (SUBMISSION_DIR / "Forecasting_Report.md").write_text(fc_combined, encoding="utf-8")

    # Submission_Readme.md
    readme = """# Zippto Night Owl — Consolidated Submission Package

**Submission Date:** 2026-12-26  
**Public Hosting / Repository Status:** Prepared for public GitHub (`zippto-night-owl`), Vercel frontend, and Render backend + Managed PostgreSQL (`docs/deployment_guide.md`). Live public URLs remain pending user GitHub/Vercel/Render authentication and provisioning—no fabricated links are listed.  
**Production Database Status:** Strict PostgreSQL 18 configuration active in `APP_ENV=production` (`SQLite` fallback disabled). Automated local verification runs against reconciled `local_sqlite_test_db` because local PostgreSQL password authentication is pending.  
**Ask Zippto AI Provider Mode:** `AI_PROVIDER=none` (`deterministic_tools_only` — all 11 allowlisted analytical tools operational without external LLM inference).

## Key Verified Findings
- **Night Profitability:** `-₹21.52/order` (`-₹631,513.43` total across `29,343` orders) vs `+₹97.17/order` (`+₹14,030,313.76`) daytime; worst city per order is **Hyderabad (`-₹52.14/order`)** and worst total loss is **Gurugram (`-₹265,379.95`)**.
- **Free-Delivery Experiment:** `+14.86%` frequency lift (`0.7467` vs `0.6501`, `p = 0.0001`), flat conversion (`+0.35 pp`, `p = 0.3773`), **`-₹12.48` variable CM/assigned user** (`p = 0.0004`), and Week 8 novelty decay to `-0.03%` (`p = 0.994`).
- **Retention & Demand:** `85.72%` (`7,687 / 8,968`) night repeat rate; historical 28-day forecast `14,152` orders (`cutoff 2026-11-22`, 95% path PI `[13,873.0, 14,423.0]`).

## Package Contents
- `Zippto_Night_Owl_Final_Report.pdf` & `CFO_Decision_Memo.pdf` (1-page A4 brief)
- `CFO_Decision_Memo.md`, `12_Questions_Answers.md/.csv`, `Data_Quality_Report.md`, `Unit_Economics_Report.md`, `Experiment_Analysis.md`, `AI_Judgment_Report.md`, `Forecasting_Report.md`

## Dataset Reproducibility & Verification Commands
```powershell
python scripts/download_dataset.py
cd backend
python -m pytest -v
python scripts/generate_final_report.py
python scripts/security_and_secrets_scan.py
```
"""
    (SUBMISSION_DIR / "Submission_Readme.md").write_text(readme, encoding="utf-8")


def main() -> None:
    charts = generate_supporting_charts()
    cfo_pdf = REPORTS_DIR / "CFO_Decision_Memo.pdf"
    cfo_pages = generate_cfo_memo_pdf(cfo_pdf)

    master_pdf = REPORTS_DIR / "Zippto_Night_Owl_Final_Report.pdf"
    master_pages, toc = generate_final_report_pdf(master_pdf, charts)

    build_submission_directory()
    print(f"CFO_MEMO_PDF_PAGES={cfo_pages} ({cfo_pdf})")
    print(f"FINAL_REPORT_PDF_PAGES={master_pages} ({master_pdf})")
    print(f"TOC_ENTRIES={len(toc)}")
    print(f"SUBMISSION_FILES={len(list(SUBMISSION_DIR.iterdir()))}")


if __name__ == "__main__":
    main()
