.PHONY: build test lint deploy

build:
	sh scripts/build.sh

test:
	@node test/run.js

lint:
	@LINT_CONFIG=lint.cfg sh scripts/lint.sh

deploy:
	@sh scripts/deploy.sh
