# Design
Use the smallest configured gateway route limit in characters, including serialized overhead. Keep output policy independent. Compact copies only. Read chunks under existing run grants and row locks. Use consecutive numbered chunks and run-local progress. No new stores or schema changes. External CLI engines retain their own context budgets. Roll back the runtime and tool changes together.

## Runtime behavior

The native attachment reader opts into per-call compaction. For each profile, the minimum max_input_chars across primary and fallback routes bounds message content. The existing serialized envelope limit is that value plus 10,000 characters. The output max_tokens setting is independent. The runtime never converts characters into advertised token usage. It displays total tokens only if the model supplies usage.

Under pressure the gateway retains the head and tail of long historical messages, then evicts entire old user turns and earlier tool transactions. System instructions, the latest user message and the newest tool call with every parallel reply stay pinned. If those alone exceed a hard limit the request fails explicitly. Stored conversation history is unchanged. The reader splits available space among parallel calls and can shorten a batch to whole chunks. No read credit is granted for a rejected batch.

The reader counts distinct chunk numbers per attachment within this execution. Search can match across a chunk boundary on the same parsed page. Search hits and table slices do not mark text read. The model can pass 1,600 characters of cumulative review notes on subsequent reads. It must follow first_missing and report partial coverage if rounds run out. Coverage means delivery of extracted text to the tool caller. It cannot assert correct interpretation, OCR accuracy or source completeness. A restart or new run starts a fresh counter.

The live timeline and historical workspace steps show the file ordinal, chunks read, content budget, compaction and reported token count. Raw arguments are suppressed on native attachment runs. Document contents and review notes are excluded from progress and budget metrics.
