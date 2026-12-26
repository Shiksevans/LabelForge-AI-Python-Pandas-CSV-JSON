"""Synthetic handbook v1 fixtures. Run from the repository root with python -m src.generate_expanded_dataset."""
import csv
import io
import json
import random
from collections import Counter
from itertools import product
from pathlib import Path

import pandas as pd

if __package__:
    from .schema_config import DEFAULT_ALLOWED
    from .validate_dataset import validate_dataframe
else:
    from schema_config import DEFAULT_ALLOWED
    from validate_dataset import validate_dataframe

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "expanded"
SEED = 6901
FIELDS = ("intent", "sentiment", "urgency", "review_required")
TARGET = dict(billing=240, technical_support=220, shipping=190,
              account_access=200, product_feedback=150)
# Each scenario carries its own sentiment, urgency and routing decision.
CASES = {
    "billing": (
        "monthly plan|annual subscription|storage upgrade|team plan|trial conversion|extra seat|premium plan|support package|family plan|starter subscription",
        "I paid online.|I used a debit card.|I paid through the mobile app.",
        """negative high human_review I'm worried about two identical charges for my {}.
neutral low no_review Where can I get a receipt for my {}?
mixed medium no_review The price of my {} is fair, but the invoice layout is confusing.
positive low no_review Thanks for making the renewal of my {} so easy.
negative high human_review The refund for my {} is overdue and I need the money back urgently.
neutral high human_review The payment screen froze. Can you confirm whether my {} payment went through?
negative medium no_review I'm frustrated that the receipt for my {} still hasn't arrived.
neutral low no_review Does the listed price of my {} include tax?
neutral medium human_review Please resend the missing invoice for my {} and update my profile address.
mixed high human_review The discount on my {} was great, but you charged me twice."""),
    "technical_support": (
        "dashboard|report editor|file viewer|search panel|calendar|settings page|project board|message inbox|analytics tab|document preview",
        "I'm using a tablet.|I'm on a laptop.|I'm using the desktop site.",
        """negative high human_review The {} crashes on every launch and our whole team is blocked.
neutral low no_review How do I open the {} in a separate window?
mixed medium no_review The {} looks great, but it takes a minute to load.
positive low no_review The fix worked perfectly and the {} opens instantly now.
negative medium no_review It's frustrating that the {} keeps losing my zoom setting.
neutral medium no_review The {} displays dates one day ahead. Can you check the time zone setting?
negative high human_review The {} freezes every time I save and I keep losing work. This is awful.
neutral low no_review Which browsers support the {}?
mixed medium no_review The {} loads quickly now, but the scroll bar still sticks.
negative medium no_review I'm annoyed that the {} flickers whenever I resize the window."""),
    "shipping": (
        "headset|keyboard|monitor|charger|backpack|desk lamp|phone case|camera|speaker|printer",
        "I chose standard delivery.|I requested express delivery.|I selected weekend delivery.",
        """negative high human_review Tracking says delivered, but my {} is missing. I'm worried.
neutral low no_review Where can I track my {}?
mixed medium no_review My {} arrived late, but the quality is excellent.
positive low no_review Thanks for delivering my {} ahead of schedule.
negative medium no_review I'm disappointed that my {} is still at the sorting depot past its due date.
neutral medium no_review The courier missed the delivery window for my {}. Can we reschedule?
negative high human_review My {} was marked delivered to the wrong building and I can't find it. I'm upset.
neutral low no_review Will I need to sign for my {}?
neutral medium human_review Please reschedule the missed delivery of my {} and correct the invoice.
mixed medium no_review The courier was helpful, but the box containing my {} arrived badly dented."""),
    "account_access": (
        "personal account|team profile|work account|family account|creator profile|student account|business account|administrator profile|store account|member profile",
        "I use the mobile app.|I use the website.|I usually sign in on a tablet.",
        """negative high human_review I'm worried someone else has signed in to my {}.
neutral low no_review Where can I update the display name on my {}?
mixed medium no_review The new layout is helpful, but editing my {} is confusing.
positive low no_review Verifying my {} was surprisingly easy. Thanks!
negative high human_review I've reset the password three times and still can't access my {}. I'm frustrated.
neutral high human_review I received a sign-in code for my {} without requesting one. Please investigate.
negative medium no_review Please stop sending promotional emails to my {}.
neutral low no_review How do I change the language on my {}?
positive low no_review Thanks for helping me regain access to my {} so quickly.
negative high human_review I'm alarmed that the recovery address on my {} changed without my permission."""),
    "product_feedback": (
        "color palette|navigation menu|compact layout|icon set|dark theme|home screen|toolbar|font selection|sidebar|welcome screen",
        "I use it every day.|I tried it during a demo.|I explored it after the update.",
        """neutral low no_review Could you offer more options for the {}?
positive low no_review I love the new {}. It makes everything easier to follow.
mixed low no_review The {} looks polished, but I preferred the old design.
positive low no_review The {} is exactly what I was hoping for.
negative medium no_review I find the {} so cluttered that routine tasks take longer.
neutral low no_review Would you consider adding a preview of the {}?
negative low no_review I dislike the new style of the {}.
positive low no_review Great work on the {}. It feels much more consistent.
mixed medium no_review The {} is beautiful, but it makes important controls harder to find.
neutral low no_review Is there a way to vote on future changes to the {}?"""),
}


