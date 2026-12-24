# Client Discovery
**Client:** a support and sales operations company with two business units (tenants).
**Problem:** customer data is split across a CRM, a ticket system and shared files, and outreach is written by hand.
**Current workflow:** search three systems, write an email, update the CRM manually.
**Personas:** support agent (asks questions), sales rep (outreach), admin (approves actions).
**Inputs:** CRM, tickets, documents, prospect CSV. **Outputs:** cited answers, email drafts, CRM notes.

## Success metrics (targets)
- Answer faithfulness at least 0.85 (measured on the golden set: 1.00)
- Answer time under 10 seconds
- Zero emails sent without approval
- No cross-tenant data access

## Constraints
5 days, budget of $50 per month, tenant data must stay separate.

## Technical requirements
- Accuracy: answers must cite a source.
- Latency: answers under 10 seconds.
- Availability: single server, restart on failure.