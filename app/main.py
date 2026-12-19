from pathlib import Path

from fastapi import (
    BackgroundTasks,
    FastAPI,
    File,
    Form,
    HTTPException,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware

import logging
from datetime import date

from fastapi import HTTPException, Response, status

from app.agents.rag_pipeline import run_rag_pipeline
from app.analysis.financial_analyzer import (
    analyze_balance_sheet,
    analyze_cash_flow,
    analyze_financial_ratios,
    analyze_income_statement,
    analyze_segments,
    compare_companies,
    compare_periods,
    get_company_financial_overview,
)
from app.config import settings
from app.crud import (
    create_document_with_chunks,
    delete_document,
    delete_financial_document,
    get_all_documents,
    get_all_financial_documents,
    get_document,
    get_financial_document,
    get_financial_metrics,
    update_document,
)
from app.financial_processing import process_financial_document
from app.graph.workflow import research_graph
from app.schemas import (
    AskRequest,
    CompanyComparisonRequest,
    DocumentCreate,
    DocumentUpdate,
    PeriodComparisonRequest,
    SearchRequest,
    WorkflowResearchRequest,
)
from app.storage.factory import get_storage_service
from app.storage.service import store_financial_file
from app.validation import FALLBACK_ANSWER
from app.vector_store import (
    delete_document_embeddings,
    hybrid_search,
    resolve_and_hybrid_search,
    sync_postgres_chunks_to_qdrant,
)

logger = logging.getLogger(__name__)


app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


MAX_UPLOAD_SIZE = 20 * 1024 * 1024  # 20 MB

SUPPORTED_FINANCIAL_EXTENSIONS = {
    ".pdf",
    ".html",
    ".htm",
    ".xhtml",
    ".xml",
}


@app.get("/")
def root():
    return {
        "message": "LiveRAG API is running",
        "environment": settings.environment,
    }


# ---------------------------------------------------------------------
# General document endpoints
# ---------------------------------------------------------------------

@app.post("/documents")
def create_document_api(documents: DocumentCreate):
    result = create_document_with_chunks(
        documents.title,
        documents.source,
        documents.content,
    )

    if not result["duplicate"]:
        sync_postgres_chunks_to_qdrant()

    return result


@app.get("/documents")
def get_all_documents_api():
    return get_all_documents()


@app.get("/documents/{document_id}")
def get_document_api(document_id: int):
    document = get_document(document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    return {
        "id": document.id,
        "title": document.title,
        "source": document.source,
        "content": document.content,
    }


@app.put("/documents/{document_id}")
def document_update_api(
    documents: DocumentUpdate,
    document_id: int,
):
    document = get_document(document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    updated_document = update_document(
        document_id,
        documents.title,
        documents.source,
        documents.content,
    )

    sync_postgres_chunks_to_qdrant()

    return {
        "id": updated_document["id"],
        "title": updated_document["title"],
        "source": updated_document["source"],
        "content": updated_document["content"],
    }


@app.delete("/documents/{document_id}", status_code=204)
def document_delete_api(document_id: int):
    document = get_document(document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    delete_document(document_id)
    delete_document_embeddings(document_id)


# ---------------------------------------------------------------------
# Financial document and metrics endpoints
# ---------------------------------------------------------------------

@app.post("/financial-documents/upload")
async def upload_financial_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    company: str | None = Form(default=None),
    expected_cik: str | None = Form(default=None),
):
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is required.",
        )

    original_filename = file.filename.replace("\\", "/").rsplit("/", 1)[-1]
    extension = Path(original_filename).suffix.lower()

    if extension not in SUPPORTED_FINANCIAL_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file extension.",
        )

    if company is not None:
        company = company.strip() or None

        if company and len(company) > 255:
            raise HTTPException(
                status_code=400,
                detail="Company name cannot exceed 255 characters.",
            )

    if expected_cik is not None:
        expected_cik = expected_cik.strip() or None

        if expected_cik:
            if not expected_cik.isdigit() or len(expected_cik) > 10:
                raise HTTPException(
                    status_code=400,
                    detail="CIK must contain between 1 and 10 digits.",
                )

            expected_cik = expected_cik.zfill(10)

    content_parts = []
    total_size = 0

    try:
        while True:
            chunk = await file.read(1024 * 1024)

            if not chunk:
                break

            total_size += len(chunk)

            if total_size > MAX_UPLOAD_SIZE:
                raise HTTPException(
                    status_code=413,
                    detail="File exceeds the maximum upload size of 20 MB.",
                )

            content_parts.append(chunk)

    finally:
        await file.close()

    content = b"".join(content_parts)

    if not content:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty.",
        )

    if extension == ".pdf":
        if not content.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=400,
                detail="Invalid PDF file content.",
            )

        category = "pdf"
        file_type = "pdf"

    else:
        markup = content.lstrip(b"\xef\xbb\xbf \t\r\n")

        if not markup.startswith(b"<") or b"\x00" in content[:4096]:
            raise HTTPException(
                status_code=400,
                detail="Invalid XML/HTML financial document content.",
            )

        category = "sec"
        file_type = extension.lstrip(".")

    try:
        result = store_financial_file(
            file_content=content,
            original_filename=original_filename,
            file_type=file_type,
            category=category,
            company=company,
            expected_cik=expected_cik,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    if not result["duplicate"]:
        background_tasks.add_task(
            process_financial_document,
            result["id"],
        )

    return {
        "message": (
            "Financial document already exists."
            if result["duplicate"]
            else "Financial document uploaded successfully."
        ),
        "id": result["id"],
        "original_filename": result["original_filename"],
        "file_type": result["file_type"],
        "file_hash": result["file_hash"],
        "file_size": result["file_size"],
        "company": result["company"],
        "expected_cik": result["expected_cik"],
        "extraction_status": result["extraction_status"],
        "duplicate": result["duplicate"],
        "created_at": result["created_at"],
    }



@app.get("/financial-documents")
def list_financial_documents_api():
    return {
        "financial_documents": get_all_financial_documents(),
    }


@app.get("/financial-documents/{financial_document_id}")
def get_financial_document_api(financial_document_id: int):
    document = get_financial_document(financial_document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Financial document not found.",
        )

    return document


@app.get("/financial-documents/{financial_document_id}/status")
def get_financial_document_status_api(financial_document_id: int):
    document = get_financial_document(financial_document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Financial document not found.",
        )

    return {
        "financial_document_id": financial_document_id,
        "extraction_status": document.get("extraction_status"),
        "metrics_extraction_status": document.get("metrics_extraction_status"),
        "narrative_indexing_status": document.get("narrative_indexing_status"),
        "document_id": document.get("document_id"),
    }


@app.post("/financial-documents/{financial_document_id}/extract")
def extract_financial_document_api(financial_document_id: int):
    document = get_financial_document(financial_document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Financial document not found.",
        )

    try:
        result = process_financial_document(financial_document_id)
        return result
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.exception(
            "Financial extraction failed for financial_document_id=%s",
            financial_document_id,
        )
        raise HTTPException(
            status_code=500,
            detail="An error occurred during financial document extraction.",
        ) from exc


@app.get("/financial-documents/{financial_document_id}/metrics")
def get_financial_document_metrics_api(financial_document_id: int):
    document = get_financial_document(financial_document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Financial document not found.",
        )

    metrics = get_financial_metrics(source_document_id=financial_document_id)
    return {
        "financial_document_id": financial_document_id,
        "count": len(metrics),
        "metrics": metrics,
    }


@app.delete(
    "/financial-documents/{financial_document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_financial_document_api(financial_document_id: int):
    deleted = delete_financial_document(financial_document_id)

    if deleted is None:
        raise HTTPException(
            status_code=404,
            detail="Financial document not found.",
        )

    linked_document_id = deleted.get("document_id")
    if linked_document_id is not None:
        try:
            delete_document_embeddings(linked_document_id)
        except Exception:
            logger.warning(
                "Failed to delete vector embeddings for linked document_id=%s",
                linked_document_id,
                exc_info=True,
            )

    storage_path = deleted.get("storage_path")
    if storage_path:
        try:
            get_storage_service().delete_file(storage_path)
        except Exception:
            logger.warning(
                "Failed to delete stored file %s for financial_document_id=%s",
                storage_path,
                financial_document_id,
                exc_info=True,
            )

    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get(
    "/financial-documents/{financial_document_id}/validation"
)
def get_financial_document_validation_api(
    financial_document_id: int,
):
    document = get_financial_document(financial_document_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Financial document not found.",
        )

    validation_report = document.get(
        "statement_validation_report"
    )

    if validation_report is not None:
        report_status = "available"

    elif document["metrics_extraction_status"] in {
        "pending",
        "processing",
    }:
        report_status = "pending"

    elif document["metrics_extraction_status"] == "failed":
        report_status = "unavailable"

    else:
        report_status = "not_available"

    return {
        "financial_document_id": financial_document_id,
        "metrics_extraction_status": (
            document["metrics_extraction_status"]
        ),
        "report_status": report_status,
        "statement_validation_report": validation_report,
    }


@app.get("/financial-metrics")
def get_financial_metrics_api(
    company: str | None = None,
    metric: str | None = None,
    source_document_id: int | None = None,
    company_id: int | None = None,
):
    try:
        return get_financial_metrics(
            company=company,
            metric=metric,
            source_document_id=source_document_id,
            company_id=company_id,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


# ---------------------------------------------------------------------
# Search and question-answering endpoints
# ---------------------------------------------------------------------

@app.post("/search")
def search_api(request: SearchRequest):
    if not request.query.strip():
        raise HTTPException(
            status_code=400,
            detail="Query cannot be empty",
        )

    if not 1 <= request.limit <= 10:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 10",
        )

    has_filters = (
        request.company is not None
        or bool(request.periods)
        or request.allowed_document_ids is not None
    )

    resolution = None
    if has_filters:
        resolved = resolve_and_hybrid_search(
            query=request.query,
            limit=request.limit,
            company=request.company,
            periods=request.periods,
            allowed_document_ids=request.allowed_document_ids,
        )
        results = resolved.get("results", [])
        resolution = {
            "resolution_status": resolved.get("resolution_status"),
            "resolved_document_ids": resolved.get("resolved_document_ids", []),
            "message": resolved.get("message"),
        }
    else:
        results = hybrid_search(
            query=request.query,
            limit=request.limit,
        )

    response_payload = {
        "query": request.query,
        "results": [
            {
                "chunk_id": result["chunk_id"],
                "document_id": result["document_id"],
                "text": result.get("text", ""),
                "semantic_score": result["semantic_score"],
                "keyword_score": result["keyword_score"],
                "rrf_score": result["rrf_score"],
                "rerank_score": result["rerank_score"],
            }
            for result in results
        ],
    }
    if resolution is not None:
        response_payload["resolution"] = resolution

    return response_payload


@app.post("/ask")
def ask_api(request: AskRequest):
    if not request.question.strip():
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty",
        )

    if not 1 <= request.limit <= 10:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 10",
        )

    try:
        result = research_graph.invoke(
            {
                "question": request.question,
                "limit": request.limit,
            }
        )

        return {
            "question": request.question,
            "answer": result.get("answer", FALLBACK_ANSWER),
            "sources": result.get("sources", []),
        }

    except Exception as exc:
        logger.exception("Failed handling /ask request")
        raise HTTPException(
            status_code=500,
            detail="An error occurred while processing your question.",
        ) from exc


