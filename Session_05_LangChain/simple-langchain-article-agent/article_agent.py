import json
from os import environ
from sys import argv

from dotenv import load_dotenv
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_openai import ChatOpenAI

load_dotenv(argv[1] if len(argv) > 1 else ".env")

prompt = PromptTemplate.from_template("Write a short, informative article on this topic: {title}")

base_url = environ.get("BASE_URL", "https://openrouter.ai/api/v1")

model = ChatOpenAI(
    model=environ["OPENROUTER_MODEL"],
    api_key=environ["OPENROUTER_API_KEY"],
    base_url=base_url,
)
chain = prompt | model | StrOutputParser()

title = input("Article title: ")
article = chain.invoke({"title": title})
print(json.dumps({"title": title, "content": article}, indent=2))
