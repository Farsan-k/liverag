from app.models import (
  Document,
  DocumentChunk,
  FinancialDocument,
  FinancialMetricRecord,
)
from app.database import SessionLocal
from sqlalchemy import select, func, delete, or_, case
from sqlalchemy.dialects.postgresql import insert
from app.chunking import create_text_chunks
from app.hashing import calculate_content_hash
import re
from app.company_identity import resolve_company


def create_document(title, source, content):
  content_hash = calculate_content_hash(content)

  with SessionLocal() as session:
      document = Document(
          title=title,
          source=source,
          content=content,
          content_hash=content_hash,
          document_key=f"content:{content_hash}",
      )

      session.add(document)
      session.commit()
      session.refresh(document)

  return document


def get_document(document_id):

  with SessionLocal() as session:

      query = select(Document).where(Document.id == document_id)

      result = session.execute(query)

      document = result.scalar_one_or_none()

  return document

def get_all_documents():
  with SessionLocal() as session:
      documents = session.execute(
          select(Document).order_by(Document.id)
      ).scalars().all()

      return [
          {
              "id": document.id,
              "title": document.title,
              "source": document.source,
              "content": document.content,
          }
          for document in documents
      ]


def update_document(document_id, title, source, content):
  with SessionLocal.begin() as session:
      query = select(Document).where(
          Document.id == document_id
      )

      document = session.execute(
          query
      ).scalar_one_or_none()

      if not document:
          return None

      if title is not None:
          document.title = title

      if source is not None:
          document.source = source

      if content is not None:

          # Financial PDF content must retain its page-aware
          # chunks and be updated through narrative indexing.
          if document.document_key.startswith("financial_pdf:"):
              raise ValueError(
                  "Financial PDF content must be updated "
                  "through the narrative indexing service."
              )

          new_content_hash = calculate_content_hash(content)

          document.content = content
          document.content_hash = new_content_hash
          document.document_key = f"content:{new_content_hash}"

          new_chunks = create_text_chunks(
              document.content,
              document_id=document.id,
          )

          for chunk in new_chunks:
              chunk["content_hash"] = calculate_content_hash(
                  chunk["text"]
              )

          if new_chunks:
              statement = insert(DocumentChunk).values(new_chunks)

              statement = statement.on_conflict_do_update(
                  constraint="uq_document_chunk_index",
                  set_={
                      "text": statement.excluded.text,
                      "content_hash": statement.excluded.content_hash,
                      "page_number": statement.excluded.page_number,
                  },
                  where=or_(
                      DocumentChunk.content_hash
                      != statement.excluded.content_hash,
                      DocumentChunk.page_number.is_distinct_from(
                          statement.excluded.page_number
                      ),
                  ),
              )

              session.execute(statement)

          new_chunk_count = len(new_chunks)

          session.query(DocumentChunk).filter(
              DocumentChunk.document_id == document.id,
              DocumentChunk.chunk_index >= new_chunk_count,
          ).delete(synchronize_session=False)

      session.flush()
      session.refresh(document)

      updated_document = {
          "id": document.id,
          "title": document.title,
          "source": document.source,
          "content": document.content,
      }

  return updated_document


def delete_document(document_id):
  with SessionLocal.begin() as session:
      query = select(Document).where(Document.id == document_id)
      document = session.execute(query).scalar_one_or_none()

      if not document:
          return False

      session.query(DocumentChunk).filter(
          DocumentChunk.document_id == document_id
      ).delete(synchronize_session=False)

      session.delete(document)

  return True


def save_document_chunks(chunks):
  if not chunks:
      return 0

  for chunk in chunks:
      chunk["content_hash"] = calculate_content_hash(
          chunk["text"]
      )

  with SessionLocal() as session:
      statement = insert(DocumentChunk).values(chunks)

      statement = statement.on_conflict_do_update(
          constraint="uq_document_chunk_index",
          set_={
              "text": statement.excluded.text,
              "content_hash": statement.excluded.content_hash,
              "page_number": statement.excluded.page_number,
          },
          where=or_(
              DocumentChunk.content_hash
              != statement.excluded.content_hash,
              DocumentChunk.page_number.is_distinct_from(
                  statement.excluded.page_number
              ),
          ),
      ).returning(DocumentChunk.id)

      updated_or_inserted_ids = (
          session.execute(statement).scalars().all()
      )

      session.commit()

  return len(updated_or_inserted_ids)


