# Risk Register
| Risk | Impact | Mitigation | Remaining gap |
|---|---|---|---|
| Cross-tenant data leak | High | RLS, tenant filters, tests | review every new table |
| Prompt injection | High | Pattern guard, data separation, approval | patterns can be bypassed |
| Wrong answer | Medium | Cited sources, RAGAS | human check needed |
| LLM outage or quota | Medium | Retry, backup model, health status | free-tier limits |
| Approval stuck after a crash | Low | Idempotency key | manual check |
| Cost overrun | Medium | Billing alarm, rate limit | alarm does not stop spend |
| Secrets committed to Git | High | `.env` ignored, GitHub push protection | rotate any key that leaks |