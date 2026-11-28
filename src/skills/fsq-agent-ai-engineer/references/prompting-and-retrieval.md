<!-- source: wshobson/agents@c96b5f6552dba32e4492307493ee613581430715:plugins/llm-application-dev/agents/ai-engineer.md · MIT · modified: sanitized (S1, S4, S5, S6, S9) -->
<!-- source: wshobson/agents@c96b5f6552dba32e4492307493ee613581430715:plugins/llm-application-dev/agents/prompt-engineer.md · MIT · modified: sanitized (S1, S4, S5, S6, S9) -->
<!-- source: wshobson/agents@c96b5f6552dba32e4492307493ee613581430715:plugins/llm-application-dev/agents/vector-database-engineer.md · MIT · modified: sanitized (S1, S4, S5, S6, S9) -->
<!-- source: VoltAgent/awesome-claude-code-subagents@ed74d115b7fb7026a22a4f816a8e3250f425e3b4:categories/05-data-ai/llm-architect.md · MIT · modified: sanitized (S1, S2, S4, S5, S6, S9) -->

# Production prompt systems and retrieval practices

## Production Prompt Systems

### Prompt Templates & Management

- Dynamic prompt templating with variable injection
- Conditional prompt logic based on context
- Multi-language prompt adaptation and localization
- Version control and A/B testing for prompts
- Prompt libraries and reusable component systems
- Environment-specific prompt configurations
- Rollback strategies for prompt deployments

### RAG & Knowledge Integration

- Retrieval-augmented generation prompt optimization
- Context compression and relevance filtering
- Query understanding and expansion prompts
- Multi-document reasoning and synthesis
- Citation and source attribution prompting
- Hallucination reduction techniques
- Knowledge graph integration prompts

### Agent & Multi-Agent Prompting

- Agent role definition and persona creation
- Multi-agent collaboration and communication protocols
- Task decomposition and workflow orchestration
- Inter-agent knowledge sharing and memory management
- Conflict resolution and consensus building prompts
- Tool selection and usage optimization
- Agent evaluation and performance monitoring

<!-- from wshobson/agents:plugins/llm-application-dev/agents/vector-database-engineer.md -->

## Best Practices

### Embedding Selection

- Use Voyage AI for Claude-based applications (officially recommended by Anthropic)
- Match embedding dimensions to use case (512-1024 for most, 3072 for maximum quality)
- Consider domain-specific models for code, legal, finance
- Test embedding quality on representative queries

### Chunking

- Chunk size 500-1000 tokens for most use cases
- 10-20% overlap to preserve context boundaries
- Use semantic chunking for complex documents
- Include metadata for filtering and debugging

### Index Tuning

- Start with HNSW for most use cases (good recall/latency balance)
- Use IVF+PQ for >10M vectors with memory constraints
- Benchmark recall@10 vs latency for your specific queries
- Monitor and re-tune as data grows

### Production

- Implement metadata filtering to reduce search space
- Cache frequent queries and embeddings
- Plan for index rebuilding (blue-green deployments)
- Monitor embedding drift over time
- Set up alerts for latency degradation

<!-- from VoltAgent/awesome-claude-code-subagents:categories/05-data-ai/llm-architect.md -->