def insert_chunks_in_session(session, chunks):
  if not chunks:
      return 0

  for chunk in chunks:
      chunk["content_hash"] = calculate_content_hash(chunk["text"])

  statement = insert(DocumentChunk).values(chunks)

  statement = statement.on_conflict_do_nothing(
      constraint="uq_document_chunk_index"
  ).returning(DocumentChunk.id)

  inserted_ids = session.execute(statement).scalars().all()

  return len(inserted_ids)



def create_document_with_chunks(title, source, content):
  content_hash = calculate_content_hash(content)
  document_key = f"content:{content_hash}"

  with SessionLocal.begin() as session:
      statement = (
          insert(Document)
          .values(
              title=title,
              source=source,
              content=content,
              content_hash=content_hash,
              document_key=document_key,
          )
          .on_conflict_do_nothing(
              constraint="uq_documents_document_key"
          )
          .returning(Document.id)
      )

      document_id = session.execute(
          statement
      ).scalar_one_or_none()

      if document_id is None:
          document = session.execute(
              select(Document).where(
                  Document.document_key == document_key
              )
          ).scalar_one()

          result = {
              "id": document.id,
              "title": document.title,
              "source": document.source,
              "content": document.content,
              "content_hash": document.content_hash,
              "chunks_created": 0,
              "chunks_saved": 0,
              "duplicate": True,
          }

      else:
          document = session.get(Document, document_id)

          chunks = create_text_chunks(
              document.content,
              document_id=document.id,
          )

          saved_count = insert_chunks_in_session(
              session,
              chunks,
          )

          result = {
              "id": document.id,
              "title": document.title,
              "source": document.source,
              "content": document.content,
              "content_hash": document.content_hash,
              "chunks_created": len(chunks),
              "chunks_saved": saved_count,
              "duplicate": False,
          }

  return result



def get_all_document_chunks():
  with SessionLocal() as session:
      chunks = session.execute(
          select(DocumentChunk)
      ).scalars().all()

      return [
          {
              "id": chunk.id,
              "document_id": chunk.document_id,
              "chunk_index": chunk.chunk_index,
              "text": chunk.text,
              "content_hash": chunk.content_hash,
              "page_number": chunk.page_number,
          }
          for chunk in chunks
      ]

def backfill_chunk_hashes():
  updated_count = 0

  with SessionLocal.begin() as session:
      chunks = session.execute(
          select(DocumentChunk)
      ).scalars().all()

      for chunk in chunks:
          current_hash = calculate_content_hash(chunk.text)

          if chunk.content_hash != current_hash:
              chunk.content_hash = current_hash
              updated_count += 1

  return updated_count









