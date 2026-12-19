# LiveRAG Frontend

React + Vite + TypeScript frontend for **LiveRAG – Real-Time Multi-Agent Financial Research Assistant**. It talks to your existing FastAPI backend over REST; the backend is not modified.

Stack: React 18, Vite 5, TypeScript, Tailwind CSS 3, Axios, React Router 6, Recharts, Lucide React, React Hook Form + Zod. `react-markdown` + `remark-gfm` render AI answers (tables, code).

## Quick start (Windows, macOS, Linux)

Requires Node.js 18 or newer.

```bash
npm install
copy .env.example .env      # Windows (PowerShell/cmd). On macOS/Linux: cp .env.example .env
npm run dev
```

Open http://localhost:5173.

## Connect to the backend

1. Start your FastAPI app (for example `uvicorn main:app --reload --port 8000`).
2. Set the URL in `.env`: `VITE_API_BASE_URL=http://localhost:8000` (restart `npm run dev` after editing).
3. Open **Settings**. The *Backend connection* card shows whether `GET /` responds. You can also override the URL for just your browser there.
4. **CORS:** the browser blocks calls unless the backend allows this origin. If Settings says the backend is unreachable while it is running, add FastAPI's `CORSMiddleware` with `allow_origins=["http://localhost:5173"]`. This is a backend setting, not a frontend change.
5. Run **Settings → API contract check** once (see below).

## Scripts

| Command | What it does |
|---|---|
| `npm run dev` | Dev server with hot reload |
| `npm run build` | Type-check and production build into `dist/` |
| `npm run preview` | Serve the production build locally |

## Pages

Dashboard · Documents (upload, library, content search, details) · AI Research Chat · Financial Analysis · Company Comparison · Research History · Evidence & Verification · Settings.
Evidence & Verification has its own sidebar entry (an eighth item beyond the seven you listed) and is also reachable from every answer and history row.

## Important: API contract

The backend's request and response schemas were not available while this was built, so nothing was guessed silently:

- **Endpoints** are exactly the ones you listed.
- **Request field names** (`file`, `question`, `query`, `company_name`, `fiscal_year`, `document_type`) are assumptions, all declared in `src/services/apiContract.ts`.
- **Run Settings → API contract check.** It reads `/openapi.json` from your backend and flags endpoints that don't exist and fields that don't match. Fix any mismatch in `apiContract.ts`; nothing else needs to change.
- **Responses** are normalized in `src/services/normalize.ts`, which accepts several common shapes (`answer`/`response`, `evidence`/`sources`/`chunks`, and so on). If your backend uses other names, add them to the key lists there. Anything the backend doesn't return is shown as "not provided", never invented.

## What is real and what is not

| Feature | Source |
|---|---|
| Document list, details, delete, status refresh, upload | Backend (`/documents`, `/financial-documents/upload`) |
| Document processing stages | Only shown as done when the backend says so. With only an overall status, the "Uploaded" stage and, for completed documents, all stages are confirmed; otherwise stages read "Not confirmed by backend" |
| Content search | Backend `POST /search` |
| AI answers, evidence, calculation, verification | Backend `POST /ask`; each section shows "not returned" when absent. Citations are never fabricated |
| Dashboard counts | Document counts from the backend. "Research queries" counts questions asked in this browser. Fact counts only if document records include extracted metrics |
| Financial Analysis, Comparison, dashboard charts | **No backend endpoint exists for structured metrics.** Uploaded companies show "Not available". Fictional companies marked *Sample data* fill the charts (toggle in Settings or `VITE_ENABLE_DEMO_DATA`). To connect a real source, edit `src/services/financialService.ts` |
| Margins, growth, debt-to-equity | Calculated in the browser from reported figures |
| Comparison AI summary | Backend `/ask`, only for companies that come from uploaded documents |
| Conversations and Research History | **Stored in this browser (localStorage)**, labelled as such. The backend has no history endpoint |
| Authentication, user accounts | Not implemented, by design |

## Limitations

- "Open document" needs a file URL in the document record (`file_url`, `download_url` or `url`). Without one the button is disabled.
- Editing document details (`PUT /documents/{id}`) sends only the three assumed fields above.
- Document status is polled every 5 seconds while anything is processing.

## Project structure

```
src/
  components/{layout,dashboard,documents,chat,financial,comparison,evidence,common}
  pages/        one file per route
  services/     api.ts (Axios), apiContract.ts, normalize.ts, *Service.ts, demoData.ts
  context/      settings/theme, notifications, documents, research history
  hooks/ types/ utils/ config/
```
