import uuid
from sqlalchemy.orm import Session
from app.db.models import AnalysisResult, AnalysisRun, EvidenceSignal
from app.services.forensic.schemas import AggregatedAnalysisResult


def persist_forensic_analysis_run(
    db: Session,
    dataset_sample_id: uuid.UUID,
    aggregated_result: AggregatedAnalysisResult,
    run_type: str = "FINE_GRAINED_PIPELINE",
) -> AnalysisRun:
    """Persists aggregated multi-signal forensic analysis results into the database."""
    run = AnalysisRun(
        dataset_sample_id=dataset_sample_id,
        run_type=run_type,
        status="COMPLETED",
        risk_score=float(aggregated_result.risk_score),
        risk_level=aggregated_result.risk_level,
    )
    db.add(run)
    db.flush()

    for module_name, sig in aggregated_result.signals.items():
        result = AnalysisResult(
            analysis_run_id=run.id,
            module_name=module_name,
            status=sig.status,
            score=sig.score,
            findings={
                "explanation": sig.explanation,
                "method": sig.method,
                "supporting_region": sig.supporting_region.model_dump() if hasattr(sig.supporting_region, "model_dump") else sig.supporting_region,
                "details": sig.details,
            },
        )
        db.add(result)

        if sig.status in {"failed", "warning"}:
            ev = EvidenceSignal(
                analysis_run_id=run.id,
                signal_key=module_name,
                severity="HIGH" if (sig.score or 0) >= 40 else "MEDIUM",
                message=sig.explanation,
                details=sig.details,
            )
            db.add(ev)

    db.commit()
    db.refresh(run)
    return run