def search_keyword_chunks(
  query: str,
  limit: int = 5,
  allowed_document_ids: list[int] | None = None,
):
  """
  Search document chunks using weighted PostgreSQL full-text search.

  Strategy:
  1. Normalize the query, extract fiscal years for optional boosting,
     and remove conversational stop words.
  2. Detect financial, geographic, and statement-section intent.
  3. Expand financial and reporting-period terminology.
  4. Search using broad OR-based matching.
  5. Apply financial, strict-match, distinctive-term, fiscal-year,
     geographic, and financial-section relevance bonuses.
  6. Preserve document-level filtering.
  """

  if not query or not query.strip():
      return []

  if limit < 1:
      raise ValueError("Limit must be greater than zero")

  if allowed_document_ids is not None:
      if not allowed_document_ids:
          return []

      if any(
          not isinstance(document_id, int)
          or isinstance(document_id, bool)
          or document_id < 1
          for document_id in allowed_document_ids
      ):
          raise ValueError(
              "allowed_document_ids must contain positive integers"
          )

      allowed_document_ids = sorted(set(allowed_document_ids))

  # --------------------------------------------------
  # STEP 1: Normalize the query & extract fiscal years
  # --------------------------------------------------

  normalized_query = query.lower()

  requested_years = list(
      dict.fromkeys(
          re.findall(
              r"\b(?:fy\s*)?((?:19|20)\d{2})\b",
              normalized_query,
              flags=re.IGNORECASE,
          )
      )
  )

  normalized_query = re.sub(
      r"\b(?:fy\s*)?(?:19|20)\d{2}\b",
      " ",
      normalized_query,
      flags=re.IGNORECASE,
  )

  stop_words = {
      "what", "which", "who", "how", "why",
      "is", "was", "were", "are", "the",
      "a", "an", "and", "or", "to", "for",
      "of", "in", "on", "at", "by", "with",
      "did", "does", "do", "has", "have",
      "had", "drove", "drive", "driven",
      "factors", "factor", "contributed",
      "company", "please", "tell", "explain",
      "show", "give", "me", "much", "many",
  }

  original_terms = re.findall(
      r"[a-zA-Z0-9]+",
      normalized_query,
  )

  original_terms = list(dict.fromkeys(
      term
      for term in original_terms
      if term not in stop_words
  ))

  if not original_terms and requested_years:
      original_terms = list(requested_years)

  if not original_terms:
      return []

  # --------------------------------------------------
  # STEP 2: Detect query intent
  # --------------------------------------------------

  geographic_terms = {
      "geographic",
      "geography",
      "region",
      "regions",
      "regional",
      "country",
      "countries",
      "location",
      "locations",
      "international",
      "worldwide",
  }

  geographic_intent = any(
      term in geographic_terms
      for term in original_terms
  )

  financial_intent_terms = {
      "revenue",
      "revenues",
      "sales",
      "growth",
      "grew",
      "increase",
      "increased",
      "performance",
      "profit",
      "income",
  }

  financial_intent = any(
      term in financial_intent_terms
      for term in original_terms
  )

  geographic_financial_intent = (
      geographic_intent and financial_intent
  )

  # --------------------------------------------------
  # STEP 3: Detect financial statement section intent
  # --------------------------------------------------

  financial_sections: list[str] = []

  # Check non-current assets before current assets.
  if re.search(
      r"\bnon[\s-]+current\s+assets\b",
      normalized_query,
  ):
      financial_sections.append("Section: Non-current Assets")

  elif re.search(
      r"\bcurrent\s+assets\b",
      normalized_query,
  ):
      financial_sections.append("Section: Current Assets")

  if re.search(
      r"\btotal\s+assets\b",
      normalized_query,
  ):
      financial_sections.append("Total assets")

  if re.search(
      r"\bshareholders?['’]?\s+equity\b|\bstockholders?['’]?\s+equity\b|\btotal\s+equity\b",
      normalized_query,
  ):
      financial_sections.append("Section: Shareholders' Equity")

  if re.search(
      r"\b(?:total|current|non[\s-]+current)?\s*liabilities\b",
      normalized_query,
  ):
      financial_sections.append("Section: Liabilities")

  if re.search(
      r"\boperating\s+activities\b|\boperating\s+cash\s+flow\b",
      normalized_query,
  ):
      financial_sections.append("Cash generated by operating activities")

  if re.search(
      r"\binvesting\s+activities\b|\binvesting\s+cash\s+flow\b",
      normalized_query,
  ):
      financial_sections.append("Investing activities")

  if re.search(
      r"\bgross\s+margin\b",
      normalized_query,
  ):
      financial_sections.append("gross margin percentage")

  # Keep legacy single-section variable name behavior via list.
  financial_section = financial_sections[0] if financial_sections else None

  # --------------------------------------------------
  # STEP 4: Expand financial terminology
  # --------------------------------------------------

  synonym_map = {
      "revenue": ["sales"],
      "revenues": ["sales"],
      "growth": ["increase", "increased", "grew", "change"],
      "grew": ["growth", "increased"],
      "profit": ["income", "earnings"],
      "earnings": ["income", "profit"],
      "margin": ["margins"],
      "margins": ["margin"],
      "cashflow": ["cash", "flows"],
      "assets": ["asset"],
      "liabilities": ["liability"],
      "equity": ["stockholders", "shareholders"],
      "capex": ["expenditure", "property", "equipment"],
      "quarter": ["quarterly", "months"],
      "q1": ["first", "quarter"],
      "q2": ["second", "quarter"],
      "q3": ["third", "quarter"],
      "q4": ["fourth", "quarter"],
  }

  expanded_terms = list(original_terms)

  for term in original_terms:
      expanded_terms.extend(
          synonym_map.get(term, [])
      )

  # --------------------------------------------------
  # STEP 5: Expand geographic financial terminology
  # --------------------------------------------------

  if geographic_financial_intent:

      geographic_financial_terms = [
          "segment",
          "segments",
          "reportable",
          "operating",
          "performance",
          "change",
          "changes",
          "americas",
          "europe",
          "china",
          "japan",
          "asia",
          "pacific",
      ]

      expanded_terms.extend(
          geographic_financial_terms
      )

  expanded_terms = list(dict.fromkeys(expanded_terms))

  # --------------------------------------------------
  # STEP 6: Build financial priority terms
  # --------------------------------------------------

  financial_terms = {
      "revenue", "revenues", "sales",
      "growth", "increase", "increased",
      "grew", "profit", "income",
      "earnings", "margin", "margins",
      "cashflow", "cash", "flows",
      "assets", "liabilities", "equity",
      "expenses", "debt", "activities",
      "dividend", "dividends", "operating",
      "investing", "financing",
  }

  priority_terms = [
      term
      for term in expanded_terms
      if term in financial_terms
  ]

  segment_terms = {
      "segment",
      "segments",
      "reportable",
      "operating",
      "performance",
      "change",
      "changes",
  }

  segment_priority_terms = [
      term
      for term in expanded_terms
      if term in segment_terms
  ]

  # --------------------------------------------------
  # STEP 7: Build PostgreSQL search queries
  # --------------------------------------------------

  broad_query = func.to_tsquery(
      "english",
      " | ".join(expanded_terms),
  )

  strict_query = None

  if len(original_terms) >= 2:
      strict_query = func.plainto_tsquery(
          "english",
          " ".join(original_terms),
      )

  priority_query = None

  if priority_terms:
      priority_query = func.to_tsquery(
          "english",
          " | ".join(priority_terms),
      )

  segment_priority_query = None

  if geographic_financial_intent and segment_priority_terms:
      segment_priority_query = func.to_tsquery(
          "english",
          " | ".join(segment_priority_terms),
      )

  search_vector = func.to_tsvector(
      "english",
      DocumentChunk.text,
  )

  # --------------------------------------------------
  # STEP 8: Calculate base relevance scores
  # --------------------------------------------------

  broad_rank = func.ts_rank_cd(
      search_vector,
      broad_query,
  )

  if priority_query is not None:
      priority_rank = func.ts_rank_cd(
          search_vector,
          priority_query,
      )
  else:
      priority_rank = 0.0

  # --------------------------------------------------
  # STEP 9: Strict matching bonus
  # --------------------------------------------------

  strict_bonus = (
      case(
          (
              search_vector.op("@@")(strict_query),
              3.0,
          ),
          else_=0.0,
      )
      if strict_query is not None
      else 0.0
  )

  # --------------------------------------------------
  # STEP 10: Distinctive query-term bonus
  # --------------------------------------------------

  generic_query_terms = financial_terms | segment_terms | {
      "compare", "comparison", "versus", "vs",
      "total", "consolidated", "financial", "report",
      "statement", "statements", "balance", "sheet",
      "fiscal", "year", "years", "percentage", "ratio",
      "ratios", "generated", "used", "announce", "announced",
  }

  # Geographic terms are not distinctive evidence for
  # geographic financial-performance questions.
  if geographic_financial_intent:
      generic_query_terms = generic_query_terms | geographic_terms

      # Company names should not independently boost
      # unrelated geographic directories.
      generic_query_terms = generic_query_terms | {
          "apple", "microsoft", "inc", "corp", "corporation",
      }

  distinctive_terms = [
      term
      for term in original_terms
      if term not in generic_query_terms
  ]

  distinctive_query = None

  if distinctive_terms:
      distinctive_query = func.to_tsquery(
          "english",
          " | ".join(distinctive_terms),
      )

  distinctive_bonus = (
      case(
          (
              search_vector.op("@@")(distinctive_query),
              3.0,
          ),
          else_=0.0,
      )
      if distinctive_query is not None
      else 0.0
  )

  # --------------------------------------------------
  # STEP 11: Segment relevance scoring
  # --------------------------------------------------

  segment_priority_rank = (
      func.ts_rank_cd(
          search_vector,
          segment_priority_query,
      )
      if segment_priority_query is not None
      else 0.0
  )

  # --------------------------------------------------
  # STEP 12: Financial statement section & fiscal-year relevance
  # --------------------------------------------------

  financial_section_bonus = 0.0

  if financial_sections:
      section_bonuses = [
          case(
              (
                  DocumentChunk.text.ilike(f"%{sec}%"),
                  3.0,
              ),
              else_=0.0,
          )
          for sec in financial_sections
      ]
      financial_section_bonus = sum(section_bonuses[1:], section_bonuses[0])
  elif financial_section is not None:
      financial_section_bonus = case(
          (
              DocumentChunk.text.ilike(
                  f"%{financial_section}%"
              ),
              3.0,
          ),
          else_=0.0,
      )

  fiscal_year_bonus = 0.0
  if requested_years:
      year_conditions = [
          or_(
              DocumentChunk.text.ilike(f"%{yr}%"),
              Document.title.ilike(f"%{yr}%"),
          )
          for yr in requested_years
      ]
      fiscal_year_bonus = case(
          (or_(*year_conditions), 0.75),
          else_=0.0,
      )

  # --------------------------------------------------
  # STEP 13: Geographic relevance scoring
  # --------------------------------------------------

  geographic_bonus = 0.0

  if geographic_financial_intent:

      geographic_location_match = or_(
          DocumentChunk.text.ilike("%Americas%"),
          DocumentChunk.text.ilike("%Europe%"),
          DocumentChunk.text.ilike("%Greater China%"),
          DocumentChunk.text.ilike("%Japan%"),
          DocumentChunk.text.ilike("%Rest of Asia Pacific%"),
          DocumentChunk.text.ilike("%Asia Pacific%"),
          DocumentChunk.text.ilike("%Middle East%"),
      )

      geographic_financial_match = or_(
          DocumentChunk.text.ilike("%net sales%"),
          DocumentChunk.text.ilike("%revenue%"),
      )

      geographic_growth_match = or_(
          DocumentChunk.text.ilike("%increased%"),
          DocumentChunk.text.ilike("%growth%"),
          DocumentChunk.text.ilike("%higher net sales%"),
      )

      segment_table_match = or_(
          DocumentChunk.text.ilike(
              "%segment operating performance%"
          ),
          DocumentChunk.text.ilike(
              "%reportable segment%"
          ),
          DocumentChunk.text.ilike("%change%"),
      )

      geographic_bonus = case(
          (
              geographic_location_match
              & geographic_financial_match
              & (
                  geographic_growth_match
                  | segment_table_match
              ),
              1.5,
          ),
          else_=0.0,
      )

  # --------------------------------------------------
  # STEP 14: Calculate final relevance score
  # --------------------------------------------------

  relevance_score = (
      broad_rank
      + (priority_rank * 2.0)
      + strict_bonus
      + distinctive_bonus
      + segment_priority_rank
      + geographic_bonus
      + financial_section_bonus
      + fiscal_year_bonus
  ).label("rank")

  # --------------------------------------------------
  # STEP 15: Retrieve and rank matching chunks
  # --------------------------------------------------

  statement = (
      select(
          DocumentChunk.id.label("chunk_id"),
          DocumentChunk.document_id,
          DocumentChunk.chunk_index,
          DocumentChunk.page_number,
          DocumentChunk.text,
          Document.title.label("document_title"),
          Document.source.label("document_source"),
          relevance_score,
      )
      .join(
          Document,
          Document.id == DocumentChunk.document_id,
      )
      .where(
          search_vector.op("@@")(broad_query)
      )
  )

  if allowed_document_ids is not None:
      statement = statement.where(
          DocumentChunk.document_id.in_(
              allowed_document_ids
          )
      )

  statement = (
      statement
      .order_by(
          relevance_score.desc(),
          DocumentChunk.id.asc(),
      )
      .limit(limit)
  )

  with SessionLocal() as session:
      results = (
          session.execute(statement)
          .mappings()
          .all()
      )

      return [
          dict(result)
          for result in results
      ]