def _execute_research_pipeline(
    question: str,
    limit: int,
    max_retries: int,
):
    if not question.strip():
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty",
        )

    if not 1 <= limit <= 10:
        raise HTTPException(
            status_code=400,
            detail="Limit must be between 1 and 10",
        )

    if not 0 <= max_retries <= 3:
        raise HTTPException(
            status_code=400,
            detail="max_retries must be between 0 and 3",
        )

    try:
        return run_rag_pipeline(
            question,
            limit=limit,
            max_retries=max_retries,
        )
    except Exception as exc:
        logger.exception("Multi-agent RAG workflow execution failed")
        raise HTTPException(
            status_code=500,
            detail="An error occurred while executing the research workflow.",
        ) from exc


@app.post("/research/ask")
def research_ask_api(request: WorkflowResearchRequest):
    return _execute_research_pipeline(
        question=request.question,
        limit=request.limit,
        max_retries=request.max_retries,
    )


@app.post("/workflows/research")
def execute_research_workflow_api(request: WorkflowResearchRequest):
    return _execute_research_pipeline(
        question=request.question,
        limit=request.limit,
        max_retries=request.max_retries,
    )


# ---------------------------------------------------------------------
# Financial analysis endpoints
# ---------------------------------------------------------------------


def _run_financial_analysis(func, *args, **kwargs):
    try:
        result = func(*args, **kwargs)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Financial analysis call %s failed", func.__name__)
        raise HTTPException(
            status_code=500,
            detail="An error occurred during financial analysis.",
        ) from exc

    if isinstance(result, dict) and result.get("status") == "not_found":
        raise HTTPException(
            status_code=404,
            detail=result.get("message", "Financial data not found."),
        )

    return result


