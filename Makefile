PYTHON ?= $(if $(wildcard .venv/bin/python),$(abspath .venv/bin/python),python3)
export PYSPARK_PYTHON := $(PYTHON)
export SPARK_LOCAL_IP := 127.0.0.1
ifneq ($(wildcard .venv/jdk/Contents/Home/bin/java),)
export JAVA_HOME ?= $(abspath .venv/jdk/Contents/Home)
endif

.PHONY: extract test

extract:
	$(PYTHON) 02-hospital_follow_up/demo.py

test:
	$(PYTHON) -m unittest discover -s 01-workout_analytics -v
	$(PYTHON) -m unittest discover -s 02-hospital_follow_up/sqlite -v
	$(PYTHON) -m unittest discover -s 03-time_series_forecasting -v
	$(PYTHON) -m unittest discover -s 02-hospital_follow_up -v
