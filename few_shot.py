from log import logger

from service import model
from helper import embeddings

from langchain_huggingface import HuggingFaceEmbeddings
from langchain_core.prompts import ChatPromptTemplate, FewShotChatMessagePromptTemplate
from langchain_chroma import Chroma

from langchain_core.example_selectors import SemanticSimilarityExampleSelector

from langchain_core.output_parsers import StrOutputParser

# model = ChatOpenAI(model="Qwen2.5-72B-Instruct", base_url="http://61.49.53.35:8000/v1", api_key="12345")

examples = [
    {"input": "If users need to query or search for Agents or related tools.", "output": "List of query tools"},
    {"input": "If the user wants to create and submit an agent or related tools.", "output": "Create tool form"},
    {"input": "If none of the above", "output": "Continue the conversation"},
]

example_prompt = ChatPromptTemplate.from_messages(
    [
        ("human", "{input}"),
        ("ai", "{output}"),
    ]
)

to_vectorize = [" ".join(example.values()) for example in examples]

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
        ("system", "According to the content of the question, select the appropriate action. If the conclusion is: continue the conversation, please directly output the specific content; otherwise, output only the action."),
        few_shot_prompt,
        ("human", "{input}")
    ]
)

parser = StrOutputParser()

chain = final_prompt | model | parser

async def main():
    async for chunk in chain.astream({"input": "Let's talk about blockchain technology."}):
        print(chunk)

if __name__ == "__main__":
    res = example_selector.select_examples({"input": "我想创建一个应用"})
    print(res)