.PHONY: test selftest eval scan
test:            ## unit tests, no key or data needed
	python -m pytest -q
selftest:        ## grader self-test on the synthetic fixture
	WAREHOUSE=chdb CHDB_PATH=./.chdb-fixture python -m tests.fixture
	WAREHOUSE=chdb CHDB_PATH=./.chdb-fixture python -m eval.run_eval --oracle
	WAREHOUSE=chdb CHDB_PATH=./.chdb-fixture python -m eval.run_eval --mutant
eval:            ## the real eval: your data + a Claude credential (settings from .env)
	set -a; . ./.env; set +a; python -m eval.run_eval
scan:            ## check files and git history for secrets before publishing
	bash scripts/scan_secrets.sh .
