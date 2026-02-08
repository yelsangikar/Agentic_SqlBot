# Optimization Plan: Minimize Latency & Reduce Costs

## Current Architecture Analysis

### Cost Drivers
1. **OpenAI API Calls**: Each query makes multiple LLM calls (up to 10 iterations)
2. **Model**: Using `gpt-4o-mini` (good choice, but can optimize further)
3. **Token Usage**: System prompt is verbose (~400 tokens), no token limits
4. **No Caching**: Schema queries repeated for every request

### Latency Drivers
1. **MCP Session Creation**: New session created for each query (~100-200ms overhead)
2. **Sequential Tool Calls**: Tools called one at a time
3. **Schema Discovery**: Always calls `list_tables` first (unnecessary if cached)
4. **Max 10 Iterations**: Could be reduced with better prompts
5. **Chart Generation**: Synchronous, could be optimized

---

## Optimization Strategy

### 🎯 Phase 1: Quick Wins (High Impact, Low Effort)

#### 1.1 Schema Caching (Cost: -30%, Latency: -200ms)
**Problem**: Schema queries (`list_tables`, `get_table_schema`) are called every time but database schema rarely changes.

**Solution**:
- Cache schema in memory with TTL (e.g., 1 hour)
- Invalidate cache only when needed
- Store as class-level cache in `SQLAgentMCP`

**Impact**:
- **Cost**: Eliminates 1-2 API calls per query (30% reduction)
- **Latency**: Saves 200-400ms per query
- **Effort**: 2-3 hours

#### 1.2 Optimize System Prompt (Cost: -15%, Latency: -50ms)
**Problem**: System prompt is 400+ tokens, verbose, and repetitive.

**Solution**:
- Condense to essential rules only
- Remove redundant instructions
- Use concise formatting guidelines
- Target: <200 tokens

**Impact**:
- **Cost**: 15% reduction in input tokens
- **Latency**: Faster processing
- **Effort**: 1 hour

#### 1.3 Add Token Limits (Cost: -10%)
**Problem**: No `max_tokens` limit, responses can be verbose.

**Solution**:
- Set `max_tokens=1000` for tool-calling responses
- Set `max_tokens=1500` for final responses
- Prevents runaway token usage

**Impact**:
- **Cost**: 10% reduction in output tokens
- **Effort**: 30 minutes

#### 1.4 MCP Session Reuse (Latency: -150ms)
**Problem**: New MCP session created for every query.

**Solution**:
- Create session pool or reuse single session
- Keep connection alive between requests
- Handle reconnection on errors

**Impact**:
- **Latency**: -150ms per query
- **Effort**: 2-3 hours

---

### 🚀 Phase 2: Advanced Optimizations (Medium Effort)

#### 2.1 Query Result Caching (Cost: -40% for repeated queries)
**Problem**: Same queries executed multiple times.

**Solution**:
- Cache query results with hash of question + SQL
- TTL: 1 hour for read-only queries
- Use Redis or in-memory cache (functools.lru_cache)

**Impact**:
- **Cost**: 40% reduction for repeated queries
- **Latency**: Instant for cached queries
- **Effort**: 3-4 hours

#### 2.2 Parallel Tool Execution (Latency: -300ms)
**Problem**: Tools called sequentially when they could run in parallel.

**Solution**:
- Detect independent tool calls
- Execute `get_table_schema` for multiple tables in parallel
- Use `asyncio.gather()` for concurrent execution

**Impact**:
- **Latency**: -300ms for multi-table queries
- **Effort**: 4-5 hours

#### 2.3 Smart Iteration Limit (Cost: -20%, Latency: -500ms)
**Problem**: Fixed 10 iterations, but most queries complete in 3-5.

**Solution**:
- Start with 5 iterations
- Increase if tool calls still needed
- Early exit on confidence threshold

**Impact**:
- **Cost**: 20% reduction for simple queries
- **Latency**: -500ms average
- **Effort**: 2-3 hours

#### 2.4 Database Query Optimization (Latency: -100ms)
**Problem**: No query optimization, always fetching 50 rows.

**Solution**:
- Add LIMIT based on query type
- Use indexes where available
- Optimize CSV formatting (use pandas directly)

**Impact**:
- **Latency**: -100ms per query
- **Effort**: 2 hours

---

### 💎 Phase 3: Premium Optimizations (Higher Effort)

#### 3.1 Response Streaming (Latency Perception: -50%)
**Problem**: Users wait for complete response.

**Solution**:
- Stream LLM responses using OpenAI streaming API
- Show partial results as they arrive
- Better UX perception

**Impact**:
- **Perceived Latency**: 50% improvement
- **Effort**: 6-8 hours

