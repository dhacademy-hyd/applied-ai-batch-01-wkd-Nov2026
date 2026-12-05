# Article Generator · LangChain Basics

Open `article_agent.py` in VS Code. The example makes one model call and returns `title` and `content`, just like `/generate-article/{title}` in the FastAPI example.

```python
chain = prompt | model | StrOutputParser()
article = chain.invoke({"title": title})
```

1. `PromptTemplate` inserts the title into the instruction.
2. `ChatOpenAI` sends the completed prompt to OpenRouter.
3. `StrOutputParser` takes the article text from the model's reply.

FastAPI handles HTTP routing and responses. LangChain assembles the steps of the model call. In a larger app, the FastAPI route can call the LangChain chain.

## Run in PowerShell

If the sibling newsletter project already has OpenRouter settings, run this from the article demo folder and type a title at the prompt.

```powershell
.\.venv\Scripts\python.exe article_agent.py "..\LangChain - newsletter-generator\backend\.env"
```

For participants setting up a fresh copy, use Python 3.11 or newer.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `OPENROUTER_API_KEY` and `OPENROUTER_MODEL` in `.env`, then run `.\.venv\Scripts\python.exe article_agent.py`.
