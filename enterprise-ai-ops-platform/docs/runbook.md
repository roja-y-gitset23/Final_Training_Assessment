# AWS Deployment Runbook (region ap-south-1)

## 1. Prepare
- **S3:** create a private bucket with Block Public Access on.
- **IAM role for the EC2 instance** with least privilege:
  - `CloudWatchAgentServerPolicy` (logs)
  - this inline policy for one bucket only (replace `BUCKET`):
    ```json
    {"Version": "2012-10-17", "Statement": [{"Effect": "Allow",
      "Action": ["s3:PutObject", "s3:GetObject"],
      "Resource": "arn:aws:s3:::BUCKET/docs/*"}]}
    ```
- **EC2:** Ubuntu 24.04, t3.medium, 30 GB disk, with the role attached.
- **Security group:** ports 22 and 8000 from my IP only.

## 2. First deployment
```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER   # log out and in again
git clone <repo-url> app && cd app
cp .env.example .env            # set strong secrets and the LLM key
bash scripts/deploy.sh
docker compose exec api python scripts/seed.py
```
Change the demo passwords and API keys before loading any real data.

## 3. Presigned URLs
```bash
docker compose exec api python scripts/s3_upload.py BUCKET data/sample_files/support_policy.html
```
The printed link works for 600 seconds, then returns AccessDenied.

## 4. RDS (database)
PostgreSQL 16 with the pgvector extension, **Multi-AZ**, private, reachable only from the EC2 security group.
Point `DATABASE_URL` and `MIGRATION_DATABASE_URL` in `.env` at it, then run the migrations.
Multi-AZ uses a large part of a $50 budget, so check the price first.

## 5. Monitoring
- **Logs:** CloudWatch log group `ai-ops-platform` (from `docker-compose.prod.yml`).
- **Alarm:** EC2 `StatusCheckFailed` to an SNS email.
- **Billing:** turn on billing alerts, then in us-east-1 create an `EstimatedCharges` alarm above 50 USD.

## 6. Rollback
`git checkout <last-good-commit>`, then
`docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build`.
Database changes are not undone by this.

## 7. Troubleshooting
| Problem | Check |
|---|---|
| `/health` not reachable | Security group, `docker compose ps -a` |
| `db` down | Database URL in `.env` |
| `llm` down | API key, model name, quota |
| Container exits | `docker compose logs api --tail 40` |

## 8. Status
This runbook has been written but not carried out on a live AWS account. Update this line after you run it.

## 9. Cold-start measurement

**Goal:** start the full stack from nothing in under 10 minutes.

**Method:** `scripts/cold_start.ps1` removes all containers, images and volumes of the project, then runs `docker compose up -d --build`, the database migration, and waits for `GET /health` to answer.

| Measurement | Result |
|---|---|
| Date | ___ |
| Machine | ___ CPU, ___ GB memory, Windows, Docker Desktop |
| Internet | ___ |
| Build and start (images pulled and built, containers started) | ___ minutes |
| Until `/health` works (plus migration) | ___ minutes |
| Target (under 10 minutes) | Met / Not met |

Earlier build for reference: `docker compose up -d --build` took 542 seconds (9.0 minutes) with the base image and some layers cached.

**Where the time goes:** installing the Python packages (about 3.6 minutes in the earlier build), downloading the search models and writing the images (about 3.8 minutes).

**Notes:**
- The seed scripts run after `/health` works and are not part of the measured time.
- The time depends on the machine and the internet speed.
- If the target is not met: building the image once, pushing it to a registry (Docker Hub or AWS ECR) and running `docker compose pull` on the server skips the package install, which is the longest step.