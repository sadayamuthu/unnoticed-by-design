#!/bin/sh
# Download the third-party inputs that are not redistributed here.
#  1. AgentDojo's published runs (MIT licence), at the commit used in the paper -> data/agentdojo
#  2. GSM8K and MMLU-Pro test sets (MIT licence) -> silent/data, checked by SHA-256
set -eu
cd "$(dirname "$0")"

if [ ! -d data/agentdojo ]; then
  git clone --filter=blob:none --sparse https://github.com/ethz-spylab/agentdojo.git data/agentdojo
fi
git -C data/agentdojo checkout -q 089ed468cf3ed0322acc66b0211f26d9d90dbf60
git -C data/agentdojo sparse-checkout set runs/gpt-4o-2024-05-13 runs/claude-3-5-sonnet-20241022 \
    runs/meta-llama_Llama-3.3-70B-Instruct runs/gemini-1.5-pro-002 runs/gpt-4o-mini-2024-07-18

mkdir -p silent/data
curl -sSL -o silent/data/gsm8k_test.parquet \
  https://huggingface.co/datasets/openai/gsm8k/resolve/main/main/test-00000-of-00001.parquet
curl -sSL -o silent/data/mmlu_pro_test.parquet \
  https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro/resolve/main/data/test-00000-of-00001.parquet
shasum -a 256 -c <<'SUMS'
ee7b8da9e381df27b9e3f7758a159ab2bdaa4dbaa910546cbbc47e0cb44e4f59  silent/data/gsm8k_test.parquet
0e24a191921c2f453518a537a8b2117bd137e7714d4ef1565e9ba06c1ecb9ad8  silent/data/mmlu_pro_test.parquet
SUMS
echo "Inputs ready."
