.PHONY: run check demo
run:
	python app.py

check:
	python -m tests.check_shortener
	python -m compileall -q shortener tests
	node --check shortener/static/app.js
	node --check shortener/static/static.js
	node --check scripts/demo.js

demo:
	python scripts/build_demo.py
	python -m http.server 5517 --bind 127.0.0.1 --directory docs/demo
