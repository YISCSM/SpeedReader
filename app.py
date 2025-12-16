import time
import random
import pandas as pd
import streamlit as st

st.set_page_config(page_title="One-Liner Reading Test", page_icon="📖", layout="centered")

# -----------------------------
# Question generator (random, negations, cause/effect, similar distractors)
# -----------------------------
SUBJECTS = ["the door", "the payment", "the alert", "the meeting", "the shipment", "the login", "the upload"]
TRIGGERS = ["badge", "code", "keycard", "token", "receipt", "signature", "approval"]
QUALS = ["blue", "green", "valid", "expired", "signed", "unsigned", "complete", "incomplete"]
REASONS = ["battery", "network", "printer", "server", "router", "sensor", "file"]
ACTIONS = ["opens", "is delayed", "fires", "starts", "arrives", "fails", "succeeds"]

def _shuffle_options(rng, options, correct_text):
    options = options[:]  # copy
    rng.shuffle(options)
    correct_idx = options.index(correct_text)
    return options, correct_idx

def template_unless_not_open(rng):
    subj = rng.choice(["the door", "the gate", "the account"])
    trig = rng.choice(TRIGGERS)
    needed = rng.choice(["valid", "blue", "signed"])
    sentence = f"Unless the {trig} is {needed}, {subj} will not open."
    question = f"When will {subj} open?"
    correct = f"Only if the {trig} is {needed}"
    options = [
        correct,
        f"Only if the {trig} is not {needed}",
        f"Whenever the {trig} is used (any type)",
        f"Only if the {trig} is {needed} OR missing"
    ]
    options, idx = _shuffle_options(rng, options, correct)
    return sentence, question, options, idx

def template_if_not_then_delay(rng):
    subj = rng.choice(["the payment", "the shipment", "the report"])
    trig = rng.choice(["signature", "approval", "receipt"])
    sentence = f"If the {trig} is not present, {subj} is delayed."
    question = f"What must be true to avoid a delay?"
    correct = f"The {trig} is present"
    options = [
        correct,
        f"The {trig} is not present",
        f"{subj} is delayed",
        f"The {trig} is present but ignored"
    ]
    options, idx = _shuffle_options(rng, options, correct)
    return sentence, question, options, idx

def template_not_because_not(rng):
    subj = rng.choice(["the alert", "the alarm", "the notification"])
    reason = rng.choice(REASONS)
    state = rng.choice(["charged", "connected", "configured"])
    # Double negation pattern
    sentence = f"{subj.capitalize()} did not trigger because the {reason} was not {state}."
    question = f"Why did {subj} not trigger?"
    correct = f"Because the {reason} was not {state}"
    options = [
        correct,
        f"Because the {reason} was {state}",
        f"Even though the {reason} was not {state}, it triggered",
        f"There is no stated reason"
    ]
    options, idx = _shuffle_options(rng, options, correct)
    return sentence, question, options, idx

def template_only_if(rng):
    subj = rng.choice(["the meeting", "the upload", "the login"])
    trig = rng.choice(TRIGGERS)
    needed = rng.choice(["valid", "complete", "signed"])
    sentence = f"{subj.capitalize()} succeeds only if the {trig} is {needed}."
    question = f"Which condition guarantees success?"
    correct = f"The {trig} is {needed}"
    options = [
        correct,
        f"The {trig} is not {needed}",
        f"Success happens regardless of the {trig}",
        f"The {trig} is {needed}, but success is still impossible"
    ]
    options, idx = _shuffle_options(rng, options, correct)
    return sentence, question, options, idx

def template_unless_then_action(rng):
    subj = rng.choice(["the shipment", "the payment", "the upload"])
    reason = rng.choice(["review", "audit", "check"])
    sentence = f"Unless the {reason} is completed, {subj} will not proceed."
    question = f"What must happen for {subj} to proceed?"
    correct = f"The {reason} is completed"
    options = [
        correct,
        f"The {reason} is not completed",
        f"{subj} proceeds automatically",
        f"The {reason} is completed but {subj} is blocked for that reason"
    ]
    options, idx = _shuffle_options(rng, options, correct)
    return sentence, question, options, idx

def template_if_and_not(rng):
    subj = rng.choice(["the door", "the account", "the upload"])
    trig1 = rng.choice(TRIGGERS)
    trig2 = rng.choice(["warning", "flag", "error"])
    needed = rng.choice(["valid", "signed", "complete"])
    sentence = f"{subj.capitalize()} works if the {trig1} is {needed} and no {trig2} appears."
    question = f"Which situation makes {subj} work?"
    correct = f"The {trig1} is {needed} and no {trig2} appears"
    options = [
        correct,
        f"The {trig1} is {needed} and a {trig2} appears",
        f"The {trig1} is not {needed} and no {trig2} appears",
        f"No {trig2} appears (regardless of {trig1})"
    ]
    options, idx = _shuffle_options(rng, options, correct)
    return sentence, question, options, idx