def get_chunk_metadata(chunk_ids: list[int]):
  """
  Retrieve document metadata for a collection of chunk IDs.
  Returns a dictionary keyed by chunk_id.
  """

  if not chunk_ids:
      return {}

  statement = (
      select(
          DocumentChunk.id.label("chunk_id"),
          DocumentChunk.document_id,
          DocumentChunk.chunk_index,
          DocumentChunk.page_number,
          DocumentChunk.text,
          Document.title.label("document_title"),
          Document.source.label("document_source"),
      )
      .join(
          Document,
          Document.id == DocumentChunk.document_id
      )
      .where(DocumentChunk.id.in_(chunk_ids))
  )

  with SessionLocal() as session:
      results = session.execute(statement).mappings().all()

      return {
          result["chunk_id"]: dict(result)
          for result in results
      }




def _financial_document_to_dict(document, duplicate=False):
  return {
      "id": document.id,
      "document_id": document.document_id,
      "original_filename": document.original_filename,
      "storage_path": document.storage_path,
      "file_type": document.file_type,
      "file_hash": document.file_hash,
      "company": document.company,
      "expected_cik": document.expected_cik,

      "metrics_extraction_status": document.metrics_extraction_status,
      "narrative_indexing_status": document.narrative_indexing_status,

      "statement_validation_report": (
          document.statement_validation_report
      ),

      # Backward compatibility for existing code
      "extraction_status": document.metrics_extraction_status,

      "created_at": document.created_at,
      "duplicate": duplicate,
  }



