Production Instructions:
start-qwen.sh (start inferencing server, also stops existing server if present)
logs-qwen.sh (show startup logging, etc)
stop-qwen.sh (stop qwen)
restart-qwen.sh (restart qwen server - not necessary as start-qwen does this anyway)
status-qwen.sh (is qwen running?)
check-qwen.sh (info about qwen)

Development (runs qwen as a subprocesss so it can be re-started without closing the container)
devstart-dock.sh (start the dev container + qwen inferencing server)
devstart-qwen.sh (start the dev container)
devstart-openai.sh (start the dev inferencing server from inside the container: not used outside)
devstop-qwen.sh (stop the dev container)
devlogs-qwen.sh (connect to the log output for dev container)

