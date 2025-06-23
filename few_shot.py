from langchain_openai import ChatOpenAI
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_core.prompts import ChatPromptTemplate, FewShotChatMessagePromptTemplate
from langchain_chroma import Chroma

from langchain_core.example_selectors import SemanticSimilarityExampleSelector

from langchain_core.output_parsers import StrOutputParser

model = ChatOpenAI(model="Qwen2.5-72B-Instruct", base_url="http://61.49.53.36:8000/v1", api_key="12345")

examples = [
    {"input": "如果用户需要查询、检索Agent或相关工具", "output": "查询工具列表"},
    {"input": "如果用户要创建、提交Agent或相关工具", "output": "创建工具表单"},
    {"input": "如果以上都不是", "output": "继续对话"},
]

example_prompt = ChatPromptTemplate.from_messages(
    [
        ("human", "{input}"),
        ("ai", "{output}"),
    ]
)

to_vectorize = [" ".join(example.values()) for example in examples]
embeddings = HuggingFaceEmbeddings(
    model_name="C:/Users/wkbys/Downloads/m3e-base",
    model_kwargs = {"device": "cpu"},
    encode_kwargs={"normalize_embeddings": True}
)
vectorstore = Chroma.from_texts(to_vectorize, embeddings, metadatas=examples)

example_selector = SemanticSimilarityExampleSelector(
    vectorstore=vectorstore, k=1
)

few_shot_prompt = FewShotChatMessagePromptTemplate(
    input_variables=["input"],
    example_selector=example_selector,
    example_prompt=example_prompt
)

final_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", "根据提问内容, 选取合适的操作。如果结论是:继续对话，请直接输出具体内容，否则只输出操作内容"),
        few_shot_prompt,
        ("human", "{input}")
    ]
)

parser = StrOutputParser()

chain = final_prompt | model | parser

async def main():
    async for chunk in chain.astream({"input": "聊一下区块链技术"}):
        print(chunk)

if __name__ == "__main__":
    res = example_selector.select_examples({"input": "我想创建一个应用"})
    print(res)