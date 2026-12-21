# RAG Retrieval Call Diagrams

## Corrected flow: one retrieval per question

```mermaid
sequenceDiagram
    participant CLI as Evaluation CLI
    participant Eval as evaluate_case()
    participant Chat as invoke_chatbot_with_metrics()
    participant Bot as ChatBotService.invoke()
    participant RAG as RagEvaluation.evaluate()
    participant PDF as find_relevant_passages()
    participant Completion as ChatbotCompletion

    CLI->>Eval: evaluate_case(question)
    Eval->>Chat: invoke([user message])
    Chat->>Bot: invoke(messages)

    Bot->>RAG: evaluate(messages)
    RAG->>RAG: embed_query(messages)
    RAG->>PDF: retrieve(query)
    PDF-->>RAG: matching passages
    RAG->>RAG: rerank(query, passages)
    RAG-->>Bot: prompt, context, passages, and metrics

    Bot->>Bot: prompt_augmentation(context)
    Bot->>Bot: generation(system_prompt, messages)
    Bot-->>Chat: ChatbotCompletion
    Chat-->>Eval: ChatbotCompletion

    Note over Eval,Completion: Retrieval already happened inside invoke().
    Eval->>Completion: read retrieved_passages
    Completion-->>Eval: same passages used to generate the response
    Eval->>Eval: calculate pages and precision
    Eval->>Eval: build EvaluationResult
```

## Previous flow: repeated retrieval

```mermaid
sequenceDiagram
    participant Eval as evaluate_case()
    participant Retrieve as retrieve()
    participant Chat as invoke()
    participant RAG as RagEvaluation.evaluate()
    participant PDF as find_relevant_passages()

    Eval->>Retrieve: retrieve(question)
    Retrieve->>PDF: find_relevant_passages(question)
    PDF-->>Retrieve: First retrieval
    Retrieve-->>Eval: Passages

    Eval->>Chat: invoke(question)
    Chat->>RAG: evaluate(messages)
    RAG->>PDF: find_relevant_passages(query)
    PDF-->>RAG: Second retrieval
    RAG-->>Chat: generated result
    Chat-->>Eval: answer
```

## Call comparison

### Before

```text
evaluate_case()
├── retrieve(question)
│   └── find_relevant_passages(question)
└── invoke(question)
    └── ChatBotService.invoke()
        └── RagEvaluation.evaluate()
            └── find_relevant_passages(query)
```

### After

```text
evaluate_case()
└── invoke(question)
    └── ChatBotService.invoke()
        └── RagEvaluation.evaluate()
            └── find_relevant_passages(query)

evaluate_case()
└── reuses completion.retrieved_passages
```

The actual storage and retrieval are lexical and use PDF chunks cached in
memory. There is no vector database or persistent vector search in the current
implementation.
