# End to end workflow of current backend

### Diagram

<img src="diagrams/workflow.jpeg" height="300" width='1000'>

### Summary
1. User sends a message from UI via WebSocket
2. WS receives message --> forwards to model service
3. Model service stores user message to Postgres
4. Model service runs inference using the model selected
5. Model service stores response and updates usage summary
6. Model service returns response to WS
7. WS processes the response (formatting, etc) sends back to user
8. Frontend displays the response
9. Repeat 1-8 

### Key fragile points 

1. Handling errors when Websocket connects but model loading fails or hangs
2. API service or Postgres is down during chat persistence
3. Websocket disconnects mid response
4. Add typing / thinking indicators in the UI so that long model latency does not look like the app is frozen
5. duplicate send / retries in the frontend ui creates database row duplicates
    - Need to disable send when message is pending
    - Ignore duplicate request_id for the same chat
6. Concurrent model loading could cause problems later with lazy loading
7. There is no timeout around model generation, so a hang would block indefinitely without recovery (Aashi is fixing this?)
8. Fetching chat history for context has no dedicated error handling, unlike message saving.
9. Sequence number generation is not fully atomic, though this is lower risk in practice since the interface prevents a second message from being sent while one is generating.
10. No database connection pool limits have been configured yet, which will matter once concurrent multi-user load is introduced.
11. There is no handling for a browser tab being closed for mid-generation.

