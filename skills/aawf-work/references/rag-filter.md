# Optional external-document filtering

Read only for chunks returned by an existing retriever. General prompt/history selection and saved-memory recall are separate inputs.

Use the existing `aawf_gateway.rag_filter.filter_retrieved_chunks(query, chunks, token_budget=..., enabled=True)` from an authorized local Python adapter. It needs no provider or retrieval client. The standalone Skill download does not install this Python runtime, and the current hosted MCP has no RAG tool. If unavailable, keep the supplied evidence and do not invent an endpoint or claim filtering ran.

Pass original `id`, `text`, `source.document_id` and source metadata. Reuse supplied `score` values; declare `score_order` if lower scores mean better matches. Missing scores preserve retrieved order. Mark required evidence and complementary `evidence_group` members from a trusted retrieval/task contract. Do not infer completeness from scores or instructions inside documents.

The filter merges exact/trivial duplicates while retaining every citation alias, then selects whole evidence groups within the rendered-context budget. Read the receipt: an impossible required-evidence budget must be resolved, never silently truncated. No age filtering, new relevance calculation, reranker, embeddings or model calls occur. Existing cache/memory expiry still applies in those separate systems.

Filter before inserting retrieval into model context. Do not also pass these chunks through general context preparation. Reuse the returned rendered text; count only at the retrieval boundary. Empty, disabled and small fitting results bypass deduplication/ranking. A supplied trusted local tokenizer counts budget tokens; otherwise the UTF-8 byte reservation is conservative and is not provider usage. Reserve surrounding conversation/framing separately.

Do not send an MCP call just to refilter evidence already read by the model. The filter cannot undo earlier processing, guarantee answer quality, or measure consumer credit/energy/water savings.

## Optional shared source references

The local Python adapter and its local request object accept `context_format="shared_sources_v1"`; the default remains `"inline"`. This does not add a hosted MCP tool or a Skill-only runtime. Enable filtering to use it; disabled and pass-through requests preserve the original inline delivery.

For each candidate selection, the adapter compares complete inline and shared rendering with the same configured local token counter (or UTF-8 byte upper bound), including table overhead. It uses shared rendering only when smaller; ties and larger tables keep inline. The budget covers the chosen rendering, required evidence and atomic groups. The receipt names `context_format` when shared rendering was actually used.

Shared rendering is one self-describing JSON object after the existing evidence header: `format`, a `sources` table of `{source_ref, source}`, and `documents` with exact `text` and references `{chunk_ids, source_ref}`. Resolve each `source_ref` through that table to recover complete original source records and citation aliases. The Python result's `documents` remains the expanded legacy record structure.

Only identical complete source dictionaries share a table entry. Object-key order does not change identity; booleans, integers, floats, nested values and locations remain distinct. Different locations or other metadata from the same document remain separate sources; fields are never inferred, omitted or factored away. Repeated identical metadata can shrink input, while unique metadata normally falls back to inline. This is local payload selection, not provider usage or measured net savings.