#### 3.2 Chart Generation Optimization (Latency: -200ms)
**Problem**: Chart generation is synchronous and slow.

**Solution**:
- Pre-generate common charts
- Use faster plotting library (plotly with kaleido)
- Cache chart templates
- Generate charts in background

**Impact**:
- **Latency**: -200ms
- **Effort**: 4-5 hours

#### 3.3 Intelligent Prompt Engineering (Cost: -25%)
**Problem**: LLM sometimes makes unnecessary tool calls.

**Solution**:
- Few-shot examples in prompt
- Better tool descriptions
- Constraint-based prompting
- Use function calling more efficiently

**Impact**:
- **Cost**: 25% reduction
- **Effort**: 8-10 hours

#### 3.4 Database Connection Pooling (Latency: -50ms)
**Problem**: New DB connection for each query.

**Solution**:
- Use connection pool (sqlite3 with threading)
- Reuse connections
- Pre-warm pool

**Impact**:
- **Latency**: -50ms
- **Effort**: 3-4 hours

---

## Implementation Priority

### Week 1 (Quick Wins)
1. ✅ Schema Caching
2. ✅ Optimize System Prompt
3. ✅ Add Token Limits
4. ✅ MCP Session Reuse

**Expected Results**:
- **Cost Reduction**: 40-50%
- **Latency Reduction**: 400-500ms
- **Total Effort**: 6-8 hours

### Week 2 (Advanced)
1. ✅ Query Result Caching
2. ✅ Parallel Tool Execution
3. ✅ Smart Iteration Limit
4. ✅ Database Query Optimization

**Expected Results**:
- **Additional Cost Reduction**: 20-30%
- **Additional Latency Reduction**: 500-800ms
- **Total Effort**: 12-15 hours

### Week 3+ (Premium - Optional)
- Response Streaming
- Chart Optimization
- Advanced Prompt Engineering

---

## Cost & Latency Projections

### Current State (Baseline)
- **Average Cost per Query**: ~$0.002-0.005 (depending on complexity)
- **Average Latency**: 3-5 seconds
- **API Calls per Query**: 3-8 calls

### After Phase 1 (Quick Wins)
- **Cost per Query**: ~$0.001-0.003 (40-50% reduction)
- **Latency**: 2.5-4 seconds (400-500ms improvement)
- **API Calls per Query**: 2-5 calls

### After Phase 2 (Advanced)
- **Cost per Query**: ~$0.0006-0.002 (60-70% reduction)
- **Latency**: 1.5-3 seconds (1-1.5s improvement)
- **API Calls per Query**: 1-3 calls (with caching)

### After Phase 3 (Premium)
- **Cost per Query**: ~$0.0004-0.0015 (70-80% reduction)
- **Latency**: 1-2 seconds (2-3s improvement)
- **Perceived Latency**: <1 second (with streaming)

---

## Monitoring & Metrics

### Key Metrics to Track
1. **Cost Metrics**:
   - Tokens per query (input/output)
   - API calls per query
   - Cost per query ($)

2. **Latency Metrics**:
   - Total query time
   - MCP session creation time
   - Tool execution time
   - LLM response time

3. **Quality Metrics**:
   - Query success rate
   - Cache hit rate
   - Average iterations needed

### Implementation
- Add logging/metrics to track these
- Use FastAPI middleware for request timing
- Log token usage from OpenAI responses

---

## Risk Mitigation

### Potential Issues
1. **Cache Invalidation**: Schema might change
   - Solution: TTL + manual invalidation endpoint

2. **Session Reuse Errors**: Connection might die
   - Solution: Auto-reconnect with exponential backoff

3. **Cache Memory**: Large cache might use memory
   - Solution: LRU cache with size limits

4. **Stale Data**: Cached queries might be outdated
   - Solution: Short TTL (1 hour) + manual refresh

---

## Next Steps

1. **Review this plan** and prioritize features
2. **Start with Phase 1** (quick wins)
3. **Measure baseline** metrics before changes
4. **Implement incrementally** and measure impact
5. **Iterate** based on results

---

## Estimated Total Impact

### Cost Savings
- **Phase 1**: 40-50% reduction
- **Phase 2**: Additional 20-30% reduction
- **Total**: 60-70% cost reduction

### Latency Improvements
- **Phase 1**: 400-500ms improvement
- **Phase 2**: Additional 500-800ms improvement
- **Total**: 1-1.5 second improvement (30-50% faster)

### Development Time
- **Phase 1**: 6-8 hours
- **Phase 2**: 12-15 hours
- **Total**: 18-23 hours for 60-70% improvement

**ROI**: Excellent - significant improvements with moderate effort!