@app.get("/financial-analysis/{company}/overview")
def company_financial_overview_api(
    company: str,
    fiscal_year: int | None = None,
):
    if not company.strip():
        raise HTTPException(status_code=400, detail="Company cannot be empty")
    return _run_financial_analysis(
        get_company_financial_overview,
        company=company.strip(),
        fiscal_year=fiscal_year,
    )


@app.get("/financial-analysis/{company}/income-statement")
def company_income_statement_api(
    company: str,
    fiscal_year: int | None = None,
    fiscal_period: str | None = None,
    period_scope: str | None = None,
):
    if not company.strip():
        raise HTTPException(status_code=400, detail="Company cannot be empty")
    return _run_financial_analysis(
        analyze_income_statement,
        company=company.strip(),
        fiscal_year=fiscal_year,
        fiscal_period=fiscal_period,
        period_scope=period_scope,
    )


@app.get("/financial-analysis/{company}/balance-sheet")
def company_balance_sheet_api(
    company: str,
    fiscal_year: int | None = None,
    fiscal_period: str | None = None,
    instant_date: date | None = None,
):
    if not company.strip():
        raise HTTPException(status_code=400, detail="Company cannot be empty")
    return _run_financial_analysis(
        analyze_balance_sheet,
        company=company.strip(),
        fiscal_year=fiscal_year,
        fiscal_period=fiscal_period,
        instant_date=instant_date,
    )