def create_financial_document(
  original_filename,
  storage_path,
  file_type,
  file_hash,
  document_id=None,
  company=None,
  expected_cik=None,
):
  with SessionLocal.begin() as session:

      statement = (
          insert(FinancialDocument)
          .values(
              original_filename=original_filename,
              storage_path=storage_path,
              file_type=file_type,
              file_hash=file_hash,
              document_id=document_id,
              company=company,
              expected_cik=expected_cik,
              metrics_extraction_status="pending",
              narrative_indexing_status="pending",
          )
          .on_conflict_do_nothing(
              constraint="uq_financial_documents_file_hash"
          )
          .returning(FinancialDocument.id)
      )

      financial_document_id = (
          session.execute(statement).scalar_one_or_none()
      )

      if financial_document_id is None:
          document = session.execute(
              select(FinancialDocument).where(
                  FinancialDocument.file_hash == file_hash
              )
          ).scalar_one()

          result = _financial_document_to_dict(
              document,
              duplicate=True,
          )

      else:
          document = session.get(
              FinancialDocument,
              financial_document_id,
          )

          # Resolve the company using its authoritative SEC CIK.
          if expected_cik:
              identity = resolve_company(
                  session,
                  name=company,
                  cik=expected_cik,
              )

              if identity["status"] == "resolved":
                  document.company_id = identity["company"].id

              elif identity["status"] == "identity_conflict":
                  raise ValueError(
                      "Company name does not match the registered CIK."
                  )

          session.flush()

          result = _financial_document_to_dict(
              document,
              duplicate=False,
          )

  return result


