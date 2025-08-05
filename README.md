# Chat with Chainlit


The project is a multi - language chat/conversation system based on Chainlit, supporting a variety of front - end interactions and back - end services. The main structures and functions are as follows:

* Core functions: It realizes a multi - language chatbot platform that supports functions such as user login, conversation, history record, feedback, and API key management.
* Front - end: React components such as AgentDetail.jsx and ShoppingMart.jsx are used to display chat agent details, product information, etc., and support interactions such as liking, commenting, and sharing.
* Back - end: Python files such as ft_app.py, main.py, service.py, helper.py, and few_shot.py implement the server - side logic, including model inference, embedding, and auxiliary tools.
* Multi - language support: The translations directory contains interface translations in multiple languages (such as Chinese, Japanese, Hindi, Tamil, Marathi, Telugu, Bengali, Gujarati, etc.), facilitating international deployment.
* Dependencies and configuration: Python dependencies are managed through pyproject.toml and uv.lock, and.env is used for environment variable configuration.
* Running method: It is recommended to use uvicorn ft_app:app --host 0.0.0.0 --port 8080 to start the service. It depends on the HuggingFace M3e - base embedding model (which needs to be downloaded manually), and dependencies are installed through uv sync.
* Documentation: See README.md and chainlit.md for details.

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
