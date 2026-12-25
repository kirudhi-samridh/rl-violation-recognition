#!/usr/bin/env bash
# Every Kaggle notebook runs this first, so environment fixes live in one place.
set -e
pip install -q "transformers>=4.51,<5" "peft>=0.17" accelerate pyarrow
# Unused here, and PEFT refuses to attach any adapter when it finds Kaggle's old version.
pip uninstall -q -y torchao
pip list 2>/dev/null | grep -iE "^(torch|transformers|peft|accelerate|numpy|scikit-learn|torchao) "
