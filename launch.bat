@echo off
title Autoresearch Trading - Qwen 3.5 27B
set PYTHONIOENCODING=utf-8

:: Check if llama-server is already running
tasklist /FI "IMAGENAME eq llama-server.exe" 2>NUL | find /I "llama-server.exe" >NUL
if %ERRORLEVEL%==0 (
    echo [OK] llama-server already running.
    goto :wait_ready
)

:: Start llama-server minimized
echo Starting Qwen 3.5 27B server...
start "Qwen Server" /min C:\llama-cpp\llama-server.exe -m C:\models\Qwen3.5-27B-Q4_K_M.gguf -ngl 99 -c 65536 -np 1 -fa on --chat-template-file C:\llama-cpp\qwen3.5_chat_template.jinja -t 2 -tb 16 --prio 2 --prio-batch 2 -b 4096 -ub 2048 --mlock --cache-type-k q4_0 --cache-type-v q4_0 --host 0.0.0.0 --port 8080

:wait_ready
echo Waiting for model to load...
:health_check
timeout /t 2 /nobreak >NUL
curl -s http://localhost:8080/health | find "ok" >NUL 2>&1
if %ERRORLEVEL% NEQ 0 goto :health_check
echo [OK] Server ready!
echo.

:: Set env vars for Claude Code to use local model
set ANTHROPIC_BASE_URL=http://localhost:8080
set ANTHROPIC_API_KEY=sk-local
set DISABLE_PROMPT_CACHING=1

:: cd into the repo so CLAUDE.md is picked up automatically
cd /d C:\Users\babco\auto-research-trading

:: ============================================================
:: LOOP: Agent loops internally via CLAUDE.md "LOOP FOREVER".
:: This outer loop is a failsafe for context exhaustion or
:: unexpected exits. Ctrl+C to stop.
:: ============================================================
set SESSION=0

:agent_loop
set /a SESSION+=1
echo.
echo ========================================
echo  Session #%SESSION% - %date% %time%
echo ========================================
echo.

claude --dangerously-skip-permissions --model Qwen3.5-27B-Q4_K_M.gguf -p "Read CLAUDE.md. Set up the experiment (create branch autoresearch/s%SESSION% if needed, read in-scope files, init results.tsv). Then run the experiment loop on all ideas in ideas/. LOOP FOREVER. Do not stop or ask for confirmation."

echo.
echo [Session #%SESSION% exited: %ERRORLEVEL%]

:: Verify llama-server is still alive
curl -s http://localhost:8080/health | find "ok" >NUL 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] llama-server died. Stopping.
    pause
    goto :eof
)

:: Brief pause, then restart
echo Restarting in 5s... (Ctrl+C to stop)
timeout /t 5 /nobreak >NUL
goto :agent_loop
