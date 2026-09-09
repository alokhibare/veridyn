import json
import os
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, status, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.dataset import (
    AnalysisResultResponse,
    AnalysisRunResponse,
    DatasetDashboardResponse,
    DatasetDocumentResponse,
    DatasetSampleListResponse,
    DatasetSampleResponse,
    DatasetSampleSummaryResponse,
    DocumentRegionResponse,
    EvidenceSignalResponse,
)
from app.services.auth import UserRecord, require_admin
from app.services.dataset import (
    create_dataset_sample_record,
    delete_dataset_sample_record,
    get_dataset_dashboard_stats,
    get_dataset_sample_detail,
    list_dataset_samples,
)
from app.services.storage import save_uploaded_dataset_file
from app.services.evaluation import run_dataset_evaluation

router = APIRouter(prefix="/dataset", tags=["dataset"], dependencies=[Depends(require_admin)])


@router.get("/dashboard", response_model=DatasetDashboardResponse)
async def get_dashboard(
    db: Session = Depends(get_db),
    _: UserRecord = Depends(require_admin),
) -> DatasetDashboardResponse:
    stats = get_dataset_dashboard_stats(db)
    return DatasetDashboardResponse(**stats)


@router.post("/samples", response_model=DatasetSampleResponse, status_code=201)
async def upload_dataset_sample(
    document_type: Annotated[str, Form()],
    label: Annotated[Literal["Genuine", "Manipulated", "Reference", "Unknown"], Form()],
    severity: Annotated[Literal["None", "Low", "Medium", "High", "Critical"], Form()] = "None",
    file: Annotated[UploadFile, File()] = None,
    categories: Annotated[str | None, Form()] = None,  # JSON array string or comma separated
    regions: Annotated[str | None, Form()] = None,        # JSON array string of regions
    notes: Annotated[str | None, Form()] = None,
    current_user: UserRecord = Depends(require_admin),
    db: Session = Depends(get_db),
) -> DatasetSampleResponse:
    if not file:
        raise HTTPException(status_code=400, detail="A document file is required for dataset sample upload.")

    # Save file safely
    file_name, storage_path, size_bytes, content_bytes, content_hash = await save_uploaded_dataset_file(file)

    # Parse categories JSON or comma list
    cat_list: list[str] = []
    if categories:
        try:
            parsed = json.loads(categories)
            if isinstance(parsed, list):
                cat_list = [str(x) for x in parsed]
        except Exception:
            cat_list = [c.strip() for c in categories.split(",") if c.strip()]

    # Parse regions JSON
    regions_list: list[dict] = []
    if regions:
        try:
            parsed_r = json.loads(regions)
            if isinstance(parsed_r, list):
                regions_list = parsed_r
        except Exception:
            pass

    # Create DB record & run pipeline
    sample = create_dataset_sample_record(
        db,
        file_name=file_name,
        storage_path=storage_path,
        file_size_bytes=size_bytes,
        mime_type=file.content_type or "application/octet-stream",
        content_hash=content_hash,
        content_bytes=content_bytes,
        document_type=document_type,
        label=label,
        severity=severity,
        categories=cat_list,
        regions_json=regions_list,
        notes=notes,
        uploaded_by=current_user.username,
        user_role=current_user.role,
    )

    detail = get_dataset_sample_detail(db, str(sample.id))
    return _serialize_sample_detail(detail)


@router.get("/samples", response_model=DatasetSampleListResponse)
async def get_samples(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    search: Annotated[str | None, Query(max_length=64)] = None,
    document_type: Annotated[str | None, Query(max_length=64)] = None,
    label: Annotated[str | None, Query()] = None,
    category: Annotated[str | None, Query()] = None,
    severity: Annotated[str | None, Query()] = None,
    db: Session = Depends(get_db),
    _: UserRecord = Depends(require_admin),
) -> DatasetSampleListResponse:
    items, total = list_dataset_samples(
        db,
        page=page,
        page_size=page_size,
        search=search,
        document_type=document_type,
        label=label,
        category=category,
        severity=severity,
    )

    summaries = [
        DatasetSampleSummaryResponse(
            id=sample.id,
            file_name=sample.document.file_name if sample.document else "unknown",
            document_type=sample.document_type,
            label=sample.label,
            severity=sample.severity,
            content_hash=sample.document.content_hash if sample.document else "",
            file_size_bytes=sample.document.file_size_bytes if sample.document else 0,
            categories=[lbl.category for lbl in sample.manipulation_labels],
            created_at=sample.created_at,
        )
        for sample in items
    ]

    return DatasetSampleListResponse(items=summaries, page=page, page_size=page_size, total=total)


