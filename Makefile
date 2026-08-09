.PHONY: test config up down smoke

test:
	pytest

config:
	docker compose config --quiet

up:
	docker compose up --build -d

down:
	docker compose down

smoke:
	./scripts/smoke.sh