def get_financial_document(financial_document_id):
  with SessionLocal() as session:

      document = session.execute(
          select(FinancialDocument).where(
              FinancialDocument.id == financial_document_id
          )
      ).scalar_one_or_none()

      if document is None:
          return None

      return _financial_document_to_dict(document)


def get_financial_document_by_hash(file_hash):
  with SessionLocal() as session:

      document = session.execute(
          select(FinancialDocument).where(
              FinancialDocument.file_hash == file_hash
          )
      ).scalar_one_or_none()

      if document is None:
          return None

      return _financial_document_to_dict(document)


def get_all_financial_documents():
  with SessionLocal() as session:
      documents = session.execute(
          select(FinancialDocument).order_by(FinancialDocument.id)
      ).scalars().all()
      return [_financial_document_to_dict(doc) for doc in documents]


def delete_financial_document(financial_document_id: int) -> dict | None:
  """
  Delete a financial document, its extracted financial metrics,
  and any linked narrative Document/DocumentChunk records atomically.
  Returns metadata needed for storage/Qdrant cleanup, or None if not found.
  """
  with SessionLocal.begin() as session:
      fin_doc = session.get(FinancialDocument, financial_document_id)
      if fin_doc is None:
          return None

      linked_doc_id = fin_doc.document_id
      storage_path = fin_doc.storage_path

      session.execute(
          delete(FinancialMetricRecord).where(
              FinancialMetricRecord.source_document_id == financial_document_id
          )
      )
      session.delete(fin_doc)
      session.flush()

      if linked_doc_id is not None:
          session.execute(
              delete(DocumentChunk).where(
                  DocumentChunk.document_id == linked_doc_id
              )
          )
          linked_doc = session.get(Document, linked_doc_id)
          if linked_doc is not None:
              session.delete(linked_doc)

      return {
          "financial_document_id": financial_document_id,
          "document_id": linked_doc_id,
          "storage_path": storage_path,
      }



def update_financial_document_statement_validation_report(
  financial_document_id: int,
  validation_report: dict | None,
) -> dict | None:
  """
  Save the financial statement validation report.

  Returns the updated financial document or None if not found.
  """

  with SessionLocal.begin() as session:
      document = session.get(
          FinancialDocument,
          financial_document_id,
      )

      if document is None:
          return None

      document.statement_validation_report = validation_report

      session.flush()

      return _financial_document_to_dict(document)




def _update_financial_document_status(
  financial_document_id: int,
  status: str,
  status_field: str,
) -> dict | None:
  allowed_statuses = {
      "pending",
      "processing",
      "completed",
      "failed",
      "skipped",
  }
  if status not in allowed_statuses:
      raise ValueError(f"Invalid extraction status: {status}")

  if status_field not in {
      "metrics_extraction_status",
      "narrative_indexing_status",
  }:
      raise ValueError("Invalid financial document status field.")

  with SessionLocal.begin() as session:
      document = session.get(
          FinancialDocument,
          financial_document_id,
      )

      if document is None:
          return None

      setattr(document, status_field, status)

      session.flush()

      return _financial_document_to_dict(document)


