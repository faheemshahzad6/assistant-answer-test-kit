# Third-party notices

This repository's own code is under the MIT licence (see `LICENSE`). It uses the following third-party software and models, each under its own licence. Nothing from them is copied into this repository except the short default question-answering prompt of LlamaIndex, quoted in `src/answer_test_kit/pipelines.py` to model a default pipeline. Models are downloaded when the scripts run.

The scorer in `src/answer_test_kit/kit/` uses only the Python standard library.

## Data

- The company Ardmoor Industrial, its documents, people, groups, access rights and every question are invented by `src/answer_test_kit/corpus.py` with a fixed seed. They describe no real organisation, person or product. Any likeness of an invented name to a real one is accidental. The generated files in `kit/example/` are under this repository's MIT licence.

## Models

- BAAI/bge-base-en-v1.5, revision a5beb1e3e68b9ab74eb54cfd186867f64f240e1a, MIT licence. https://huggingface.co/BAAI/bge-base-en-v1.5
- cross-encoder/ms-marco-MiniLM-L6-v2, revision 233902d25c440f23af6f7d6e94d2946bac0bee0a, Apache-2.0 licence. https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2. The model was trained on the MS MARCO dataset; check MS MARCO's own terms before relying on this reranker commercially.
- BAAI/bge-reranker-base, revision 2cfc18c9415c912f9d8155881c133215df768a70, MIT licence (tried on the dev split, not chosen). https://huggingface.co/BAAI/bge-reranker-base
- mlx-community/Qwen3-4B-Instruct-2507-4bit, revision 50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b, a 4-bit conversion of Qwen/Qwen3-4B-Instruct-2507, Apache-2.0 licence. https://huggingface.co/mlx-community/Qwen3-4B-Instruct-2507-4bit and https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507

## Software

- LlamaIndex, MIT. https://github.com/run-llama/llama_index. Not installed; its default chunk size (1,024 tokens), chunk overlap (20 tokens), number of retrieved chunks (2) and default question-answering prompt were read from its source on 9 December 2026 and reproduced to model a default pipeline.
- sentence-transformers, Apache-2.0. https://github.com/huggingface/sentence-transformers
- Hugging Face transformers, Apache-2.0. https://github.com/huggingface/transformers
- PyTorch, BSD-3-Clause. https://github.com/pytorch/pytorch
- MLX, MIT. https://github.com/ml-explore/mlx
- mlx-lm, MIT. https://github.com/ml-explore/mlx-lm
- NumPy, BSD-3-Clause. https://github.com/numpy/numpy

Licences were read on each repository and model card on 9 December 2026.

## Names

Microsoft, Microsoft 365, Microsoft 365 Copilot, Copilot Studio, SharePoint and Microsoft Graph are trademarks of the Microsoft group of companies. They are named here only to describe what the kit can be used with. This project is not affiliated with, endorsed by or sponsored by Microsoft, and it contains no measurement of any Microsoft product.
