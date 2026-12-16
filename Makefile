PYTHON ?= $(if $(wildcard .venv/bin/python),$(abspath .venv/bin/python),python3)
export PYSPARK_PYTHON := $(PYTHON)
export SPARK_LOCAL_IP := 127.0.0.1
ifneq ($(wildcard .venv/jdk/Contents/Home/bin/java),)
export JAVA_HOME ?= $(abspath .venv/jdk/Contents/Home)
endif

.PHONY: extract test

extract:
	$(PYTHON) pyspark/run.py

test:
	$(PYTHON) -m unittest discover -s relational -v
	$(PYTHON) -m unittest discover -s azure -v
	$(PYTHON) -m unittest discover -s pyspark -v