def update_financial_document_metrics_status(
  financial_document_id: int,
  status: str,
) -> dict | None:
  return _update_financial_document_status(
      financial_document_id,
      status,
      "metrics_extraction_status",
  )


def update_financial_document_narrative_status(
  financial_document_id: int,
  status: str,
) -> dict | None:
  return _update_financial_document_status(
      financial_document_id,
      status,
      "narrative_indexing_status",
  )


# Backward compatibility for existing imports and callers.
def update_financial_document_extraction_status(
  financial_document_id: int,
  status: str,
) -> dict | None:
  return update_financial_document_metrics_status(
      financial_document_id,
      status,
  )






from decimal import Decimal




def create_financial_metrics(
  source_document_id: int,
  metrics: list,
) -> list[dict]:
  """
  Replace previously extracted metrics for a source document.

  Deletion and insertion happen in one transaction.
  If insertion fails, previous records are preserved.

  Financial metrics inherit the verified company_id
  from their source financial document.
  """

  records = []

  with SessionLocal.begin() as session:
      source_document = session.get(
          FinancialDocument,
          source_document_id,
      )

      if source_document is None:
          raise ValueError(
              f"Financial document {source_document_id} not found."
          )

      # Remove previous extraction results atomically.
      session.execute(
          delete(FinancialMetricRecord).where(
              FinancialMetricRecord.source_document_id
              == source_document_id
          )
      )

      for metric in metrics:
          # Validate metric provenance.
          if metric.source.source_document_id is not None:
              if (
                  str(metric.source.source_document_id)
                  != str(source_document_id)
              ):
                  raise ValueError(
                      "Metric provenance does not match source document."
                  )

          period = metric.period

          record = FinancialMetricRecord(
              source_document_id=source_document_id,

              # Inherit verified company identity.
              company_id=source_document.company_id,

              # Preserve the existing company text.
              company=metric.company or source_document.company,

              metric=metric.metric,
              value=Decimal(str(metric.value)),
              unit=metric.unit,
              currency=metric.currency,

              # Reporting period
              period_type=period.period_type,
              period_label=period.label,
              start_date=period.start_date,
              end_date=period.end_date,
              instant_date=period.instant_date,

              # Fiscal reporting identity
              fiscal_year=period.fiscal_year,
              fiscal_period=period.fiscal_period,
              period_scope=period.period_scope,

              # Source information
              source_type=metric.source.source_type,
              provenance=metric.source.model_dump(mode="json"),
              evidence=metric.evidence.model_dump(mode="json"),
              dimensions=metric.dimensions,
              confidence=metric.confidence,
          )

          session.add(record)
          records.append(record)

      session.flush()

      return [
          _financial_metric_to_dict(record)
          for record in records
      ]





def _financial_metric_to_dict(record) -> dict:
  return {
      "id": record.id,
      "source_document_id": record.source_document_id,
      "company_id": record.company_id,
      "company": record.company,
      "metric": record.metric,
      "value": record.value,
      "unit": record.unit,
      "currency": record.currency,

      "period_type": record.period_type,
      "period_label": record.period_label,
      "start_date": record.start_date,
      "end_date": record.end_date,
      "instant_date": record.instant_date,

      # Fiscal reporting identity
      "fiscal_year": record.fiscal_year,
      "fiscal_period": record.fiscal_period,
      "period_scope": record.period_scope,

      "source_type": record.source_type,
      "provenance": record.provenance,
      "evidence": record.evidence,
      "dimensions": record.dimensions,
      "confidence": record.confidence,
      "created_at": record.created_at,
  }

def get_financial_metrics(
  company: str | None = None,
  metric: str | None = None,
  source_document_id: int | None = None,
  company_id: int | None = None,
) -> list[dict]:
  """
  Retrieve financial metrics using optional filters.

  company_id is preferred when company identity
  has already been resolved.
  """

  if company_id is not None and company is not None:
      raise ValueError(
          "Provide company_id or company, not both."
      )

  statement = select(FinancialMetricRecord)

  if company_id is not None:
      statement = statement.where(
          FinancialMetricRecord.company_id == company_id
      )

  elif company is not None:
      company = company.strip()

      if company:
          statement = statement.where(
              FinancialMetricRecord.company.ilike(company)
          )

  if metric is not None:
      metric = metric.strip()

      if metric:
          statement = statement.where(
              FinancialMetricRecord.metric.ilike(metric)
          )

  if source_document_id is not None:
      statement = statement.where(
          FinancialMetricRecord.source_document_id
          == source_document_id
      )

  statement = statement.order_by(
      FinancialMetricRecord.id
  )

  with SessionLocal() as session:
      records = session.execute(
          statement
      ).scalars().all()

      return [
          _financial_metric_to_dict(record)
          for record in records
      ]








