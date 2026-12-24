# Solution Decisions
| Use case | Choice | Why | Success measure |
|---|---|---|---|
| Count records by source | SQL rules | Exact, cheap, no model needed | 100% correct |
| Ticket routing | Classical ML (proposed, not built) | Repeated task with labelled history | accuracy at least 85% |
| Duplicate records | Embeddings | Finds similar names | precision at least 90% |
| Policy questions | RAG | Answers need sources | faithfulness at least 0.85 |
| Prospect outreach | Agents with approval | Several steps and tools | zero unapproved sends |