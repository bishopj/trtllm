# TRTLLM
OpenAI-compatible TensorRT-LLM service with CLI client intended for DGXOS machines like spark. 
The aim of theis project is to deliver a low resource inferencing environment for TensorRT-LLm based models on the DGXOS/Spark family of machines.

## Components
- clients/cli (cli conversational client)
- clients/web (tba)
- server (TensorRT-LLM https server - runs in the docker container)
- scripts (shell scripts to stop, start, log, etc the server)
- configs (configurations)
- container (docker build)
- docs

Note: two forms of the shell scripts are provided. Those starting with dev create and manage a docker container designed for integration with vscode where the server can be stopped and started without closing the container.  This is useful when debugging and developing with the dev extension of vscode directly in the container so context is not lost everytime the server is restarted. The scripte not prefixed with dev are intended for production non-dev use.

The system tracks conversations by user and stores past conversations in a server side db.

The server code is designed to operate inside the container, while the client operates outside the container.


## Current Architecture
### Server
- Python-based TRTLLM OpenAI-compatible server
- TensorRT-LLM backend
- Qwen 3.8 model
- OpenAI-style /v1/chat/completions endpoint
### Persistence
- SQLite conversation database
- User-specific conversations
- Anonymous conversations supported
- Server-managed conversation history
### Client
- Standalone CLI client
- Environment-driven configuration
- OpenAI-compatible request structure
### Source Control
- Git repository established
- GitHub remote configured
- Stage 3 baseline committed and tagged


