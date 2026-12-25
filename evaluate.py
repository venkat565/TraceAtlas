"""Small deterministic retrieval benchmark. Relevance is passage-level."""
from pathlib import Path
from engine import Library

CASES = [
    ("What is the database recovery time objective?", "Database recovery"),
    ("How long are database backups retained?", "Backup retention"),
    ("What percentage of traffic goes to canary deployments?", "Canary rollout"),
    ("When is rollback mandatory?", "Rollback"),
    ("Who approves emergency access?", "Emergency access"),
    ("How long are audit logs kept?", "Audit logs"),
    ("Who posts status updates?", "Incident communications"),
    ("When are postmortems published?", "Postmortems"),
    ("When do temporary privleges expire?", "Emergency access"),
    ("What is the backup retenton schedule?", "Backup retention"),
    ("How often does the team test restoring data?", "Backup retention"),
    ("Who owns incident follow-up reports?", "Postmortems"),
]
UNKNOWN = ["What is the travel budget?", "How do I order pizza?", "Who approves payroll?"]


def benchmark():
    lib = Library(":memory:")
    lib.update([(p.name, p.read_text(encoding="utf-8-sig")) for p in Path("sample").glob("*.md")])
    print("| Method | Hit@1 | Hit@3 | MRR@3 | Unknown rejected |")
    print("|---|---:|---:|---:|---:|")
    for mode in ("bm25", "vector", "hybrid"):
        ranks = []
        for q, label in CASES:
            hits = lib.index.search(q, mode, 3)
            ranks.append(next((i for i, h in enumerate(hits, 1) if h["section"] == label), 0))
        n = len(ranks)
        rejected = sum(not lib.index.search(q, mode) for q in UNKNOWN)
        print(f"| {mode} | {ranks.count(1)/n:.2f} | {sum(bool(r) for r in ranks)/n:.2f} "
              f"| {sum(1/r for r in ranks if r)/n:.2f} | {rejected}/{len(UNKNOWN)} |")


    lib.db.close()


if __name__ == "__main__":
    benchmark()
