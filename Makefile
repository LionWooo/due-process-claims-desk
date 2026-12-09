.PHONY: all baseline retrieval memory finalize page test live e2e video clean

all: baseline retrieval memory finalize page

baseline:
	python3 -m desk.bench baseline

retrieval:
	python3 -m desk.bench retrieval

memory:
	python3 -m desk.bench memory

finalize:
	python3 -m desk.bench finalize

page:
	python3 -m desk.export

test:
	python3 tests/test_desk.py

live:
	python3 tests/test_live_meko.py

e2e:
	python3 e2e.py

video:
	python3 record.py

serve:
	python3 serve.py

clean:
	rm -rf __pycache__ desk/__pycache__ tests/__pycache__ assets/_video data/_arm_*.json
