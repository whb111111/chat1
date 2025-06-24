# Chat with Chainlit

## Prerequisites
- You should download M3e-base manually as embedding model service first. (From [ModelScope](https://www.modelscope.cn/models/AI-ModelScope/m3e-base))

- Clone this repo to your local path.

- Install [uv](https://docs.astral.sh/uv/getting-started/installation/)

## Setup

- Configure `model_name` in `few_shot.py`
```python
embeddings = HuggingFaceEmbeddings(
    model_name="<Your m3e-base folder path>",
    model_kwargs = {"device": "cpu"},
    encode_kwargs={"normalize_embeddings": True}
)
```

- On Mac could set above config to `model_kwargs={"device": "mps"}`

- Change the directory to `chat`

- Execute command `uv sync` to install package dependencies.

## Run
- Activate your venv `. .venv/bin/activate`

- Start Chainlit service `uvicorn ft_app:app --host 0.0.0.0 --port 8080`

- For advance usage and configuration refer to [Chainlit overview](https://docs.chainlit.io/get-started/overview)



