# WARNING: this deletes all containers, images and data volumes of this project.
docker compose down -v --rmi all
$timer = [Diagnostics.Stopwatch]::StartNew()
docker compose up -d --build
$build = $timer.Elapsed.TotalMinutes
docker compose exec api alembic upgrade head
$ready = $false
for ($i = 0; $i -lt 300; $i++) {
  curl.exe -sf http://localhost:8000/health | Out-Null
  if ($LASTEXITCODE -eq 0) { $ready = $true; break }
  Start-Sleep 3
}
"Build and start: {0:N1} minutes" -f $build
"Until /health works: {0:N1} minutes (ready: {1})" -f $timer.Elapsed.TotalMinutes, $ready
docker compose exec api python scripts/seed.py
docker compose exec api python scripts/seed_docs.py