def reference_rows(rng):
    rows = []
    for intent, (items, contexts, templates) in CASES.items():
        candidates = []
        for line, item, context in product(templates.splitlines(), items.split("|"), contexts.split("|")):
            sentiment, urgency, review, template = line.split(" ", 3)
            candidates.append(dict(text=template.format(item) + " " + context,
                                   intent=intent, sentiment=sentiment, urgency=urgency,
                                   review_required=review))
        rows.extend(rng.sample(candidates, TARGET[intent]))
    rng.shuffle(rows)
    if len({" ".join(r["text"].casefold().split()) for r in rows}) != 1000:
        raise ValueError("Duplicate messages or unexpected sample size")
    return [dict(record_id=f"LFX{i:04}", **row) for i, row in enumerate(rows, 1)]


def csv_bytes(rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8")


def build():
    rng = random.Random(SEED)
    reference = reference_rows(rng)
    source = [dict(record_id=r["record_id"], text=r["text"]) for r in reference]
    a, b = ([row.copy() for row in reference] for _ in range(2))
    final = [row.copy() for row in a]
    log = []
    # Disjoint rows and balanced perturbations by field and simulated reviewer.
    for n, i in enumerate(rng.sample(range(len(reference)), 300)):
        field = FIELDS[n % 4]
        reviewer = "A" if n % 8 < 4 else "B"
        target = a if reviewer == "A" else b
        expected = reference[i][field]
        target[i][field] = rng.choice(sorted(DEFAULT_ALLOWED[field] - {expected}))
        final[i][field] = expected
        log.append(dict(**source[i], field=field, annotator_a_label=a[i][field],
                        annotator_b_label=b[i][field], issue="label_disagreement",
                        adjudication_status="resolved", adjudicated_label=expected,
                        adjudication_rationale=f"Restore the scenario label after a simulated change to reviewer {reviewer}.",
                        reviewer="synthetic_reference_rule", decision_date="2026-12-26"))
    datasets = dict(reference_dataset=reference, reviewer_a=a, reviewer_b=b, adjudicated_dataset=final)
    for name, rows in datasets.items():
        report = validate_dataframe(pd.DataFrame(rows), allowed=DEFAULT_ALLOWED)
        if report["status"] != "PASS":
            raise ValueError((name, report["errors"]))
    differences = sum(x[f] != y[f] for x, y in zip(a, b) for f in FIELDS)
    summary = dict(seed=SEED, handbook="1.0", records=len(reference), labels=len(reference)*4,
                   disagreements=differences, agreement_percent=100*(4000-differences)/4000,
                   distributions={f: Counter(r[f] for r in reference) for f in FIELDS},
                   method="Synthetic templates with controlled label changes. No independent reviewers. Final labels restore the reference by design. Decision date is a fixed fixture.")
    files = {name + ".csv": csv_bytes(rows) for name, rows in datasets.items()}
    files["unlabeled_source.csv"] = csv_bytes(source)
    files["adjudication_log.csv"] = csv_bytes(log)
    files["dataset_summary.json"] = (json.dumps(summary, indent=2, sort_keys=True)+"\n").encode()
    return files


def write_files(folder=OUTPUT):
    files = build()
    folder.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        path = folder / name
        if path.exists() and path.read_bytes() != content:
            raise FileExistsError(f"Refusing to replace changed file: {path}")
    for name, content in files.items():
        path = folder / name
        if not path.exists():
            with path.open("xb") as handle:
                handle.write(content)
    return files


if __name__ == "__main__":
    print(write_files()["dataset_summary.json"].decode())
