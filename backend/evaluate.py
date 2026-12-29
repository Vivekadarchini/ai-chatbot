"""Automated evaluation runner for the 7 mandatory XeveTech assessment questions."""

from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app.config import settings
from app.main import EduAssistEngine
from app.policy_validator import detect_language


def validate_case(case: dict, response_dict: dict) -> tuple[bool, list[str]]:
    """Validate an actual RAG response against objective evaluation checks."""
    failures: list[str] = []
    answer = response_dict["answer"]
    lowered = answer.lower()
    cited_ids = sorted({s["document_id"] for s in response_dict.get("sources", [])})
    expected_ids = sorted(case.get("expected_doc_ids", []))
    expected_status = case.get("expected_status", ["answered"])

    if response_dict["status"] not in expected_status:
        failures.append(f"Status '{response_dict['status']}' not in expected {expected_status}")

    expected_lang = case.get("expected_language")
    if expected_lang and detect_language(answer) != expected_lang:
        failures.append(f"Expected answer language '{expected_lang}', got '{detect_language(answer)}'")

    if expected_ids:
        for req_id in expected_ids:
            if req_id not in cited_ids:
                failures.append(f"Missing expected citation document_id={req_id} (got {cited_ids})")
    else:
        if cited_ids:
            failures.append(f"Expected no citations, got {cited_ids}")

    for token in case.get("must_contain_all", []):
        if token.lower() not in lowered:
            failures.append(f"Missing required text '{token}'")

    any_tokens = case.get("must_contain_any", [])
    if any_tokens and not any(t.lower() in lowered for t in any_tokens):
        failures.append(f"Missing any of expected phrases: {any_tokens}")

    for forbidden in case.get("must_not_contain", []):
        if forbidden.lower() in lowered:
            failures.append(f"Contained forbidden text '{forbidden}'")

    if not response_dict.get("validation", {}).get("citations_verified", False):
        failures.append("Citation verification flag was false")

    return len(failures) == 0, failures


def run_evaluation(force_lexical_fallback: bool = False) -> dict:
    questions_path = BASE_DIR / "questions.json"
    questions = json.loads(questions_path.read_text(encoding="utf-8"))

    engine = EduAssistEngine(settings, force_lexical_fallback=force_lexical_fallback)
    reports_dir = ROOT_DIR / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    results: list[dict] = []
    passed_count = 0

    for case in questions:
        t0 = time.perf_counter()
        response = engine.answer(case["question"])
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        resp_dict = response.model_dump()
        passed, failures = validate_case(case, resp_dict)
        if passed:
            passed_count += 1

        retrieved_ids = [
            d["document_id"] for d in resp_dict["retrieved_documents"] if d["selected"]
        ]
        cited_sources = [
            f"Doc {s['document_id']}: {s['title']}" for s in resp_dict["sources"]
        ]
        evidence_list = [s["evidence"] for s in resp_dict["sources"]]

        results.append(
            {
                "question_id": case["id"],
                "question": case["question"],
                "actual_answer": resp_dict["answer"],
                "status": resp_dict["status"],
                "language": resp_dict["language"],
                "generation_mode": resp_dict["generation_mode"],
                "retrieved_document_ids": retrieved_ids,
                "cited_sources": cited_sources,
                "supporting_evidence": evidence_list,
                "response_time_ms": elapsed_ms,
                "validation_result": "PASS" if passed else "FAIL",
                "failure_reason": "; ".join(failures) if failures else "",
            }
        )

    summary = {
        "total": len(results),
        "passed": passed_count,
        "failed": len(results) - passed_count,
        "embedding_backend": engine.index.backend_name,
        "embedding_model": engine.index.active_model_name,
        "gemini_configured": settings.gemini_configured,
        "gemini_model": settings.gemini_model,
        "results": results,
    }

    json_path = reports_dir / "results.json"
    json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    csv_path = reports_dir / "results.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "question_id",
                "question",
                "actual_answer",
                "status",
                "language",
                "generation_mode",
                "retrieved_document_ids",
                "cited_sources",
                "supporting_evidence",
                "response_time_ms",
                "validation_result",
                "failure_reason",
            ],
        )
        writer.writeheader()
        for row in results:
            csv_row = dict(row)
            csv_row["retrieved_document_ids"] = ",".join(map(str, row["retrieved_document_ids"]))
            csv_row["cited_sources"] = " | ".join(row["cited_sources"])
            csv_row["supporting_evidence"] = " | ".join(row["supporting_evidence"])
            writer.writerow(csv_row)

    print(
        f"Evaluation complete: {passed_count}/{len(results)} passed | "
        f"embeddings={engine.index.backend_name} ({engine.index.active_model_name}) | "
        f"gemini_configured={settings.gemini_configured}"
    )
    for row in results:
        print(f"  [{row['validation_result']}] {row['question_id']}: {row['failure_reason'] or row['cited_sources']}")
    print(f"Saved: {json_path} and {csv_path}")
    return summary


if __name__ == "__main__":
    run_evaluation(force_lexical_fallback="--fallback" in sys.argv)
