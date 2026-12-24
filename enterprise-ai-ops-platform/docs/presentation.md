# 30-Minute Presentation
1. Problem and users (3 min)
2. Architecture and decisions (5 min)
3. Live demo of the 5 scenarios (12 min)
4. Results (4 min): RAGAS table, test coverage, cold-start time, demo pass rates (use the real numbers)
5. Roadmap (3 min)
   - Phase 1: pilot with one real CRM sandbox
   - Phase 2: more connectors, backups, monitoring, React UI
   - Phase 3: more agents, scale and cost controls
6. Questions (3 min)

## Objection responses
- "Can another tenant see our data?" The database enforces isolation, and we test it.
- "Will the AI send wrong emails?" Nothing is sent without admin approval.
- "What if the AI is wrong?" Every answer shows sources for checking.
- "What will it cost?" Show the measured request counts and the billing alarm.
- "Is it production-ready?" Say what is mocked and what the pilot phase adds.

## Backup video (5 to 7 minutes)
Record the 5 scenarios with Win+Alt+R. Hide `.env`, API keys and login tokens.