def resolve_financial_document_ids(company_name, periods=None):
  """
  Resolve narrative document IDs for a company.

  1. Validate the company name.
  2. Extract requested fiscal years.
  3. Resolve company identity.
  4. Retrieve indexed financial documents.
  5. Include documents matching the requested fiscal year.
  6. Retain documents without extracted metrics because narrative
     indexing may already be completed.
  7. Return only documents linked to verified company identity.
  """

  if not company_name or not company_name.strip():
      return {
          "status": "company_not_provided",
          "company_id": None,
          "document_ids": [],
          "financial_document_ids": [],
      }

  # --------------------------------------------------
  # STEP 1: Extract requested fiscal years
  # --------------------------------------------------

  requested_years = set()

  for period in periods or []:

      if not isinstance(period, str):
          continue

      matches = re.findall(
          r"(?:FY\s*)?((?:19|20)\d{2})",
          period,
          flags=re.IGNORECASE,
      )

      requested_years.update(
          int(year) for year in matches
      )

  # --------------------------------------------------
  # STEP 2: Resolve company identity
  # --------------------------------------------------

  with SessionLocal() as session:

      identity = resolve_company(
          session,
          name=company_name,
      )

      if identity["status"] != "resolved":
          return {
              "status": identity["status"],
              "company_id": None,
              "document_ids": [],
              "financial_document_ids": [],
          }

      company = identity["company"]

      # --------------------------------------------------
      # STEP 3: Retrieve indexed financial documents
      # --------------------------------------------------

      financial_documents = session.execute(
          select(FinancialDocument)
          .where(
              FinancialDocument.company_id == company.id,
              FinancialDocument.document_id.is_not(None),
              FinancialDocument.narrative_indexing_status
              == "completed",
          )
          .order_by(FinancialDocument.id)
      ).scalars().all()

      if not financial_documents:
          return {
              "status": "no_indexed_documents",
              "company_id": company.id,
              "company_name": company.canonical_name,
              "requested_years": sorted(requested_years),
              "document_ids": [],
              "financial_document_ids": [],
          }

      financial_document_ids = {
          document.id
          for document in financial_documents
      }

      # --------------------------------------------------
      # STEP 4: Find documents matching requested years
      # --------------------------------------------------

      matching_financial_document_ids = set()

      if requested_years:

          matching_financial_document_ids = set(
              session.execute(
                  select(
                      FinancialMetricRecord.source_document_id
                  )
                  .where(
                      FinancialMetricRecord.source_document_id.in_(
                          financial_document_ids
                      ),
                      FinancialMetricRecord.fiscal_year.in_(
                          requested_years
                      ),
                  )
                  .distinct()
              ).scalars().all()
          )

      # --------------------------------------------------
      # STEP 5: Identify documents with extracted metrics
      # --------------------------------------------------

      documents_with_metrics = set()

      if requested_years:

          documents_with_metrics = set(
              session.execute(
                  select(
                      FinancialMetricRecord.source_document_id
                  )
                  .where(
                      FinancialMetricRecord.source_document_id.in_(
                          financial_document_ids
                      )
                  )
                  .distinct()
              ).scalars().all()
          )

          # Keep matching-year documents and documents
          # that do not yet have extracted financial metrics.
          selected_financial_document_ids = (
              matching_financial_document_ids
              |
              (
                  financial_document_ids
                  - documents_with_metrics
              )
          )

      else:
          # Without a requested fiscal year, retain all
          # indexed documents for this company.
          selected_financial_document_ids = (
              financial_document_ids
          )

      # --------------------------------------------------
      # STEP 6: Resolve narrative document IDs
      # --------------------------------------------------

      document_ids = sorted({
          document.document_id
          for document in financial_documents
          if (
              document.id in selected_financial_document_ids
              and document.document_id is not None
          )
      })

      selected_financial_ids = sorted(
          selected_financial_document_ids
      )

      # --------------------------------------------------
      # STEP 7: Return resolution result
      # --------------------------------------------------

      return {
          "status": (
              "resolved"
              if document_ids
              else "no_matching_documents"
          ),
          "company_id": company.id,
          "company_name": company.canonical_name,
          "requested_years": sorted(requested_years),
          "document_ids": document_ids,
          "financial_document_ids": selected_financial_ids,
      }
