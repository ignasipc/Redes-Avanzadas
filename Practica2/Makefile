.PHONY: up-dev up-prod destroy-dev destroy-prod

BROWSER := firefox

# Levanta el entorno de desarrollo (web + MySQL, sin Redis).
up-dev:
	terraform -chdir=environments/dev init
	terraform -chdir=environments/dev plan -out=tfplan
	@printf "¿Aplicar este plan? [y/N] "; read r; [ "$$r" = "y" ] || { echo "Cancelado."; exit 1; }
	terraform -chdir=environments/dev apply tfplan

# Levanta el entorno de producción (web + MySQL + Redis).
up-prod:
	terraform -chdir=environments/prod init
	terraform -chdir=environments/prod plan -out=tfplan
	@printf "¿Aplicar este plan? [y/N] "; read r; [ "$$r" = "y" ] || { echo "Cancelado."; exit 1; }
	terraform -chdir=environments/prod apply tfplan

open: open-dev open-prod

open-dev: 
	@$(BROWSER) --new-tab http://localhost:8081
	@$(BROWSER) --new-tab http://localhost:3001

open-prod:
	@$(BROWSER) --new-tab http://localhost:8080
	@$(BROWSER) --new-tab http://localhost:3000
	@$(BROWSER) --new-tab http://localhost:8025

show:
	@printf "Contenedores activos e inactivos: \n----------------------------------------------\n"
	docker ps -a
	@printf "\nVolumenes creados: \n----------------------------------------------\n"
	docker volume ls

down-prod-web:
	docker stop aquarium-prod-web-3

down-dev-web:
	docker stop aquarium-dev-web-2

restore-web:
	docker start aquarium-prod-web-3
	docker start aquarium-dev-web-2

# Elimina el entorno de desarrollo (contenedores, red, imagen y volúmenes).
destroy-dev:
	terraform -chdir=environments/dev destroy

# Elimina el entorno de producción (contenedores, red, imagen y volúmenes).
destroy-prod:
	terraform -chdir=environments/prod destroy