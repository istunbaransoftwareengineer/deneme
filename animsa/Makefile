.PHONY: help install run test lint format docker clean

help:  ## Bu yardım mesajını göster
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install:  ## Geliştirme bağımlılıklarını kur
	pip install -r requirements-dev.txt

run:  ## Geliştirme sunucusunu başlat (otomatik yenilemeli)
	uvicorn app.main:app --reload

test:  ## Test paketini çalıştır
	pytest

lint:  ## Kod stilini denetle
	ruff check app tests

format:  ## Kodu otomatik biçimlendir/düzelt
	ruff check --fix app tests

docker:  ## Docker ile derle ve çalıştır
	docker compose up --build

clean:  ## Geçici dosyaları temizle
	rm -rf .pytest_cache .ruff_cache **/__pycache__ *.db
