# 常用任务；Windows 没装 make 时直接跑 `python scripts/check.py`
PY    ?= python
NODE  ?= node
SKILL := skills/understand-anything

.PHONY: help check test pipeline viewer build links render clean

help:
	@echo "make check     模板一致性 + 流水线 + 查看器逻辑（等价 python scripts/check.py）"
	@echo "make pipeline  只跑流水线测试"
	@echo "make viewer    只跑查看器逻辑测试"
	@echo "make build     重新拼接 assets/viewer.html"
	@echo "make links     检查 Markdown 相对链接"
	@echo "make render DEMO=<dir>  渲染指定项目到 .ua/dashboard.html"

check:
	$(PY) scripts/check.py

test: check

pipeline:
	$(PY) $(SKILL)/tests/test_pipeline.py

viewer:
	$(NODE) $(SKILL)/tests/test_viewer.mjs

build:
	$(PY) $(SKILL)/scripts/build_viewer.py

links:
	$(PY) scripts/check_links.py

render:
	$(PY) $(SKILL)/scripts/ua.py render $(DEMO)

clean:
	find . -name __pycache__ -type d -prune -exec rm -rf {} +