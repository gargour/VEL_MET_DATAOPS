# CI/CD and release

Pull requests run Ruff, pytest, source-contract schema checks, offline fixture creation, dbt build/tests, and Gitleaks. Repository push and release privileges remain outside this CI workflow.

After review, tag a release from the approved branch and publish an image only in a separately approved release workflow. The current repository has no production environment or registry deployment configured, so no production delivery is claimed.

Rollback: redeploy the previous immutable image tag and keep the named DuckDB volume intact. If a schema migration caused the issue, restore from a separately verified backup; never roll back by deleting the data volume.
