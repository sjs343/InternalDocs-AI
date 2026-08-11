"""Lightweight RAG evaluation: measures retrieval hit-rate against a small
hand-written golden set (question -> expected source document), independent
of how good the generated answer text reads. Most fresher RAG projects skip
this step entirely — it's what separates "I built a demo" from "I can tell
you whether my retrieval actually works."

Knowledge Base names are only unique per-owner (not globally) now that the
app has multi-user auth, so this script needs to know *whose* Knowledge
Bases to evaluate against. Run inside the backend container, after signing
up and uploading the sample-docs/ files to matching Knowledge Bases (HR,
IT, Engineering, Finance) via that account:

    docker compose exec backend python -m app.eval.evaluate_retrieval --email you@example.com
"""

import argparse

from sqlalchemy import select

from app.db.models import KnowledgeBase, User
from app.db.session import SessionLocal
from app.services.embeddings import embed_query
from app.services.retrieval import hybrid_search

TOP_K = 4

GOLDEN_SET = [
    {
        "kb": "HR",
        "question": "How many annual leave days do employees get?",
        "expected_file": "hr_leave_policy.pdf",
    },
    {
        "kb": "HR",
        "question": "What happens if I take sick leave for more than 2 days?",
        "expected_file": "hr_leave_policy.pdf",
    },
    {
        "kb": "IT",
        "question": "How do I reset my password?",
        "expected_file": "it_setup_guide.txt",
    },
    {
        "kb": "IT",
        "question": "How long does a new laptop request take?",
        "expected_file": "it_setup_guide.txt",
    },
    {
        "kb": "Engineering",
        "question": "What should I do if the payments service returns errors?",
        "expected_file": "engineering_runbook.docx",
    },
    {
        "kb": "Finance",
        "question": "When is the Independence Day holiday?",
        "expected_file": "finance_holiday_calendar.xlsx",
    },
]


def run(owner_email: str) -> None:
    db = SessionLocal()
    hits = 0
    evaluated = 0
    try:
        owner = db.execute(select(User).where(User.email == owner_email)).scalar_one_or_none()
        if owner is None:
            print(f"No user found with email '{owner_email}'. Sign up with that email first.")
            return

        for case in GOLDEN_SET:
            kb = db.execute(
                select(KnowledgeBase).where(
                    KnowledgeBase.owner_id == owner.id, KnowledgeBase.name == case["kb"]
                )
            ).scalar_one_or_none()
            if kb is None:
                print(f"SKIP  [{case['kb']}] Knowledge Base not found for this user — upload sample docs first")
                continue

            query_embedding = embed_query(case["question"])
            results = hybrid_search(db, kb.id, case["question"], query_embedding, TOP_K)
            retrieved_files = {document.filename for _, document in results}

            evaluated += 1
            hit = case["expected_file"] in retrieved_files
            hits += hit
            status = "HIT " if hit else "MISS"
            print(
                f"{status} [{case['kb']}] '{case['question']}' "
                f"-> expected {case['expected_file']}, got {sorted(retrieved_files)}"
            )

        if evaluated:
            print(f"\nRetrieval hit-rate: {hits}/{evaluated} ({hits / evaluated:.0%})")
        else:
            print("\nNo golden-set cases could be evaluated — no matching Knowledge Bases found.")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True, help="Email of the account that owns the sample Knowledge Bases")
    args = parser.parse_args()
    run(args.email)
