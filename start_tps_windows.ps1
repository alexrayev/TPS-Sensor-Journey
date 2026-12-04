$ErrorActionPreference = "Stop"

$ClusterName = "simplisafe-tps"
$Namespace = "tps-system"
$Service = "tps-svc"
$LocalPort = 7000

if (-not (Get-Command kubectl -ErrorAction SilentlyContinue)) {
    throw "kubectl is not installed or not in PATH."
}

$Context = "kind-$ClusterName"
kubectl cluster-info --context $Context *> $null
if ($LASTEXITCODE -ne 0) {
    throw "Kind cluster '$ClusterName' is not running. Run ./simplisafe-tps-demo/setup.sh from WSL/Linux first."
}

Write-Host "Opening TPS GUI at http://localhost:$LocalPort"
Start-Process "http://localhost:$LocalPort"

kubectl --context $Context port-forward --namespace $Namespace "service/$Service" "${LocalPort}:8080"
