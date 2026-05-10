.PHONY: up down build test certs init-db logs clean build-frontend build-bundle load-bundle

COMPOSE=docker compose
VERSION ?= 0.1.0

up:
	$(COMPOSE) up -d

down:
	$(COMPOSE) down

build:
	$(COMPOSE) build

build-frontend:
	cd frontend && npm install && npm run build
	cp -r frontend/dist/* services/api-gateway/app/static/

up-adapters:
	$(COMPOSE) --profile adapters up -d

logs:
	$(COMPOSE) logs -f

test:
	$(COMPOSE) run --rm core-service pytest tests/ -v
	$(COMPOSE) run --rm auth-service pytest tests/ -v
	$(COMPOSE) run --rm vault-service pytest tests/ -v

certs:
	bash certs/generate-certs.sh

init-db:
	$(COMPOSE) run --rm core-service alembic upgrade head

build-bundle:
	bash packaging/bundle/build-bundle.sh $(VERSION)

load-bundle:
	bash packaging/bundle/apply-bundle.sh $(BUNDLE)

clean:
	$(COMPOSE) down -v --remove-orphans
	docker image prune -f

health:
	curl -s http://localhost:8000/health | python -m json.tool
