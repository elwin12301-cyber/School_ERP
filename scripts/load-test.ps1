# Runs the SC-004 load test against a production-style API (8 processes, no reloading) that uses
# the test database. Takes about 6 minutes.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot)
$test = @('-e', 'ERP_DB_NAME=erp_test', '-e', 'ERP_BASE_HOST=erp.test', '-e', 'ERP_AUTH_HOST=auth.erp.test', '-e', 'ERP_DB_POOL_SIZE=5')
docker compose run -d --name erp-load @test api uvicorn erp.main:create_app --factory --host 0.0.0.0 --port 8000 --workers 8 --no-access-log
try {
    docker exec erp-load python -m tests.load.seed /tmp/people.json
    if ($LASTEXITCODE) { throw 'Creating test people failed' }
    docker exec -e LOAD_PEOPLE=/tmp/people.json erp-load locust -f tests/load/locustfile.py --headless --only-summary -H http://127.0.0.1:8000 -u 1000 -r 20 -t 4m
    $result = $LASTEXITCODE
}
finally {
    docker rm -f erp-load | Out-Null
}
exit $result