TEMPLATES = [
    template_unless_not_open,
    template_if_not_then_delay,
    template_not_because_not,
    template_only_if,
    template_unless_then_action,
    template_if_and_not,
]

def make_item(rng):
    fn = rng.choice(TEMPLATES)
    sentence, question, options, correct_idx = fn(rng)
    # Add a tiny extra twist sometimes to prevent pattern learning
    if rng.random() < 0.35:
        # Append a second clause that is irrelevant but plausible (noise)
        noise = rng.choice([
            "This is checked once per session.",
            "This rule applies on weekdays.",
            "The log stores the outcome.",
            "This is verified automatically."
        ])
        sentence = f"{sentence} {noise}"
    return {
        "sentence": sentence,
        "question": question,
        "options": options,
        "correct_idx": correct_idx
    }

# -----------------------------
# Scoring helpers (internal scale; not a population percentile)
# -----------------------------
def compute_grade(acc, avg_rt):
    # Quick, transparent thresholds. No “norms” claimed.
    if acc >= 0.9 and avg_rt <= 2.6:
        return "A"
    if acc >= 0.8 and avg_rt <= 3.2:
        return "B"
    if acc >= 0.7 and avg_rt <= 4.0:
        return "C"
    if acc >= 0.6:
        return "D"
    return "F"

def speed_score(avg_rt):
    # Map avg response time to [0,1]; faster -> higher.
    # 2s ~ strong; 6s ~ weak (for “fast reps”).
    if avg_rt <= 2.0:
        return 1.0
    if avg_rt >= 6.0:
        return 0.0
    return max(0.0, min(1.0, (6.0 - avg_rt) / 4.0))

def internal_percentile(acc, avg_rt):
    # Internal score, not population percentile.
    s = 0.7 * acc + 0.3 * speed_score(avg_rt)
    pct = int(round(100 * s))
    return max(1, min(99, pct)), s

# -----------------------------
# Session state
# -----------------------------
if "rng_seed" not in st.session_state:
    st.session_state.rng_seed = random.randint(1, 10_000_000)

if "in_set" not in st.session_state:
    st.session_state.in_set = False

if "set_size" not in st.session_state:
    st.session_state.set_size = 5

if "round_idx" not in st.session_state:
    st.session_state.round_idx = 0

if "current" not in st.session_state:
    st.session_state.current = None

if "round_start" not in st.session_state:
    st.session_state.round_start = None

if "lock_until" not in st.session_state:
    st.session_state.lock_until = None

if "results" not in st.session_state:
    st.session_state.results = []

def start_new_round():
    rng = random.Random(st.session_state.rng_seed + st.session_state.round_idx * 9973 + len(st.session_state.results) * 37)
    st.session_state.current = make_item(rng)
    st.session_state.round_start = time.time()

    # Anti-scan: brief lock based on sentence length (kept short for “fast reps”).
    sent_len = len(st.session_state.current["sentence"])
    min_lock = 0.9  # seconds
    per_char = 0.015  # seconds per char
    lock = min(2.2, min_lock + sent_len * per_char)
    st.session_state.lock_until = st.session_state.round_start + lock

def reset_set():
    st.session_state.in_set = False
    st.session_state.round_idx = 0
    st.session_state.current = None
    st.session_state.round_start = None
    st.session_state.lock_until = None
    st.session_state.results = []

# -----------------------------
# UI
# -----------------------------
st.title("📖 One-Liner Reading Test")
st.caption("5 fast reps per set • randomized wording • negations + cause/effect • similar distractors • speed vs accuracy")

colA, colB = st.columns([1, 1])
with colA:
    st.write("**Set size:**", st.session_state.set_size)
with colB:
    st.write("**Mode:** Streamlit Cloud compatible (no external files)")

top = st.container()

if not st.session_state.in_set:
    st.write("Press **Start Set**. Each rep is designed so skimming one keyword won’t reliably work.")
    c1, c2 = st.columns([1, 1])
    with c1:
        if st.button("Start Set", use_container_width=True):
            st.session_state.in_set = True
            st.session_state.round_idx = 0
            st.session_state.results = []
            start_new_round()
            st.rerun()
    with c2:
        if st.button("New Random Seed", use_container_width=True):
            st.session_state.rng_seed = random.randint(1, 10_000_000)
            st.success("Seed changed.")
    st.divider()

else:
    # Active set
    idx = st.session_state.round_idx + 1
    st.subheader(f"Rep {idx} / {st.session_state.set_size}")

    cur = st.session_state.current
    if cur is None:
        start_new_round()
        cur = st.session_state.current

    st.markdown("### Sentence")
    st.info(cur["sentence"])

    st.markdown("### Question")
    st.write(cur["question"])

    now = time.time()
    locked = now < (st.session_state.lock_until or now)
    remaining = (st.session_state.lock_until - now) if locked else 0.0

    if locked:
        st.caption(f"Answer options unlock in **{remaining:.1f}s** (anti-scan).")

    # Use a stable key per rep
    choice_key = f"choice_{st.session_state.round_idx}"
    if choice_key not in st.session_state:
        st.session_state[choice_key] = None

    choice = st.radio(
        "Choose one:",
        options=cur["options"],
        index=None,
        key=choice_key,
        disabled=locked,
        label_visibility="visible",
    )

    col1, col2, col3 = st.columns([1, 1, 1])

    with col1:
        submit = st.button("Submit", use_container_width=True, disabled=locked or (choice is None))
    with col2:
        skip = st.button("Skip (counts wrong)", use_container_width=True, disabled=locked)
    with col3:
        quit_set = st.button("End Set", use_container_width=True)

    if quit_set:
        st.session_state.in_set = False
        st.session_state.current = None
        st.rerun()

    if submit or skip:
        end_t = time.time()
        rt = max(0.0, end_t - (st.session_state.round_start or end_t))

        correct_text = cur["options"][cur["correct_idx"]]
        chosen = choice if not skip else "SKIP"
        correct = (chosen == correct_text)

        # Optional skip penalty to discourage it (keeps “fast reps” honest)
        if skip:
            rt += 2.0

        st.session_state.results.append({
            "rep": idx,
            "correct": correct,
            "rt_sec": round(rt, 3),
            "chosen": chosen,
            "answer": correct_text,
            "sentence": cur["sentence"],
            "question": cur["question"],
        })

        # Advance
        st.session_state.round_idx += 1
        st.session_state.current = None
        st.session_state.round_start = None
        st.session_state.lock_until = None

        if st.session_state.round_idx >= st.session_state.set_size:
            st.session_state.in_set = False
        else:
            start_new_round()

        st.rerun()

# -----------------------------
# Results view (after set)
# -----------------------------
if (not st.session_state.in_set) and st.session_state.results:
    st.divider()
    st.header("Results")

    df = pd.DataFrame(st.session_state.results)
    acc = df["correct"].mean()
    avg_rt = df["rt_sec"].mean()

    grade = compute_grade(acc, avg_rt)
    pct, composite = internal_percentile(acc, avg_rt)

    m1, m2, m3 = st.columns([1, 1, 1])
    m1.metric("Accuracy", f"{acc*100:.0f}%")
    m2.metric("Avg time / rep", f"{avg_rt:.2f}s")
    m3.metric("Grade", grade)

    st.caption(f"Internal percentile score: **{pct}** (computed from accuracy + speed on an internal scale; not population-normed).")

    # Speed vs accuracy chart (per rep)
    plot_df = df.copy()
    plot_df["rep"] = plot_df["rep"].astype(int)
    plot_df = plot_df.sort_values("rep").set_index("rep")

    st.subheader("Speed by rep")
    st.line_chart(plot_df["rt_sec"])

    st.subheader("Rep breakdown")
    show_cols = ["rep", "correct", "rt_sec", "chosen", "answer"]
    st.dataframe(df[show_cols], use_container_width=True, hide_index=True)

    with st.expander("Review sentences (what you saw)"):
        for row in st.session_state.results:
            st.markdown(f"**Rep {row['rep']}** — {'✅' if row['correct'] else '❌'} — {row['rt_sec']}s")
            st.write(row["sentence"])
            st.write(f"Q: {row['question']}")
            st.write(f"Chosen: {row['chosen']}")
            st.write(f"Correct: {row['answer']}")
            st.write("---")

    colx, coly = st.columns([1, 1])
    with colx:
        if st.button("Run Another Set", use_container_width=True):
            # keep seed unless user changes it
            st.session_state.in_set = True
            st.session_state.round_idx = 0
            st.session_state.results = []
            start_new_round()
            st.rerun()
    with coly:
        if st.button("Reset", use_container_width=True):
            reset_set()
            st.rerun()