@router.get("/samples/{sample_id}", response_model=DatasetSampleResponse)
async def get_sample_by_id(
    sample_id: str,
    db: Session = Depends(get_db),
    _: UserRecord = Depends(require_admin),
) -> DatasetSampleResponse:
    detail = get_dataset_sample_detail(db, sample_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Dataset sample was not found.")
    return _serialize_sample_detail(detail)


@router.get("/samples/{sample_id}/file")
async def get_sample_file(
    sample_id: str,
    db: Session = Depends(get_db),
    _: UserRecord = Depends(require_admin),
):
    detail = get_dataset_sample_detail(db, sample_id)
    if not detail or not detail.document:
        raise HTTPException(status_code=404, detail="Dataset sample or file record not found.")

    storage_path = detail.document.storage_path
    if not os.path.exists(storage_path):
        raise HTTPException(status_code=404, detail="Stored document file not found on disk.")

    return FileResponse(
        path=storage_path,
        media_type=detail.document.mime_type or "application/octet-stream",
        filename=detail.document.file_name,
    )


@router.delete("/samples/{sample_id}", status_code=200)
async def delete_sample(
    sample_id: str,
    current_user: UserRecord = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    delete_dataset_sample_record(db, sample_id, actor_username=current_user.username, actor_role=current_user.role)
    return {"status": "deleted", "sample_id": sample_id}


def _serialize_sample_detail(sample) -> DatasetSampleResponse:
    latest_run_resp = None
    if sample.analysis_runs:
        latest_run = max(sample.analysis_runs, key=lambda r: r.created_at)
        latest_run_resp = AnalysisRunResponse(
            id=latest_run.id,
            run_type=latest_run.run_type,
            status=latest_run.status,
            risk_score=latest_run.risk_score,
            risk_level=latest_run.risk_level,
            created_at=latest_run.created_at,
            results=[
                AnalysisResultResponse(
                    id=res.id,
                    module_name=res.module_name,
                    status=res.status,
                    score=res.score,
                    findings=res.findings,
                )
                for res in latest_run.results
            ],
            evidence_signals=[
                EvidenceSignalResponse(
                    id=sig.id,
                    signal_key=sig.signal_key,
                    severity=sig.severity,
                    message=sig.message,
                    details=sig.details,
                )
                for sig in latest_run.evidence_signals
            ],
        )

    return DatasetSampleResponse(
        id=sample.id,
        document_type=sample.document_type,
        label=sample.label,
        severity=sample.severity,
        notes=sample.notes,
        uploaded_by=sample.uploaded_by,
        created_at=sample.created_at,
        updated_at=sample.updated_at,
        document=DatasetDocumentResponse(
            id=sample.document.id,
            file_name=sample.document.file_name,
            file_size_bytes=sample.document.file_size_bytes,
            mime_type=sample.document.mime_type,
            content_hash=sample.document.content_hash,
            created_at=sample.document.created_at,
        ),
        categories=[lbl.category for lbl in sample.manipulation_labels],
        regions=[
            DocumentRegionResponse(
                id=reg.id,
                region_name=reg.region_name,
                x=reg.x,
                y=reg.y,
                width=reg.width,
                height=reg.height,
                notes=reg.notes,
            )
            for reg in sample.regions
        ],
        latest_analysis=latest_run_resp,
    )


@router.post("/evaluation/run", status_code=201)
async def execute_dataset_evaluation(
    run_name: Annotated[str, Form()] = "Evaluation Run",
    document_type_filter: Annotated[str | None, Form()] = None,
    db: Session = Depends(get_db),
    _: UserRecord = Depends(require_admin),
):
    """Triggers evaluation run against stored dataset samples and generates metrics."""
    eval_run = run_dataset_evaluation(db, run_name=run_name, document_type_filter=document_type_filter)
    return {
        "id": str(eval_run.id),
        "run_name": eval_run.run_name,
        "sample_count": eval_run.sample_count,
        "genuine_count": eval_run.genuine_count,
        "manipulated_count": eval_run.manipulated_count,
        "tp": eval_run.tp,
        "tn": eval_run.tn,
        "fp": eval_run.fp,
        "fn": eval_run.fn,
        "accuracy": eval_run.accuracy,
        "precision": eval_run.precision,
        "recall": eval_run.recall,
        "f1_score": eval_run.f1_score,
        "metrics": eval_run.metrics_json,
        "created_at": eval_run.created_at.isoformat() if eval_run.created_at else None,
    }


@router.get("/evaluation/runs")
async def list_evaluation_runs(
    db: Session = Depends(get_db),
    _: UserRecord = Depends(require_admin),
):
    """Returns saved evaluation runs history."""
    from sqlalchemy import select
    from app.db.models import DatasetEvaluationRun
    runs = db.scalars(select(DatasetEvaluationRun).order_by(DatasetEvaluationRun.created_at.desc())).all()
    return [
        {
            "id": str(r.id),
            "run_name": r.run_name,
            "analyzer_versions": r.analyzer_versions,
            "sample_count": r.sample_count,
            "tp": r.tp,
            "tn": r.tn,
            "fp": r.fp,
            "fn": r.fn,
            "accuracy": r.accuracy,
            "precision": r.precision,
            "recall": r.recall,
            "f1_score": r.f1_score,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in runs
    ]


@router.get("/evaluation/runs/{run_id}")
async def get_evaluation_run_detail(
    run_id: str,
    db: Session = Depends(get_db),
    _: UserRecord = Depends(require_admin),
):
    """Returns full metrics and breakdown details of a specific evaluation run."""
    import uuid
    from app.db.models import DatasetEvaluationRun
    try:
        run_uuid = uuid.UUID(run_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid evaluation run ID format.")

    r = db.get(DatasetEvaluationRun, run_uuid)
    if not r:
        raise HTTPException(status_code=404, detail="Evaluation run not found.")

    return {
        "id": str(r.id),
        "run_name": r.run_name,
        "dataset_filter": r.dataset_filter,
        "analyzer_versions": r.analyzer_versions,
        "configuration": r.configuration,
        "sample_count": r.sample_count,
        "genuine_count": r.genuine_count,
        "manipulated_count": r.manipulated_count,
        "tp": r.tp,
        "tn": r.tn,
        "fp": r.fp,
        "fn": r.fn,
        "accuracy": r.accuracy,
        "precision": r.precision,
        "recall": r.recall,
        "f1_score": r.f1_score,
        "metrics": r.metrics_json,
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }

