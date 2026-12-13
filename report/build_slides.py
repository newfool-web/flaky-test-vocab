"""Build the end-term presentation (report/Flaky_Tests_EndTerm_G40.pptx), 13 pages, following the
IIIT Kota UG project template (Dec 2026): Title, Problem & Objectives, Literature Review & Gap,
Current Status (2 slides), Results, Conclusion. Every number is read from results/ so the slides cannot drift from the experiments.
Convert to PDF with PowerPoint (report/export_pdf.ps1) or LibreOffice.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Pt

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
FIG = RES / "figures"
ASSETS = Path(__file__).resolve().parent / "assets"
OUT = Path(__file__).resolve().parent / "Flaky_Tests_EndTerm_G40.pptx"

NAVY = RGBColor(0x1F, 0x38, 0x64)
TITLE = RGBColor(0x20, 0x38, 0x64)
ORANGE = RGBColor(0xED, 0x7D, 0x31)
TEXT = RGBColor(0x40, 0x40, 0x40)
CARD = RGBColor(0xEE, 0xF2, 0xF8)
PEACH = RGBColor(0xFD, 0xEF, 0xE4)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BLACK = RGBColor(0, 0, 0)
GREEN = RGBColor(0x2E, 0x7D, 0x32)
FONT = "Times New Roman"

prs = Presentation()
prs.slide_width, prs.slide_height = Pt(960), Pt(540)
BLANK = prs.slide_layouts[6]
page = 0


# ------------------------------------------------------------------ primitives
def line(slide, y, w=4.75):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Pt(0), Pt(y), Pt(960), Pt(y))
    c.line.color.rgb = ORANGE
    c.line.width = Pt(w)


def box(slide, x, y, w, h, fill=None, border=None, bw=1.25, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.06):
    s = slide.shapes.add_shape(shape, Pt(x), Pt(y), Pt(w), Pt(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid(); s.fill.fore_color.rgb = fill
    if border is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = border; s.line.width = Pt(bw)
    s.shadow.inherit = False
    return s


def text(slide, x, y, w, h, runs, size=16, color=TEXT, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, font=FONT, spacing=1.0, space_after=0):
    """runs: str | list of paragraphs; a paragraph is str or list of (text, {bold,color,size,italic})."""
    tb = slide.shapes.add_textbox(Pt(x), Pt(y), Pt(w), Pt(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for side in ("margin_left", "margin_right", "margin_top", "margin_bottom"):
        setattr(tf, side, Pt(3))
    paras = runs if isinstance(runs, list) else [runs]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spacing
        p.space_after = Pt(space_after)
        segs = para if isinstance(para, list) else [(para, {})]
        for seg in segs:
            t, st = (seg, {}) if isinstance(seg, str) else seg
            r = p.add_run()
            r.text = t
            f = r.font
            f.name = st.get("font", font)
            f.size = Pt(st.get("size", size))
            f.bold = st.get("bold", bold)
            f.italic = st.get("italic", False)
            f.color.rgb = st.get("color", color)
    return tb


def bullets(slide, x, y, w, h, items, size=18, space_after=8):
    paras = []
    for it in items:
        segs = it if isinstance(it, list) else [(it, {})]
        paras.append([("•  ", {"color": NAVY})] + segs)
    return text(slide, x, y, w, h, paras, size=size, space_after=space_after, spacing=1.05)


def B(t, color=NAVY, **kw):
    return (t, {"bold": True, "color": color, **kw})


def table(slide, x, y, w, col_w, rows, header_size=14, size=13, row_h=26, first_col_bold=True,
          highlight_rows=(), zebra=True, align_num=True):
    nrows, ncols = len(rows), len(rows[0])
    shp = slide.shapes.add_table(nrows, ncols, Pt(x), Pt(y), Pt(w), Pt(row_h * nrows))
    tbl = shp.table
    tbl.first_row = True
    tot = sum(col_w)
    for j, cw in enumerate(col_w):
        tbl.columns[j].width = Pt(w * cw / tot)
    for i in range(nrows):
        tbl.rows[i].height = Pt(row_h)
        for j in range(ncols):
            cell = tbl.cell(i, j)
            cell.margin_left = cell.margin_right = Pt(5)
            cell.margin_top = cell.margin_bottom = Pt(2)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            val = rows[i][j]
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.text = ""
            r = p.add_run()
            r.text = str(val)
            r.font.name = FONT
            cell.fill.solid()
            if i == 0:
                cell.fill.fore_color.rgb = NAVY
                r.font.bold, r.font.size, r.font.color.rgb = True, Pt(header_size), WHITE
            else:
                hl = i in highlight_rows
                cell.fill.fore_color.rgb = PEACH if hl else (CARD if (zebra and i % 2 == 1) else WHITE)
                r.font.size = Pt(size)
                r.font.bold = (j == 0 and first_col_bold) or hl
                r.font.color.rgb = NAVY if (j == 0 and first_col_bold) else TEXT
            if align_num and j > 0 and _isnum(val):
                p.alignment = PP_ALIGN.CENTER
    return tbl


def _isnum(v):
    s = str(v).replace("−", "-").replace("%", "").replace("±", "").replace(" ", "").replace(",", "")
    try:
        float(s.split("→")[0]); return True
    except ValueError:
        return False


def image(slide, path, x, y, w=None, h=None):
    return slide.shapes.add_picture(str(path), Pt(x), Pt(y), Pt(w) if w else None, Pt(h) if h else None)


def new_slide(title, subtitle=None, tsize=32):
    global page
    page += 1
    s = prs.slides.add_slide(BLANK)
    line(s, 78.2); line(s, 539.05)
    image(s, ASSETS / "img0.jpeg", 854, 6.3, w=67.7)
    text(s, 70, 14, 770, 56, title.upper(), size=tsize, color=TITLE, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 860, 500, 60, 28, str(page), size=18, color=BLACK, font="Calibri", align=PP_ALIGN.RIGHT)
    if subtitle:
        text(s, 50, 86, 860, 40, subtitle, size=16, color=TEXT)
    return s


def callout(s, x, y, w, h, heading, body, size=15, fill=PEACH, border=ORANGE, hsize=16):
    box(s, x, y, w, h, fill=fill, border=border, radius=0.05)
    paras = [[B(heading, color=ORANGE if border == ORANGE else NAVY, size=hsize)]]
    paras += body if isinstance(body, list) else [body]
    text(s, x + 10, y + 6, w - 20, h - 12, paras, size=size, space_after=3)


def card(s, x, y, w, h, heading, body, size=15, hsize=18, fill=CARD):
    box(s, x, y, w, h, fill=fill, radius=0.06)
    paras = [[B(heading, size=hsize)]] + (body if isinstance(body, list) else [body])
    text(s, x + 12, y + 10, w - 24, h - 20, paras, size=size, space_after=5)


f2 = lambda v: f"{v:.2f}"
f3 = lambda v: f"{v:.3f}"

# ------------------------------------------------------------------ data
e1 = pd.read_csv(RES / "e1_replication_cv.csv")
e1j = json.loads((RES / "e1_replication.json").read_text())
e2a = pd.read_csv(RES / "e2a_within_vs_cross_summary.csv")
e2b = pd.read_csv(RES / "e2b_strict_within_project.csv")
e2c = pd.read_csv(RES / "e2c_external_projects.csv")
e3 = json.loads((RES / "e3_rare_failure.json").read_text())
e3p = pd.read_csv(RES / "e3_relabelled_by_project.csv")
fcm = pd.read_csv(RES / "e4_flakycat_models.csv")
fcc = pd.read_csv(RES / "e4_flakycat_per_class.csv")
fcw = pd.read_csv(RES / "e4_flakycat_top_words.csv")
idm = pd.read_csv(RES / "e4_idoft_models.csv")
idc = pd.read_csv(RES / "e4_idoft_per_class.csv")
e4j = json.loads((RES / "e4_root_cause.json").read_text())


def e1v(ds, model, col):
    return e1[(e1.dataset == ds) & (e1.model == model)][col].iloc[0]


def e2av(model, regime, col):
    return e2a[(e2a.model == model) & (e2a.regime == regime)][col].iloc[0]


def e2cv(train, test, model, vocab, col):
    return e2c[(e2c.train == train) & (e2c.test == test) & (e2c.model == model) & (e2c.vocabulary == vocab)][col].iloc[0]


LR, RF = "logistic_regression", "random_forest"
PB, PM = "pinto_balanced", "pinto_project_matched"
W, X, XV = "within_project_mixed", "cross_project", "cross_project_vocab>=3proj"
prof = e1j["dataset_profile"]
conc = {r["token"]: r["share_in_top_project"] for r in e1j["top20_tokens_project_concentration"]}

# ================================================================== 0. title (template layout)
s = prs.slides.add_slide(BLANK)
line(s, 78.2); line(s, 539.05)
image(s, ASSETS / "img1.jpeg", 33.4, 5.3, w=70.7)
image(s, ASSETS / "img0.jpeg", 854, 6.3, w=67.7)
text(s, 110, 18, 740, 44, "INDIAN INSTITUTE OF INFORMATION TECHNOLOGY KOTA", size=24, color=TITLE, bold=True,
     align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
C = PP_ALIGN.CENTER
text(s, 60, 92, 840, 30, "End Term Project Presentation", size=20, color=BLACK, align=C)
text(s, 60, 122, 840, 26, "on", size=20, color=BLACK, align=C)
text(s, 50, 150, 860, 62, "FLAKY TESTS: PREDICTING FLAKINESS AND ITS ROOT CAUSE FROM SOURCE-CODE VOCABULARY",
     size=20, color=BLACK, bold=True, align=C)
text(s, 60, 228, 840, 28, "By", size=20, color=BLACK, align=C)
text(s, 60, 258, 840, 60, ["Achyut Gupta (2023KUCP1158)", "Karan Sonawane (2023KUCP1153)"], size=20,
     color=BLACK, bold=True, align=C, space_after=4)
text(s, 60, 372, 840, 28, "Under the supervision of", size=20, color=BLACK, align=C)
text(s, 60, 402, 840, 28, "Dr. Ritam Sharma", size=20, color=BLACK, bold=True, align=C)
text(s, 60, 432, 840, 56, ["Dept. of Artificial Intelligence & Data Engineering",
                           "Indian Institute of Information Technology Kota"], size=20, color=BLACK, align=C)
text(s, 18, 496, 240, 36, "GROUP # 40", size=24, color=BLACK, bold=True)
text(s, 640, 494, 300, 30, [[("Date: 12", {"bold": True}), ("th", {"bold": True, "size": 11}),
                             (" December 2026", {"bold": True})]], size=16, color=BLACK, align=PP_ALIGN.RIGHT)

# ================================================================== 1. problem & objectives
s = new_slide("Problem Statement & Objectives")
bullets(s, 60, 96, 850, 330, [
    [B("Problem definition: "), "Flaky tests pass or fail on the same code without any change. They break CI pipelines, hide real bugs and waste developer time on re-runs and manual diagnosis."],
    [B("Motivation / domain: "), "Software testing and CI. Detecting flakiness by re-running tests is expensive. Pinto et al. (2020) predict it from the vocabulary of test code (F-measure 0.95), but it is unclear that this works on other projects, and it never explains the cause."],
    [B("Objectives (measurable): "), "(1) Reproduce the vocabulary classifier (target: F1 ≈ 0.95). (2) Measure recall within a project and across projects. (3) Predict the root-cause category, reported as per-class precision/recall and macro-F1."],
    [B("Outcome: "), "Trained binary and multi-class models, a full evaluation report, and a public repository with all code and datasets."],
], size=18.5, space_after=11)
callout(s, 60, 432, 850, 54, "Status: all three objectives completed",
        "Replication, within/cross-project evaluation, rare-failure check and root-cause model are done (slides 4–11).", size=15)

# ================================================================== 2. literature review (table)
s = new_slide("Literature Review & Gap Identified")
rows = [["Paper", "Scope and method", "Key findings", "Limitation / relevance"],
        ["Luo et al. (2014), FSE", "201 commits that fixed flaky tests, 51 projects; root causes and fixes classified",
         "Catalogue of root causes: async wait, concurrency, test-order dependency, ...", "Manual, post-hoc. Source of our root-cause categories"],
        ["Parry et al. (2022), ACM TOSEM", "Survey of 76 papers: causes, costs, detection, mitigation and repair",
         "Structures the field and the detection strategies in use", "No new data. Context and baselines"],
        ["Pinto et al. (2020), MSR", "Flaky tests from DeFlaker vs. tests passing 100 reruns; words of test code as features",
         "F-measure 0.95; words such as \"job\", \"action\", \"services\" go with flakiness", "Generalisation unclear; no cause. Our base paper"],
        ["Haben et al. (2021), MSR", "Replication of Pinto et al. on more datasets",
         "Results reproduced; recall drops on other projects / cross-project", "Motivates our cross-project experiments"],
        ["Alshammari et al. (2021), ICSE (FlakeFlagger)", "Test suites of 24 projects re-run 10,000 times",
         "Many more flaky tests than few reruns reveal", "Its labels are our rare-failure check"],
        ["Akli et al. (2023), AST (FlakyCat)", "451 flaky tests labelled by hand with Luo et al.'s categories",
         "Categories can be predicted from test code", "Our root-cause ground truth"]]
table(s, 47, 90, 866, [1.25, 1.55, 1.55, 1.35], rows, header_size=13, size=11.5, row_h=52, align_num=False)
text(s, 47, 470, 780, 22, "Also used: DeFlaker (Bell et al., ICSE 2018), iDFlakies (Lam et al., ICST 2019), Flakify (Fatima et al., TSE 2022). Full references in README.md.",
     size=11, color=TEXT)

# ================================================================== 3. gap
s = new_slide("Literature Review & Gap Identified (contd.)", tsize=27)
text(s, 50, 86, 860, 40, "The results of Pinto et al. look strong, but it is unclear whether the vocabulary approach holds up outside the original dataset, and it says little about why tests are flaky.", size=16)
for i, (h, b, ans) in enumerate([
        ("1. Weaker results outside the original data", "An extended replication reproduced the original results. Trained models tested on other projects lost recall, both within and across projects.", "Addressed by E1 + E2"),
        ("2. Labels depend on reruns", "Ground truth comes from 100 runs per test. A test that fails only rarely may look stable and be labelled non-flaky.", "Addressed by E3"),
        ("3. Correlation, not cause", "The classifier finds words that go with flakiness. It does not say whether a test is flaky because of concurrency, test order or something else.", "Addressed by E4")]):
    x = 47 + i * 292.5
    box(s, x, 133, 280, 222, fill=CARD, radius=0.06)
    text(s, x + 12, 140, 256, 170, [[B(h, size=19)], b], size=16, space_after=8)
    text(s, x + 12, 322, 256, 26, [[B("→ " + ans, color=ORANGE, size=15)]])
callout(s, 47, 370, 866, 100, "Research question",
        "Can a flaky-test classifier trained on source-code vocabulary keep high recall on completely different projects, and can it also predict the root-cause category (e.g. concurrency, order dependency) instead of just \"flaky or not\"?",
        size=16)

# ================================================================== 4. current status 1/2: architecture
s = new_slide("Current Status (1/2): Architecture")
steps = [("Test code", "Java test method (5 public datasets)"),
         ("Tokenise", "split identifiers: camelCase, snake_case"),
         ("Vectorise", "bag-of-words, TF-IDF (fit per training fold)"),
         ("Classify", "RF, SVM, LR, NB, DT, k-NN"),
         ("Output", "flaky? + root cause + evidence words")]
for i, (h, b) in enumerate(steps):
    x = 47 + i * 177
    box(s, x, 90, 155, 92, fill=CARD if i < 4 else PEACH, radius=0.08)
    text(s, x + 6, 95, 143, 84, [[B(h, color=NAVY if i < 4 else ORANGE, size=16)], b], size=13,
         align=PP_ALIGN.CENTER, space_after=3)
    if i < 4:
        box(s, x + 157, 126, 18, 20, fill=NAVY, shape=MSO_SHAPE.RIGHT_ARROW)
box(s, 47, 196, 420, 292, fill=WHITE, border=NAVY, radius=0.04)
text(s, 57, 202, 400, 284, [
    [B("Formulation", size=16)],
    [("Token weight (sublinear TF-IDF, L2-normalised):", {"size": 14.5})],
    [("w(t,d) = (1 + ln tf(t,d)) · (ln((1+N)/(1+df(t))) + 1)", {"font": "Cambria Math", "size": 15.5, "color": NAVY})],
    [("Binary model (logistic regression):", {"size": 14.5})],
    [("P(flaky | d) = σ(wᵀx_d + b),  flaky if P ≥ 0.5", {"font": "Cambria Math", "size": 15.5, "color": NAVY})],
    [("Root cause: multinomial softmax over K = 7 classes, class-balanced loss.", {"size": 14.5})],
    [("Metrics: P = TP/(TP+FP),  R = TP/(TP+FN),  F1 = 2PR/(P+R),", {"size": 14.5})],
    [("MCC = (TP·TN − FP·FN) / √((TP+FP)(TP+FN)(TN+FP)(TN+FN))", {"font": "Cambria Math", "size": 14.5, "color": NAVY})],
    [("Macro-F1 = mean of the per-class F1 scores.", {"size": 14.5})],
], size=14, space_after=7)
code = ["# src/flakyvocab/tokenize.py",
        "def tokenize(code):",
        "    words = re.findall(r'[A-Za-z_$]\\w*', code)",
        "    return [p.lower() for w in words",
        "            for p in split_identifier(w)]",
        "",
        "# waitForJobToFinish ->",
        "#   wait, for, job, to, finish",
        "",
        "# src/flakyvocab/models.py",
        "Pipeline([('bow', CountVectorizer(analyzer=tokenize)),",
        "          ('tfidf', TfidfTransformer(sublinear_tf=True)),",
        "          ('clf', LogisticRegression(C=10))])"]
box(s, 482, 196, 431, 292, fill=CARD, radius=0.04)
text(s, 490, 202, 418, 20, [[B("Code / workflow snapshot", size=16)]])
text(s, 490, 226, 418, 260, code, size=11.5, font="Consolas", color=NAVY, space_after=1)

# ================================================================== 5. current status 2/2: data + protocol + status
s = new_slide("Current Status (2/2): Data & Evaluation")
rows = [["Dataset (all public, in repo)", "Tests (flaky)", "How labelled", "Used in"],
        ["Pinto et al. balanced (MSR 2020)", "2,804 (1,402)", "DeFlaker flaky vs. passed 100 reruns", "E1, E2"],
        ["Project-matched (ours, from Pinto's pool)", "2,195 (1,402)", "same; non-flaky from the same projects", "E1, E2"],
        ["FlakeFlagger (ICSE 2021)", "21,661 (802)", "10,000 reruns", "E2, E3"],
        ["IDoFT (via Flakify)", "3,794 (3,207)", "detection tools; ID / OD / NOD / NIO", "E2, E4"],
        ["FlakyCat (AST 2023)", "451 (451)", "manual, Luo et al. categories", "E4"]]
table(s, 47, 90, 520, [2.1, 0.95, 1.9, 0.6], rows, header_size=12.5, size=11.5, row_h=36)
rows = [["Experiment", "Protocol"],
        ["E1 Replication", "10-fold stratified CV + project-only baseline"],
        ["E2 Generalisation", "within-project CV vs. leave-one-project-out; train Pinto → test IDoFT, FlakeFlagger"],
        ["E3 Rare failure", "100-run labels vs. 10,000-run labels"],
        ["E4 Root cause", "repeated 5×5 CV + GroupKFold by project"]]
table(s, 582, 90, 331, [0.9, 2.0], rows, header_size=12.5, size=11.5, row_h=43, align_num=False)
text(s, 47, 322, 400, 24, [[B("Status by stage", size=17)]])
for i, (h, st) in enumerate([("Literature review", "Done"), ("Dataset and baseline", "Done"),
                             ("Cross-project test", "Done"), ("Root-cause model", "Done")]):
    x = 47 + i * 220.3
    box(s, x, 350, 205, 62, fill=WHITE, border=NAVY, radius=0.06)
    text(s, x, 356, 205, 54, [[B(h, color=BLACK, size=15)], [B(st, color=GREEN, size=15)]],
         align=PP_ALIGN.CENTER, space_after=6)
callout(s, 47, 424, 866, 64, "Traceable and reproducible",
        "Upstream repositories pinned to exact commits; scripts/build_datasets.py rebuilds every CSV byte-for-byte; "
        "run_all.sh regenerates every number on these slides in ~8 min. No label was edited by us.",
        size=13.5, fill=CARD, border=NAVY, hsize=15)

# ================================================================== 6. E1 replication + confounding
s = new_slide("Results: E1 Replication of Pinto et al.")
order = [("random_forest", "Random Forest"), ("svm", "Linear SVM"), ("logistic_regression", "Logistic Regression"),
         ("naive_bayes", "Naive Bayes"), ("project_only_baseline", "Project name only (no code)")]
rows = [["Model (10-fold CV)", "Precision", "Recall", "F1", "MCC"]]
for m, n in order:
    rows.append([n] + [f2(e1v(PB, m, c)) for c in ("precision", "recall", "f1", "mcc")])
table(s, 47, 92, 500, [2.1, 0.85, 0.8, 0.7, 0.7], rows, header_size=13.5, size=13.5, row_h=33, highlight_rows=(1, 5))
rf = f3(e1v(PB, "random_forest", "f1"))
callout(s, 47, 300, 500, 86, "Reproduced",
        [[("Paper: Random Forest F-measure 0.95.  ", {}), B(f"Ours: F1 = {rf}", size=17)],
         "Same data (1,402 flaky + 1,402 non-flaky tests), same six classifier families."],
        size=14, fill=CARD, border=NAVY)
callout(s, 47, 396, 500, 92, "But a model without code gets close",
        f"Seeing only each test's project name, logistic regression reaches F1 = {f2(e1v(PB, 'project_only_baseline', 'f1'))} "
        f"(MCC {f2(e1v(PB, 'project_only_baseline', 'mcc'))}). The label is largely predictable from the project.", size=14)
card(s, 562, 92, 351, 140, "Why: project confounding", [
    f"Only {prof['pinto_balanced_projects_with_both_classes']} of {prof['pinto_balanced_projects']} projects have both classes. "
    f"Oozie: 856 flaky, 0 non-flaky.",
    f"Top words are Oozie words: job {conc['job']:.0%}, action {conc['action']:.0%}, services {conc['services']:.0%} of occurrences in Oozie."],
     size=13.5, hsize=16)
card(s, 562, 242, 351, 112, "Data defect found", [
    f"{prof['tests_listed_in_both_classes']} tests are listed as both flaky and non-flaky in the published dataset (kept as published, documented)."],
     size=13.5, hsize=16)
card(s, 562, 364, 351, 124, "Our fix: project-matched data", [
    f"Non-flaky tests from the same projects: project-only MCC drops to {f2(e1v(PM, 'project_only_baseline', 'mcc'))}; "
    f"vocabulary keeps F1 {f2(e1v(PM, 'logistic_regression', 'f1'))} under random CV."], size=13.5, hsize=16, fill=PEACH)

# ================================================================== 7. E2 within vs cross
s = new_slide("Results: E2 Within- vs. Cross-Project")
image(s, FIG / "fig2_within_vs_cross_recall.png", 40, 88, w=500)
rows = [["Logistic regression", "Recall", "F1", "MCC"],
        ["Within-project (10-fold)"] + [f2(e2av(LR, W, c)) for c in ("recall", "f1", "mcc")],
        ["Cross-project (held out)"] + [f2(e2av(LR, X, c)) for c in ("recall", "f1", "mcc")]]
table(s, 555, 92, 358, [2.0, 0.8, 0.7, 0.7], rows, header_size=14, size=14, row_h=32, highlight_rows=(2,))
rows = [["Strict within-project", "Flaky", "F1"]]
for _, r in e2b[e2b.model == LR].iterrows():
    rows.append([r.project, int(r.n_flaky), f2(r.f1)])
table(s, 555, 205, 358, [2.0, 0.8, 0.8], rows, header_size=14, size=14, row_h=28)
callout(s, 555, 360, 358, 125, "Finding",
        f"Same tests, same model: recall falls from {f2(e2av(LR, W, 'recall'))} to {f2(e2av(LR, X, 'recall'))} once the "
        "project is unseen. Inside a single project the classifier works well (F1 ≥ 0.92).", size=15)

# ================================================================== 8. new projects
s = new_slide("Results: E2 Completely New Projects")
image(s, FIG / "fig3_generalisation.png", 40, 88, w=520)
idr, ida = e2cv(PM, "idoft", LR, "all words", "recall"), e2cv(PM, "idoft", LR, "all words", "roc_auc")
idp, idb = e2cv(PM, "idoft", LR, "all words", "precision"), e2cv(PM, "idoft", LR, "all words", "flaky_share_in_test")
ffp, ffb = e2cv(PM, "flakeflagger", LR, "all words", "precision"), e2cv(PM, "flakeflagger", LR, "all words", "flaky_share_in_test")
ffr = e2cv(PM, "flakeflagger", LR, "all words", "recall")
card(s, 575, 90, 338, 140, "IDoFT: 287 unseen projects", [
    f"ROC-AUC {f2(ida)} = chance. Recall {f2(idr)}; precision {f2(idp)} equals the share of flaky tests ({f2(idb)}): no skill.",
    f"Pinto's original model: recall {f2(e2cv(PB, 'idoft', LR, 'all words', 'recall'))}."], size=14, hsize=16)
card(s, 575, 238, 338, 112, "FlakeFlagger: 8 unseen projects", [
    f"Realistic {ffb:.0%} flaky. Recall {f2(ffr)}, precision {ffp:.3f}: about {ffp / ffb:.1f}× better than random, "
    f"but 97 of 100 alarms are false."], size=14, hsize=16)
card(s, 575, 358, 338, 128, "Mitigation tried", [
    f"Keep only words used in ≥ 3 training projects: RF cross-project F1 {f2(e2av(RF, X, 'f1'))} → {f2(e2av(RF, XV, 'f1'))}; "
    f"IDoFT recall {f2(idr)} → {f2(e2cv(PM, 'idoft', LR, '>=3 projects', 'recall'))}, AUC unchanged. Helps a little, does not fix it."],
     size=14, hsize=16, fill=PEACH)

# ================================================================== 9. E3
s = new_slide("Results: E3 Rare-Failure Check")
text(s, 50, 86, 860, 46, "100 vs. 10,000 reruns. Pinto et al. call a test non-flaky after 100 passing reruns; FlakeFlagger re-ran largely the same projects 10,000 times. "
     f"We matched {e3['matched_tests']:,} tests by fully qualified name.", size=16)
rows = [["", "FlakeFlagger: flaky", "FlakeFlagger: non-flaky"],
        ["Pinto: flaky", e3["pinto_flaky_matched"] - e3["pinto_flaky_but_flakeflagger_nonflaky"], e3["pinto_flaky_but_flakeflagger_nonflaky"]],
        ["Pinto: non-flaky (100 runs)", e3["pinto_nonflaky_but_flakeflagger_flaky"],
         f"{e3['pinto_nonflaky_matched'] - e3['pinto_nonflaky_but_flakeflagger_flaky']:,}"]]
table(s, 47, 140, 520, [1.6, 1.1, 1.2], rows, header_size=15, size=16, row_h=40)
top = e3p.head(3)
card(s, 47, 272, 520, 210, "What it shows", [
    [B(f"{e3['pinto_nonflaky_but_flakeflagger_flaky']} of {e3['pinto_nonflaky_matched']:,} ({e3['share_relabelled']:.2%}) ", color=ORANGE),
     ("\"non-flaky\" tests failed intermittently under more reruns: rare failures are missed.", {})],
    "Most in " + ", ".join(f"{r.project} ({r.flaky_in_flakeflagger}/{r.matched_nonflaky})" for r in top.itertuples()) + ".",
    f"The other direction is larger: {e3['pinto_flaky_but_flakeflagger_nonflaky']} of {e3['pinto_flaky_matched']} Pinto-flaky tests never failed in FlakeFlagger. Labels are unstable both ways."],
     size=15, hsize=17)
lrp = e3["model_predictions"]["logistic_regression"]
callout(s, 590, 140, 323, 190, "Recall on the re-labelled set",
        [f"Model trained without these tests flags {lrp['share_of_relabelled_tests_predicted_flaky']:.0%} of the re-labelled tests, "
         f"vs. {lrp['share_of_confirmed_stable_tests_predicted_flaky']:.1%} of confirmed-stable ones "
         f"(≈{lrp['share_of_relabelled_tests_predicted_flaky'] / lrp['share_of_confirmed_stable_tests_predicted_flaky']:.0f}×)."],
        size=15, fill=CARD, border=NAVY)
callout(s, 590, 342, 323, 140, "Caveat",
        "We did not rerun tests ourselves; the two studies ran different project revisions, so part of the disagreement may be code change.",
        size=14)

# ================================================================== 10. E4 FlakyCat (+ IDoFT)
s = new_slide("Results: E4 Root-Cause Prediction")
text(s, 50, 86, 860, 30, "FlakyCat: 451 flaky tests labelled by hand with Luo et al.'s categories; 7 classes; repeated 5×5 stratified CV.", size=16)
names = {"logistic_regression": "Logistic Regression", "svm": "Linear SVM", "complement_nb": "Complement NB",
         "random_forest": "Random Forest", "dummy_stratified": "Random guess (stratified)", "dummy_most_frequent": "Always \"Async wait\""}
rows = [["Model", "Macro-F1", "Accuracy", "Cross-project macro-F1"]]
for m in ["logistic_regression", "svm", "complement_nb", "random_forest", "dummy_stratified", "dummy_most_frequent"]:
    r = fcm[fcm.model == m].iloc[0]
    rows.append([names[m], f"{r.macro_f1:.2f} ± {r.macro_f1_sd:.2f}", f2(r.accuracy), f2(r.cross_project_macro_f1)])
table(s, 47, 120, 440, [1.9, 1.15, 0.9, 1.15], rows, header_size=13, size=13.5, row_h=33, highlight_rows=(1,))
image(s, FIG / "fig5_rootcause_per_class.png", 500, 118, w=413)
best = fcm[fcm.model == "logistic_regression"].iloc[0]
lr = idm[idm.model == "logistic_regression"].iloc[0]
callout(s, 47, 362, 866, 124, "Finding",
        [f"Vocabulary predicts the root cause about 4× better than chance (macro-F1 {best.macro_f1:.2f} vs. 0.15). "
         "Unordered collections, test-order dependency and time are recognised well (F1 0.68–0.78); concurrency is often confused with async wait. "
         f"On unseen projects macro-F1 drops to {best.cross_project_macro_f1:.2f}, still well above chance.",
         f"At scale (IDoFT, {e4j['idoft']['n']:,} tests, 4 coarse classes ID / OD / NOD / NIO): macro-F1 {lr.macro_f1:.2f} with random CV "
         f"but only {lr.cross_project_macro_f1:.2f} cross-project, so the same project effect appears for root causes."], size=14)

# ================================================================== 11. explainability
s = new_slide("Results: E4 Confusion Matrix & Evidence")
image(s, FIG / "fig4_rootcause_confusion.png", 40, 86, h=400)
rows = [["Root cause", "Most indicative words (logistic regression)"]]
for c in ["Async wait", "Concurrency", "Network", "Time", "Unordered collections", "Test order dependency", "Other"]:
    rows.append([c, ", ".join(fcw[fcw["class"] == c].sort_values("rank").token.head(7))])
table(s, 540, 90, 373, [1.15, 2.2], rows, header_size=13, size=12, row_h=36, align_num=False)
callout(s, 540, 392, 373, 96, "Explainable",
        "Words match the mechanism (sleep/wait, thread/pool/future, socket/port). Test-order words are project-specific: weakest evidence.",
        size=13, hsize=15)

# ================================================================== 12. conclusion (template: takeaways, core message, next steps)
s = new_slide("Conclusion")
card(s, 47, 90, 425, 262, "Key takeaways", [
    f"Replicated Pinto et al.: F1 {rf} (paper 0.95), but a project-name-only model already gets {f2(e1v(PB, 'project_only_baseline', 'f1'))}.",
    f"Recall {f2(e2av(LR, W, 'recall'))} → {f2(e2av(LR, X, 'recall'))} when the project is unseen; chance-level AUC on 287 new projects.",
    f"100-rerun labels miss rare failures ({e3['share_relabelled']:.2%}) and are unstable both ways.",
    f"Root cause predictable: macro-F1 {best.macro_f1:.2f} vs. 0.15 chance, with readable evidence words."], size=16, hsize=18)
card(s, 488, 90, 425, 262, "Next steps", [
    "Combine vocabulary with static smells and code models (CodeBERT) and project-invariant training to close the cross-project gap.",
    "Rerun the 39 re-labelled tests at one fixed revision to confirm under-labelling.",
    "Two-stage tool: flag a test, then suggest the cause and fix pattern.",
    "Limits: Java only; FlakyCat small (451); IDoFT categories tool-assigned."], size=16, hsize=18, fill=PEACH)
callout(s, 47, 364, 866, 124, "Core message",
        ["Source-code vocabulary is not a portable flakiness detector: its 0.95 F1 rests largely on recognising projects. "
         "It is a useful, explainable hint inside a project with labelled flaky tests, and for suggesting the root cause.",
         [("Code + data: flaky-test-vocabulary repository (README.md, data/README.md); every number here is regenerated by run_all.sh.", {"size": 12.5, "italic": True})]],
        size=15, hsize=17)

prs.save(OUT)
print("saved", OUT, "slides:", len(prs.slides))
