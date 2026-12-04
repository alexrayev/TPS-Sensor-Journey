@echo off
setlocal

set CLUSTER_NAME=simplisafe-tps
set NAMESPACE=tps-system
set SERVICE=tps-svc
set LOCAL_PORT=7000

where kubectl >nul 2>nul
if errorlevel 1 (
  echo ERROR: kubectl is not installed or not in PATH.
  pause
  exit /b 1
)

kubectl cluster-info --context kind-%CLUSTER_NAME% >nul 2>nul
if errorlevel 1 (
  echo ERROR: kind cluster "%CLUSTER_NAME%" is not running.
  echo From WSL/Linux, run: cd simplisafe-tps-demo && ./setup.sh
  pause
  exit /b 1
)

echo Opening TPS GUI at http://localhost:%LOCAL_PORT%
start "" "http://localhost:%LOCAL_PORT%"

kubectl --context kind-%CLUSTER_NAME% port-forward ^
  --namespace %NAMESPACE% service/%SERVICE% ^
  %LOCAL_PORT%:8080

if errorlevel 1 (
  echo.
  echo ERROR: TPS GUI forwarding stopped or could not start.
  echo Confirm the service exists:
  echo   kubectl --context kind-%CLUSTER_NAME% get svc -n %NAMESPACE%
  pause
)
endlocal