@app.get("/financial-analysis/{company}/cash-flow")
def company_cash_flow_api(
    company: str,
    fiscal_year: int | None = None,
    fiscal_period: str | None = None,
    period_scope: str | None = None,
):
    if not company.strip():
        raise HTTPException(status_code=400, detail="Company cannot be empty")
    return _run_financial_analysis(
        analyze_cash_flow,
        company=company.strip(),
        fiscal_year=fiscal_year,
        fiscal_period=fiscal_period,
        period_scope=period_scope,
    )


@app.get("/financial-analysis/{company}/ratios")
def company_financial_ratios_api(
    company: str,
    fiscal_year: int | None = None,
    fiscal_period: str | None = None,
    period_scope: str | None = None,
):
    if not company.strip():
        raise HTTPException(status_code=400, detail="Company cannot be empty")
    return _run_financial_analysis(
        analyze_financial_ratios,
        company=company.strip(),
        fiscal_year=fiscal_year,
        fiscal_period=fiscal_period,
        period_scope=period_scope,
    )


@app.get("/financial-analysis/{company}/segments")
def company_segments_api(
    company: str,
    metric: str = "Revenue",
    fiscal_year: int | None = None,
    fiscal_period: str = "FY",
    period_scope: str | None = None,
):
    if not company.strip():
        raise HTTPException(status_code=400, detail="Company cannot be empty")
    if not metric.strip():
        raise HTTPException(status_code=400, detail="Metric cannot be empty")
    return _run_financial_analysis(
        analyze_segments,
        company=company.strip(),
        metric=metric.strip(),
        fiscal_year=fiscal_year,
        fiscal_period=fiscal_period,
        period_scope=period_scope,
    )


@app.post("/financial-analysis/compare-periods")
def compare_periods_api(request: PeriodComparisonRequest):
    if not request.company.strip() or not request.metric.strip():
        raise HTTPException(
            status_code=400,
            detail="Company and metric must be non-empty",
        )
    return _run_financial_analysis(
        compare_periods,
        company=request.company.strip(),
        metric=request.metric.strip(),
        periods=request.periods,
        period_scope=request.period_scope,
    )


@app.post("/financial-analysis/compare-companies")
def compare_companies_api(request: CompanyComparisonRequest):
    companies = [c.strip() for c in request.companies if c.strip()]
    metrics = [m.strip() for m in request.metrics if m.strip()]
    if not companies or not metrics:
        raise HTTPException(
            status_code=400,
            detail="At least one company and one metric are required",
        )
    return _run_financial_analysis(
        compare_companies,
        companies=companies,
        metrics=metrics,
        fiscal_year=request.fiscal_year,
        fiscal_period=request.fiscal_period,
        period_scope=request.period_scope,
    )
