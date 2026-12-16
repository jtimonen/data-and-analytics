PYTHON ?= $(if $(wildcard .venv/bin/python),$(abspath .venv/bin/python),python3)
export PYSPARK_PYTHON := $(PYTHON)
export SPARK_LOCAL_IP := 127.0.0.1
ifneq ($(wildcard .venv/jdk/Contents/Home/bin/java),)
export JAVA_HOME ?= $(abspath .venv/jdk/Contents/Home)
endif

.PHONY: extract test

extract:
	$(PYTHON) 02_pyspark/run.py

test:
	$(PYTHON) -m unittest discover -s 01_databricks -v
	$(PYTHON) -m unittest discover -s 02_pyspark/sqlite -v
	$(PYTHON) -m unittest discover -s 03_azure -v
	$(PYTHON) -m unittest discover -s 02_pyspark -v
