# Data Audit (sample data)
| Source | Key fields | Volume | Completeness | Freshness | PII |
|---|---|---|---|---|---|
| Mock CRM | id, name | 3 records | 67% (one empty name) | on sync | names |
| Mock tickets | id, name | 3 records | 100% | on sync | none |
| Mock drive | id, name | 2 files | 100% | on sync | none |
| Documents | text | 4 files | 100% | on upload | none |
| Prospects CSV | company, contact, email, notes | 3 rows | 100% | per run | name, email |

Bad records go to the dead-letter queue instead of stopping a sync. Volumes are small because the data is sample data.